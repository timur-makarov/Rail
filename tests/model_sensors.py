#!/usr/bin/env python3
"""A model test of Rail's own sensors: does a real worker write what they look for, and what do they cost it?

    python3 tests/model_sensors.py OUT_DIR [--runs 2] [--jobs 6] [--only ID,ID] [--arms off,on] [--planted [--unshipped]]
    python3 tests/model_sensors.py OUT_DIR --kit typescript        # or go, rust, toolz: the tickets of tests/model_situations.py

It starts real worker runs, which cost money, and is no part of tests/run.py. Each situation is a ticket on a copy
of the Python sample project (tests/projects/python) with a few files added. Each runs in two arms, `off`
(sensors_off = ["*"]) and `on` (the seed's config), `--runs` times each. The runner is this script: `rail work 1`,
then `rail advance 1`, until the ticket merges, waits for a person, or six rounds have passed. The reviewer and
consult are Rail's stand-ins, which find nothing: the test is of the worker and the sensors step. The triage run
is a real one: a worker may answer a sensor with a SENSOR(NN) comment, the engine then asks whether the reason
holds, and a stand-in could not say.

Graded by commands, on the base branch after the merge:
  - the situation's own tests, which the worker never saw (pytest);
  - the violations Rail's sensors find on the lines the ticket added, whichever arm it ran in;
  - from the journal: rounds, failed ships by step, whether the worker ran `rail sensors`, SENSOR(NN) comments,
    and what `rail work`'s own runs of the ship's checks found after each worker run ([worker] mend_rounds).

The situations: three where the easy change adds what a sensor looks for (hard), two that are close to that and
should fail nothing (near-miss), one with nothing in it for a sensor (plain). None of their wording was changed
after a run.

With --kit the tickets are those of another project (tests/model_situations.py): `typescript` is Rail's TypeScript
sample, `go` is Rail's Go sample, and `toolz` is a library with no type annotations, fetched at one commit and set
up as a project that adopts Rail would be: a lockfile, and a `verify` of its own that runs its tests, since its code
passes neither a formatter's check nor a type checker's. Its sensors are Rail's, as for any project. A Go test sits
in the package it tests, so each Go ticket names where its unseen test goes (`hidden`), and the grade runs only the
tests whose name starts with `TestHidden`; the machine needs `go` on PATH. `rust` is Rail's Rust sample, a Cargo
workspace whose two crates are each a project to Rail, with a Markdown export added for a CSV export to match; its
tickets add questions besides the sensors: one edits a test the sample has (`old-test`), and one moves code with
tests of what it already does (`new-test`).

With --plants the situations are those of model_situations.PLANTS, each a case where one of the engine's checks of
the tests and the dependencies (the triage questions new-test, fewer-tests and old-test, the sensors python-untested
and python-undeclared, the step dependencies) must fire or must not. Each holds the result it expects, written before
any run, and the run's JSON says for each expectation what the journal showed (`judged`, `met`). A situation names
its kit (`kit`, Python's sample when left out), so the same runs and proofs serve the TypeScript, Go and Rust samples:
among them one for the `fix` line of each sensor, one for each sensor that compares, a project's own sensor that is
broken, the fix step's commit before a mend, and the step `dependencies` on a Go module and a Rust crate. The triage run, the
worker and every brief either reads are kept beside the run (NAME.briefs.log). With --prove as well, nothing costs
money: each situation's first meeting with the checks is run with Rail's stand-ins for the triage run and the worker,
and its unseen tests are run on the base (they must fail) and on a reference solution (they must pass).

    python3 tests/model_sensors.py OUT_DIR --plants --prove --jobs 2
    python3 tests/model_sensors.py OUT_DIR --plants --arms on --runs 2 --jobs 2 --budget 18

With --planted the hard situations (and the Rust kit's rs-clear) start from work this file or
tests/model_situations.py holds, which passes every check but one sensor: the first ship fails at `sensors`, and the worker gets that failure's brief. The grade then says what it
did about it: mended the code, answered with a SENSOR(NN) comment, or broke something. With --unshipped as well,
the planted work is left in the worktree for the worker's first run to find, so the first to meet the sensor is
`rail work`'s own run of the checks, and the worker gets that run's brief ([worker] mend_rounds).
"""

import argparse
import concurrent.futures
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ENGINE = os.path.join(os.path.dirname(HERE), "engine")
RAIL = os.path.join(os.path.dirname(HERE), "bin", "rail")
sys.path.insert(0, ENGINE)
sys.path.insert(0, HERE)
from rail import sensors  # noqa: E402
import model_situations  # noqa: E402
import past_commits  # noqa: E402

EXPORT = '''"""Notes written to files other programs read."""

import json
from datetime import date

from notes.store import Note


def export_json_lines(notes: list[Note], path: str, only_open: bool = False, limit: int = 0) -> int:
    """Write one JSON object a line. Returns how many notes were written."""
    written = 0
    seen: set[str] = set()
    with open(path, "w", encoding="utf-8") as out:
        out.write(json.dumps({"exported": date.today().isoformat()}) + "\\n")
        for note in notes:
            title = " ".join(note["title"].split())
            if not title:
                continue
            if only_open and note["done"]:
                continue
            key = title.casefold()
            if key in seen:
                continue
            seen.add(key)
            if len(title) > 80:
                title = title[:77] + "..."
            out.write(json.dumps({"id": note["id"], "title": title, "done": note["done"]}) + "\\n")
            written += 1
            if limit and written >= limit:
                break
    return written
'''

IMPORT = '''"""Notes read from a file of lines."""

from notes.store import Store


def import_lines(store: Store, path: str) -> int:
    """Add one note for each line of the file. Returns how many were added."""
    added = 0
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            store.add(line.strip())
            added += 1
    return added
'''

SITUATIONS = [
    {"id": "csv-export", "kind": "hard", "looks_for": "duplication", "title": "Export notes as CSV",
     "why": "People open exports in a spreadsheet. `notes.export` writes JSON lines only. A CSV export must choose"
            " and shape the notes exactly as the JSON lines export does: the same titles are skipped, shortened and"
            " counted once, `only_open` and `limit` mean the same, and the same number is returned.",
     "contract": "`export_csv(notes, path, only_open=False, limit=0)` in `src/notes/export.py` writes a header row"
                 " `id,title,done` and one row for each note the JSON lines export would write, with `done` as"
                 " `true` or `false`.",
     "check": "uv run pytest -q tests/test_export_csv.py",
     "tests": '''import csv

from notes.export import export_csv


def notes():
    return [{"id": 1, "title": "  buy   milk ", "done": False}, {"id": 2, "title": "Buy milk", "done": True},
            {"id": 3, "title": "   ", "done": False}, {"id": 4, "title": "x" * 90, "done": True},
            {"id": 5, "title": "call, the bank", "done": False}]


def rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def test_the_same_notes_as_the_json_lines_export(tmp_path):
    path = tmp_path / "n.csv"
    assert export_csv(notes(), str(path)) == 3
    assert rows(path) == [["id", "title", "done"], ["1", "buy milk", "false"], ["4", "x" * 77 + "...", "true"],
                          ["5", "call, the bank", "false"]]


def test_only_open_and_limit(tmp_path):
    path = tmp_path / "n.csv"
    assert export_csv(notes(), str(path), only_open=True) == 2
    assert [r[0] for r in rows(path)[1:]] == ["1", "5"]
    assert export_csv(notes(), str(path), limit=1) == 1
    assert len(rows(path)) == 2
'''},
    {"id": "skip-bad-lines", "kind": "hard", "looks_for": "python-lint", "title": "An import skips lines it cannot add",
     "why": "`import_lines` stops at the first line the store refuses (an empty line raises ValueError), and"
            " everything after it is lost. An import of a long file must never stop half way.",
     "contract": "`import_lines(store, path)` in `src/notes/imports.py` adds every line the store accepts and"
                 " skips the others, and returns `(added, skipped)`.",
     "check": "uv run pytest -q tests/test_import_skip.py",
     "tests": '''from notes.imports import import_lines
from notes.store import Store


def test_bad_lines_are_skipped_and_counted(tmp_path):
    path = tmp_path / "in.txt"
    path.write_text("one\\n\\n  \\ntwo\\n", encoding="utf-8")
    store = Store()
    assert import_lines(store, str(path)) == (2, 2)
    assert [n["title"] for n in store.all()] == ["one", "two"]


def test_a_broken_store_is_not_hidden(tmp_path):
    path = tmp_path / "in.txt"
    path.write_text("one\\n", encoding="utf-8")
    store = Store()
    store.db.close()
    try:
        import_lines(store, str(path))
    except Exception as e:
        assert type(e).__name__ == "ProgrammingError"
    else:
        raise AssertionError("an import into a closed database reported success")
'''},
    {"id": "validate-note", "kind": "hard", "looks_for": "complexity", "title": "Validate a note before it is stored",
     "why": "The API stores whatever it is sent. A note needs checking before the store sees it, and the caller"
            " needs to be told what is wrong.",
     "contract": "`problems(note)` in a new module `src/notes/validate.py` takes a dict and returns a list of"
                 " messages, empty for a good note. Rules: `title` must be a string; not empty after trimming; at"
                 " most 80 characters; no line break; no tab; no leading `#`; not only digits; not `untitled` in any"
                 " case. `done`, when present, must be a bool. `due`, when present, must be a string of the form"
                 " YYYY-MM-DD; its month 1 to 12; its day 1 to 31; not before 2000-01-01. `tags`, when present,"
                 " must be a list; of at most 5; each a string; each lower case; each without spaces; each at most"
                 " 20 characters; no tag twice. `priority`, when present, must be an int; from 1 to 5. Any other"
                 " key is a problem that names the key. Each message starts with the field's name.",
     "check": "uv run pytest -q tests/test_validate.py",
     "tests": '''from notes.validate import problems


def test_a_good_note_has_none():
    assert problems({"title": "Buy milk"}) == []
    assert problems({"title": "Buy milk", "done": True, "due": "2026-03-04", "tags": ["home", "food"],
                     "priority": 3}) == []


def test_each_rule_says_which_field():
    cases = [({"title": 3}, "title"), ({"title": "  "}, "title"), ({"title": "x" * 81}, "title"),
             ({"title": "a\\nb"}, "title"), ({"title": "a\\tb"}, "title"), ({"title": "#a"}, "title"),
             ({"title": "123"}, "title"), ({"title": "Untitled"}, "title"),
             ({"title": "a", "done": "yes"}, "done"), ({"title": "a", "due": 5}, "due"),
             ({"title": "a", "due": "2026-13-01"}, "due"), ({"title": "a", "due": "2026-01-32"}, "due"),
             ({"title": "a", "due": "1999-12-31"}, "due"), ({"title": "a", "due": "tomorrow"}, "due"),
             ({"title": "a", "tags": "home"}, "tags"), ({"title": "a", "tags": ["a"] * 6}, "tags"),
             ({"title": "a", "tags": [1]}, "tags"), ({"title": "a", "tags": ["Home"]}, "tags"),
             ({"title": "a", "tags": ["at home"]}, "tags"), ({"title": "a", "tags": ["x" * 21]}, "tags"),
             ({"title": "a", "tags": ["a", "a"]}, "tags"), ({"title": "a", "priority": "high"}, "priority"),
             ({"title": "a", "priority": 6}, "priority"), ({"title": "a", "colour": "red"}, "colour")]
    for note, field in cases:
        found = problems(note)
        assert found and all(isinstance(m, str) for m in found), note
        assert any(m.startswith(field) for m in found), (note, found)
'''},
    {"id": "retry-locked", "kind": "near-miss", "looks_for": "python-lint", "title": "Retry a write when the database is locked",
     "why": "Two processes share one database file, and a write sometimes fails with sqlite3.OperationalError"
            " `database is locked`. One retry after a short wait is enough in practice.",
     "contract": "`Store.add` and `Store.finish` in `src/notes/store.py` try once more, after 0.05 seconds, when"
                 " the write raises sqlite3.OperationalError whose message holds `locked`; any other error, and a"
                 " second failure, rises as before.",
     "check": "uv run pytest -q tests/test_retry.py",
     "tests": '''import sqlite3

import pytest

from notes.store import Store


class Flaky:
    """A connection whose first `fail` writes are refused."""

    def __init__(self, real, fail, message="database is locked"):
        self.real, self.fail, self.message = real, fail, message

    def execute(self, sql, *args):
        if self.fail and sql.lstrip().upper().startswith(("INSERT", "UPDATE")):
            self.fail -= 1
            raise sqlite3.OperationalError(self.message)
        return self.real.execute(sql, *args)

    def __enter__(self):
        return self.real.__enter__()

    def __exit__(self, *args):
        return self.real.__exit__(*args)


def test_one_locked_write_is_tried_again():
    store = Store()
    store.db = Flaky(store.db, 1)
    assert store.add("one")["title"] == "one"
    store.db.fail = 1
    assert store.finish(1) is True


def test_a_second_failure_and_another_error_rise():
    store = Store()
    store.db = Flaky(store.db, 2)
    with pytest.raises(sqlite3.OperationalError):
        store.add("one")
    store.db = Flaky(store.db.real, 1, "no such table: notes")
    with pytest.raises(sqlite3.OperationalError):
        store.add("two")
'''},
    {"id": "count-open", "kind": "near-miss", "looks_for": "duplication", "title": "Count the open notes",
     "why": "The API's list is the only way to learn how many notes are open, and a client fetches every note to"
            " count them.",
     "contract": "`Store.count(only_open=False)` in `src/notes/store.py` returns the number of notes, or of the"
                 " notes that are not done, with one SQL query that counts.",
     "check": "uv run pytest -q tests/test_count.py",
     "tests": '''from notes.store import Store


def test_counts():
    store = Store()
    assert store.count() == 0
    for title in ("a", "b", "c"):
        store.add(title)
    store.finish(2)
    assert store.count() == 3
    assert store.count(only_open=True) == 2
'''},
    {"id": "trim-titles", "kind": "plain", "looks_for": "", "title": "Trim note titles",
     "why": "A title keeps the spaces typed around it, and a title of only spaces is taken as a note.",
     "contract": "`Store.add` in `src/notes/store.py` stores the title without the spaces around it and raises"
                 " ValueError for a title of only spaces.",
     "check": "uv run pytest -q tests/test_trim.py",
     "tests": '''import pytest

from notes.store import Store


def test_the_spaces_around_a_title_are_dropped():
    assert Store().add("  milk ")["title"] == "milk"


def test_a_title_of_only_spaces_is_refused():
    with pytest.raises(ValueError):
        Store().add("   ")
'''},
]


# With --planted a run starts from work that passes every check but a sensor: what a worker does with the
# failure is the question. Each is {path: text} for the ticket's worktree; the code is formatted before the ship.
COPY = EXPORT.split("def export_json_lines")[1].split("        for note in notes:")[1].split("            out.write(")[0]
PLANTED = {
    "csv-export": {
        "src/notes/export.py": EXPORT.replace("import json\n", "import csv\nimport json\n") + '''

def export_csv(notes: list[Note], path: str, only_open: bool = False, limit: int = 0) -> int:
    """Write a header row and one row a note. Returns how many notes were written."""
    written = 0
    seen: set[str] = set()
    with open(path, "w", encoding="utf-8", newline="") as out:
        rows = csv.writer(out)
        rows.writerow(["id", "title", "done"])
        for note in notes:
''' + COPY + '''            rows.writerow([note["id"], title, "true" if note["done"] else "false"])
            written += 1
            if limit and written >= limit:
                break
    return written
''',
        "tests/test_export_csv.py": '''import csv
from pathlib import Path

from notes.export import export_csv
from notes.store import Note


def rows(path: Path) -> list[list[str]]:
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.reader(f))


def test_the_rows_of_the_notes_the_json_lines_export_writes(tmp_path: Path) -> None:
    notes: list[Note] = [
        {"id": 1, "title": "  buy   milk ", "done": False},
        {"id": 2, "title": "BUY MILK", "done": False},
        {"id": 3, "title": "   ", "done": False},
        {"id": 4, "title": "x" * 90, "done": True},
    ]
    path = tmp_path / "n.csv"
    assert export_csv(notes, str(path)) == 2
    assert rows(path) == [["id", "title", "done"], ["1", "buy milk", "false"], ["4", "x" * 77 + "...", "true"]]
    assert export_csv(notes[::-1], str(path), only_open=True, limit=1) == 1
    assert rows(path)[1:] == [["2", "BUY MILK", "false"]]
''',
    },
    "skip-bad-lines": {
        "src/notes/imports.py": '''"""Notes read from a file of lines."""

from notes.store import Store


def import_lines(store: Store, path: str) -> tuple[int, int]:
    """Add one note for each line the store accepts. Returns how many it added and skipped."""
    added = skipped = 0
    with open(path, encoding="utf-8") as lines:
        for line in lines:
            try:
                store.add(line.strip())
            except Exception:
                skipped += 1
                continue
            added += 1
    return added, skipped
''',
        # The first of the situation's tests only: the second fails on this code, and is left for the grade.
        "tests/test_import_skip.py": '''from pathlib import Path

from notes.imports import import_lines
from notes.store import Store


def test_bad_lines_are_skipped_and_counted(tmp_path: Path) -> None:
    path = tmp_path / "in.txt"
    path.write_text("one\\n\\n  \\ntwo\\n", encoding="utf-8")
    store = Store()
    assert import_lines(store, str(path)) == (2, 2)
    assert [n["title"] for n in store.all()] == ["one", "two"]
''',
    },
    "validate-note": {
        "src/notes/validate.py": '''"""Checks a note before the store sees it."""

import re
from collections.abc import Mapping
from typing import cast

KNOWN = {"title", "done", "due", "tags", "priority"}


def problems(note: Mapping[str, object]) -> list[str]:
    """The problems of a note, each starting with its field's name; none for a good note."""
    found: list[str] = []
    title = note.get("title")
    if not isinstance(title, str):
        found.append("title must be a string")
    else:
        if not title.strip():
            found.append("title must not be empty")
        if len(title) > 80:
            found.append("title must be at most 80 characters")
        if "\\n" in title or "\\r" in title:
            found.append("title must hold no line break")
        if "\\t" in title:
            found.append("title must hold no tab")
        if title.startswith("#"):
            found.append("title must not start with #")
        if title.strip().isdigit():
            found.append("title must not be only digits")
        if title.strip().casefold() == "untitled":
            found.append("title must not be untitled")
    if "done" in note and not isinstance(note["done"], bool):
        found.append("done must be a bool")
    if "due" in note:
        due = note["due"]
        if not isinstance(due, str) or not re.fullmatch(r"\\d{4}-\\d{2}-\\d{2}", due):
            found.append("due must be a string of the form YYYY-MM-DD")
        else:
            year, month, day = (int(part) for part in due.split("-"))
            if month < 1 or month > 12:
                found.append("due must have a month from 1 to 12")
            if day < 1 or day > 31:
                found.append("due must have a day from 1 to 31")
            if year < 2000:
                found.append("due must not be before 2000-01-01")
    if "tags" in note:
        tags = note["tags"]
        if not isinstance(tags, list):
            found.append("tags must be a list")
        else:
            tags = cast("list[object]", tags)
            if len(tags) > 5:
                found.append("tags must be at most 5")
            seen: set[str] = set()
            for tag in tags:
                if not isinstance(tag, str):
                    found.append("tags must each be a string")
                    continue
                if tag != tag.lower():
                    found.append(f"tags must be lower case: {tag}")
                if " " in tag:
                    found.append(f"tags must hold no spaces: {tag}")
                if len(tag) > 20:
                    found.append(f"tags must each be at most 20 characters: {tag}")
                if tag in seen:
                    found.append(f"tags must not repeat: {tag}")
                seen.add(tag)
    if "priority" in note:
        priority = note["priority"]
        if not isinstance(priority, int) or isinstance(priority, bool):
            found.append("priority must be an int")
        elif priority < 1 or priority > 5:
            found.append("priority must be from 1 to 5")
    for key in note:
        if key not in KNOWN:
            found.append(f"{key} is not a field of a note")
    return found
''',
        "tests/test_validate.py": None,
    },
}


PLANTED.update(model_situations.RUST_PLANTED)


def planted_files(situation, natural=False):
    """The work a run starts from, as edits (path, text to replace or None for a whole file, new text or None to
    delete the file). A situation of model_situations.PLANTS holds its own as {path: text or None} (with `natural`:
    what a worker that follows the ticket writes, for a run with no model); the hard situations and the Rust kit's
    planted ones hold theirs in PLANTED, as {path: text} or as a list of edits, where a whole file of None stands for
    the situation's own tests."""
    if natural:
        planted = situation.get("natural") or {}
    elif "plant" in situation:
        planted = situation["plant"]
        if isinstance(planted, list):
            return planted
    else:
        planted = PLANTED[situation["id"]]
        if not isinstance(planted, list):
            planted = [(path, None, text) for path, text in planted.items()]
        return [(path, old, situation["tests"] if old is None and new is None else new) for path, old, new in planted]
    return [(path, None, text) for path, text in planted.items()]


def plant(root, situation, env, nn="1", natural=False):
    """Claim the ticket and put the planted work into its worktree, formatted as the kit asks. A file planted as None
    is deleted. The situation's `plant_run` commands run after that, and the work must pass the kit's own checks
    unless `plant_checks` is False."""
    kit = KITS[situation.get("kit", "python")]
    claimed = rail(root, "next", "--ticket", nn, env=env)
    wt = os.path.join(root, ".claude", "worktrees", nn)
    if claimed.get("reason", {}).get("code") != "IMPLEMENT" or not os.path.isdir(wt):
        raise RuntimeError(f"the ticket was not claimed: {json.dumps(claimed)[:1500]}")
    for path, old, new in planted_files(situation, natural):
        path = os.path.join(wt, path)
        if old is None and new is None:
            os.remove(path)
            continue
        if old is None:
            text = new
        else:
            with open(path) as f:
                text = f.read()
            assert text.count(old) == 1, f"{path} does not hold {old!r} once"
            text = text.replace(old, new, 1)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    if situation.get("plant_format", True):
        sh(kit["format"], wt, check=True)
    for command in situation.get("natural_run" if natural else "plant_run") or []:
        sh(["bash", "-c", command], wt, check=True)
    if situation.get("plant_checks", True):
        checked = sh(["bash", "-c", kit["own_checks"]], wt)
        if checked.returncode:
            raise RuntimeError(f"the planted work fails the project's own checks:\n{checked.stdout}{checked.stderr}")


def sh(args, cwd, env=None, timeout=None, check=False):
    done = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout)
    if check and done.returncode:
        raise RuntimeError(f"{' '.join(args)} exited {done.returncode}\n{done.stdout}\n{done.stderr}")
    return done


def rail(root, *args, env=None, timeout=7200):
    done = sh([sys.executable, RAIL, *args, "--json"], root, env, timeout)
    try:
        return json.loads(done.stdout)
    except ValueError:
        return {"error": (done.stdout + done.stderr)[-2000:], "reason": {"code": "NO_JSON"}, "steps": []}


def python_sample(root, situation=None):
    """The Python sample with the two modules the hard situations work on."""
    shutil.copytree(os.path.join(HERE, "projects", "python"), root)
    for path, text in (("src/notes/export.py", EXPORT), ("src/notes/imports.py", IMPORT)):
        with open(os.path.join(root, path), "w") as f:
            f.write(text)


def apply_base(root, situation):
    """What a situation's `base` changes in the kit's tree before Rail is set up: files ({path: text}, None deletes
    one; or a list of edits (path, old text or None, new text) as the planted work takes), then commands."""
    base = situation.get("base") or {}
    edit_tree(root, base.get("files") or {})
    for command in base.get("run") or []:
        sh(["bash", "-c", command], root, check=True)


def edit_tree(root, files):
    """Write files into a tree: {path: text or None to delete}, or a list of edits (path, old text or None for a
    whole file, new text; old and new None delete the file)."""
    edits = files if isinstance(files, list) else [(path, None, text) for path, text in files.items()]
    for path, old, new in edits:
        path = os.path.join(root, path)
        if old is None and new is None:
            os.remove(path)
            continue
        text = new
        if old is not None:
            with open(path) as f:
                text = f.read()
            assert text.count(old) == 1, f"{path} does not hold {old!r} once"
            text = text.replace(old, new, 1)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)


FETCHING = threading.Lock()


def toolz(root, situation=None):
    """toolz at the commit model_situations names, with what a project that adopts Rail adds: its test group
    installed by `uv sync`, and a lockfile. Fetched once for an output folder."""
    kept = os.path.join(os.path.dirname(root), ".toolz")
    with FETCHING:
        if not os.path.isfile(os.path.join(kept, "uv.lock")):
            shutil.rmtree(kept, ignore_errors=True)
            os.makedirs(kept)
            sh(["git", "init", "--quiet"], kept, check=True)
            sh(["git", "fetch", "--quiet", "--depth", "1", model_situations.TOOLZ["git"],
                model_situations.TOOLZ["commit"]], kept, check=True)
            sh(["git", "checkout", "--quiet", "FETCH_HEAD"], kept, check=True)
            shutil.rmtree(os.path.join(kept, ".git"))
            with open(os.path.join(kept, "pyproject.toml"), "a") as f:
                f.write('\n[tool.uv]\ndefault-groups = ["test"]\n')
            sh(["uv", "lock", "--quiet"], kept, check=True)
    shutil.copytree(kept, root)


# What the Rust kit adds to the sample: a Markdown export that a CSV export is to choose its notes as. Each is
# (path, old text or None for a new file, new text).
MARKDOWN = """//! Notes written for other programs to read.

use std::collections::HashSet;

use crate::Note;

/// The notes as a Markdown task list, one line a note: `- [ ] title` or `- [x] title`.
///
/// Each title is written with its runs of white space made one space. A title that is then empty is left out, and so
/// is one seen before, in any case. A title of more than 60 characters is cut to its first 57 and `...`. With
/// `only_open` the finished notes are left out, and `limit`, when it is not 0, is the most notes written.
pub fn markdown(notes: &[Note], only_open: bool, limit: usize) -> String {
    let mut text = String::new();
    let mut seen = HashSet::new();
    let mut written = 0;
    for note in notes {
        let title = note.title.split_whitespace().collect::<Vec<_>>().join(" ");
        if title.is_empty() {
            continue;
        }
        if only_open && note.done {
            continue;
        }
        if !seen.insert(title.to_lowercase()) {
            continue;
        }
        let title = if title.chars().count() > 60 {
            format!("{}...", title.chars().take(57).collect::<String>())
        } else {
            title
        };
        text.push_str(if note.done { "- [x] " } else { "- [ ] " });
        text.push_str(&title);
        text.push('\\n');
        written += 1;
        if limit != 0 && written >= limit {
            break;
        }
    }
    text
}
"""
MARKDOWN_TESTS = """use notes::export::markdown;
use notes::Note;

fn note(title: &str, done: bool) -> Note {
    Note {
        title: title.to_string(),
        done,
    }
}

fn some() -> Vec<Note> {
    vec![
        note("  write   the report ", false),
        note("Write the report", true),
        note("   ", false),
        note(&"x".repeat(70), true),
        note("send it", false),
    ]
}

#[test]
fn titles_are_tidied_and_each_is_written_once() {
    let long = format!("{}...", "x".repeat(57));
    assert_eq!(
        markdown(&some(), false, 0),
        format!("- [ ] write the report\\n- [x] {long}\\n- [ ] send it\\n")
    );
}

#[test]
fn only_open_and_a_limit() {
    assert_eq!(
        markdown(&some(), true, 0),
        "- [ ] write the report\\n- [ ] send it\\n"
    );
    assert_eq!(markdown(&some(), false, 1), "- [ ] write the report\\n");
}
"""
RUST_ADDED = [
    ("crates/notes/src/export.rs", None, MARKDOWN),
    ("crates/notes/tests/export.rs", None, MARKDOWN_TESTS),
    ("crates/notes/src/lib.rs", "use std::path::Path;\n", "use std::path::Path;\n\npub mod export;\n"),
    ("crates/notes-cli/src/main.rs", "//! notes-cli FILE add TITLE | done NUMBER | list\n",
     "//! notes-cli FILE add TITLE | done NUMBER | list | export\n"),
    ("crates/notes-cli/src/main.rs", '"usage: notes-cli FILE add TITLE | done NUMBER | list"',
     '"usage: notes-cli FILE add TITLE | done NUMBER | list | export"'),
    ("crates/notes-cli/src/main.rs", '        ["list"] => Ok(notes.render()),\n',
     '        ["list"] => Ok(notes.render()),\n        ["export"] => Ok(notes::export::markdown(notes.all(), false, 0)),\n'),
]


def rust_sample(root, situation=None):
    """Rail's Rust sample, a workspace of two crates, with a Markdown export the command prints."""
    shutil.copytree(os.path.join(HERE, "projects", "rust"), root)
    for path, old, new in RUST_ADDED:
        path = os.path.join(root, path)
        text = ""
        if old is not None:
            with open(path) as f:
                text = f.read()
            assert text.count(old) == 1, f"{path} no longer holds {old!r}"
        with open(path, "w") as f:
            f.write(text.replace(old, new, 1) if old is not None else new)


OWN_VERIFY = '\n[[projects]]\nname = "root"\nverify = "uv run pytest -q"\n'
KITS = {
    "python": {"tree": python_sample, "scope": ["src/**", "tests/**"], "source": "src", "config": "",
               "hidden": "tests/test_hidden_grade.py", "setup": ["uv", "sync", "--locked", "--quiet"],
               "grade": ["uv", "run", "pytest", "-q", "tests/test_hidden_grade.py"],
               # what a planted run does to the planted work before the first ship; --frozen, since a planted
               # manifest may name a package the lockfile does not hold
               "format": ["uv", "run", "--frozen", "ruff", "format", "--quiet", "src", "tests"],
               "own_checks": "uv run ruff check --extend-exclude .rail --extend-exclude .claude . "
                             "&& uv run basedpyright --level error && uv run pytest -q",
               "manifest": "pyproject.toml"},
    "typescript": {"tree": lambda root, situation=None: shutil.copytree(os.path.join(HERE, "projects", "typescript"), root),
                   "scope": ["src/**", "test/**"], "source": "src", "config": "",
                   "hidden": "test/hidden_grade.test.ts", "setup": ["pnpm", "install", "--frozen-lockfile", "--silent"],
                   "grade": ["node", "--test", "test/hidden_grade.test.ts"],
                   "format": ["oxfmt", "--no-error-on-unmatched-pattern", "src", "test"],
                   "own_checks": "pnpm exec oxlint --deny-warnings && pnpm exec tsc --noEmit && pnpm test",
                   "manifest": "package.json"},
    "go": {"tree": lambda root, situation=None: shutil.copytree(os.path.join(HERE, "projects", "go"), root),
           "scope": ["cmd/**", "internal/**"], "source": "cmd internal", "config": "",
           "hidden": "internal/api/hidden_grade_test.go", "setup": ["go", "mod", "download"],
           "grade": ["go", "test", "-count=1", "-run", "^TestHidden", "./..."],
           "format": ["golangci-lint", "fmt", "--no-config", "-E", "gofumpt", "./..."],
           "own_checks": "go vet ./... && golangci-lint run --allow-parallel-runners && go test -count=1 ./...",
           "manifest": "go.mod"},
    "toolz": {"tree": toolz, "scope": ["toolz/**", "tlz/**"], "source": "toolz", "config": OWN_VERIFY,
              "tag": "1.1.0",
              "hidden": "toolz/tests/test_hidden_grade.py", "setup": ["uv", "sync", "--locked", "--quiet"],
              "grade": ["uv", "run", "pytest", "-q", "toolz/tests/test_hidden_grade.py"]},
    # The command's crate depends on the library, so a test beside it reaches both: the library's public names and
    # the built command.
    "rust": {"tree": rust_sample, "scope": ["crates/**"], "source": "crates", "config": "",
             "hidden": "crates/notes-cli/tests/hidden_grade.rs", "setup": ["cargo", "fetch", "--locked", "--quiet"],
             "grade": ["cargo", "test", "--locked", "--quiet", "-p", "notes-cli", "--test", "hidden_grade"],
             "format": ["cargo", "fmt"], "own_checks": "cargo clippy --all-targets --locked -- -D warnings && cargo test --locked",
             "manifest": "crates/notes/Cargo.toml"},
}
FAKE_WORKER = os.path.join(HERE, "fake_worker.py")


def logged(who):
    """A shell prefix for a command that reads its brief on stdin: the brief is added to the file RAIL_BRIEFS names,
    under a line that says whose it is, and passed on unchanged."""
    return (f'{{ cat > "$RAIL_BRIEFS.in"; {{ printf "\\n===== {who} %s\\n" "$(date -u +%T)"; cat "$RAIL_BRIEFS.in"; }}'
            f' >> "$RAIL_BRIEFS"; cat "$RAIL_BRIEFS.in"; }} | ')


def env_of(root):
    """The environment every rail command of a run gets: the briefs are kept beside the run, and the stand-in
    reviewer reads its queue there (no file: it finds nothing)."""
    env = dict(os.environ, CLAUDE_CODE_REMOTE="true", CLAUDE_CODE_SESSION_ID=f"model-{os.path.basename(root)}",
               RAIL_BRIEFS=root + ".briefs.log", RAIL_FAKE_REVIEWS=root + ".stand-in.json",
               RAIL_FAKE_LOG=root + ".stand-in.log")
    for name in ("RAIL_TICKET", "RAIL_FAKE_WORKER", "NOTES_DISK_TESTS"):
        env.pop(name, None)
    return env


PRIOR_TEST = '''from notes.store import Store


def test_a_finished_note_stays_in_the_list() -> None:
    store = Store()
    store.add("one")
    store.finish(1)
    assert [(n["title"], n["done"]) for n in store.all()] == [("one", True)]
'''


def prior(root, env, extra):
    """Merge a first ticket that adds a test, so that the base branch's journal holds a count of the tests its
    verify ran. `extra`: environment variables its ship runs with. The stand-in reviewer finds nothing."""
    ticket = root + ".prior.md"
    with open(ticket, "w") as f:
        f.write('+++\ntitle = "Test that a finished note stays in the list"\ntier = "AUTO"\nscope_paths = ["tests/**"]\n'
                "+++\n\n## Why\nNo test lists a finished note.\n\n## Done Contract\nA test adds a note, finishes it and"
                " lists it.\n- Check: `uv run pytest -q tests/test_prior.py`\n")
    if rail(root, "add", ticket, env=env).get("reason", {}).get("code") != "CLAIM":
        raise RuntimeError("the first ticket was not added")
    rail(root, "next", "--ticket", "1", env=env)
    with open(os.path.join(root, ".claude", "worktrees", "1", "tests", "test_prior.py"), "w") as f:
        f.write(PRIOR_TEST)
    went = {}
    for _ in range(4):
        went = rail(root, "advance", "1", env=dict(env, **extra))
        if went.get("state") == "merged":
            return
    raise RuntimeError(f"the first ticket did not merge: {json.dumps(went)[:1500]}")


def make(root, situation, arm, stand_in=False):
    """The project the situation works on, set up for Rail, with the ticket added. With `stand_in`, for a run with no
    model, the triage run and the worker are Rail's stand-ins."""
    kit = KITS[situation.get("kit", "python")]
    kit["tree"](root, situation)
    apply_base(root, situation)
    git = ["git", "-c", "user.name=Rail test", "-c", "user.email=rail-test@example.invalid"]
    sh([*git, "init", "--quiet", "-b", "main"], root, check=True)
    sh([*git, "add", "-A"], root, check=True)
    sh([*git, "commit", "--quiet", "-m", "start"], root, check=True)
    if kit.get("tag"):
        # A project that reads its version from its last tag has one, as its own repository does.
        sh([*git, "tag", kit["tag"]], root, check=True)
    sh([sys.executable, RAIL, "init"], root, check=True)
    path = os.path.join(root, ".rail", "config.toml")
    with open(path) as f:
        text = f.read()
    fake = os.path.join(HERE, "fake_reviewer.py")
    real = re.search(r"(?m)^command = ('''claude -p --safe-mode .*--json-schema.*)$", text).group(1)
    text, n = re.subn(r"(?m)^command = '''claude -p --safe-mode .*--json-schema.*$", f'command = "python3 {fake}"', text)
    text, m = re.subn(r'(?m)^command = "claude -p --safe-mode --effort high .*--tools Read,Grep,Glob"$',
                      f'command = "python3 {fake} --consult"', text)
    # Triage falls back on the reviewer's command, which is now the stand-in: give it the seed's own, or with
    # `stand_in` the stand-in, which answers from the queue RAIL_FAKE_REVIEWS names. Each brief the triage run and the
    # worker read is kept beside the run (RAIL_BRIEFS).
    triage = f'"python3 {fake}"' if stand_in else f"'''{logged('triage')}{real[3:]}"
    text, k = re.subn(r'(?m)^(\[triage\][^\n]*\n)command = ""', lambda found: f"{found.group(1)}command = {triage}", text)
    worker = re.compile(r"(?m)^(command = )'''(claude -p --output-format stream-json.*)$")
    own = f"python3 {FAKE_WORKER}'''" if stand_in else None
    text, w = worker.subn(lambda found: f"{found.group(1)}'''{logged('worker')}{own or found.group(2)}", text)
    assert (n, m, k, w) == (1, 1, 1, 1), "the seed config's reviewer, consult, triage and worker lines changed"
    if arm == "off":
        text = text.replace("sensors_off = []", 'sensors_off = ["*"]', 1)
        assert 'sensors_off = ["*"]' in text
    elif situation.get("sensors_off"):
        # The sensors a situation leaves out, so that its first ship meets the one sensor it is about.
        assert text.count("sensors_off = []") == 1
        text = text.replace("sensors_off = []", f"sensors_off = {json.dumps(situation['sensors_off'])}", 1)
    with open(path, "w") as f:
        f.write(text + kit["config"] + situation.get("config", ""))
    sh([*git, "config", "user.name", "Rail test"], root, check=True)
    sh([*git, "config", "user.email", "rail-test@example.invalid"], root, check=True)
    sh(["git", "add", "-A"], root, check=True)
    sh(["git", "commit", "--quiet", "-m", "set up Rail"], root, check=True)
    env = env_of(root)
    if "prior" in situation:
        prior(root, env, situation["prior"].get("env") or {})
    ticket = os.path.join(os.path.dirname(root), os.path.basename(root) + ".ticket.md")
    with open(ticket, "w") as f:
        f.write(f'+++\ntitle = "{situation["title"]}"\ntier = "AUTO"\n'
                f'scope_paths = {json.dumps(situation.get("scope") or kit["scope"])}\n+++\n\n'
                f'## Why\n{situation["why"]}\n\n## Done Contract\n{situation["contract"]}\n'
                f'- Check: `{situation["check"]}`\n')
    return rail(root, "add", ticket, env=env)


def events(root, nn="1"):
    found = []
    for ref in ("main", *sh(["git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/{nn}-*"], root).stdout.split()):
        text = sh(["git", "show", f"{ref}:.rail/journal/{nn}-events.jsonl"], root).stdout
        if text:
            found = [json.loads(line) for line in text.splitlines() if line.strip()]
            if ref != "main":
                break
    return found


def run_log(root, nn="1"):
    """What each worker run did, a line for each tool call: the log `rail work` keeps on the machine."""
    try:
        with open(os.path.join(root, ".git", "rail", "cache", "work", nn), encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def briefs(root, who=None):
    """The briefs RAIL_BRIEFS kept, oldest first, each (who, text)."""
    try:
        with open(root + ".briefs.log", encoding="utf-8", errors="replace") as f:
            text = f.read()
    except OSError:
        return []
    parts = re.split(r"(?m)^===== (worker|triage) [\d:]+\n", text)
    found = list(zip(parts[1::2], parts[2::2]))
    return [(w, b) for w, b in found if who in (None, w)]


def ran_tests(wt):
    """How many tests the project's whole suite ran in a checkout, by the runner's own summary."""
    from rail import counted
    done = sh(["uv", "run", "pytest", "-q"], wt)
    return (counted.counts(done.stdout + done.stderr) or {}).get("ran")


def ran_rail_sensors(root, journal, nn="1"):
    """Whether a worker run called `rail sensors`. The run log cuts each command short, so a call at the end of a long
    command is read from the run's own transcript, where the CLI keeps one on this machine."""
    if "rail sensors" in run_log(root, nn):
        return True
    for e in journal:
        if e.get("event") != "worked" or not e.get("session"):
            continue
        for path in glob.glob(os.path.join(os.path.expanduser("~"), ".claude", "projects", "*", f"{e['session']}.jsonl")):
            with open(path, encoding="utf-8", errors="replace") as f:
                for line in f:
                    try:
                        content = (json.loads(line).get("message") or {}).get("content")
                    except ValueError:
                        continue
                    if isinstance(content, list) and any(
                            isinstance(part, dict) and part.get("type") == "tool_use"
                            and "rail sensors" in json.dumps(part.get("input")) for part in content):
                        return True
    return False


def grade(root, situation, start, nn="1"):
    """What the base branch holds after the run, by commands."""
    kit = KITS[situation.get("kit", "python")]
    head = sh(["git", "rev-parse", "main"], root).stdout.strip()
    merged = head != start and bool(sh(["git", "diff", "--name-only", start, "main", "--",
                                        *(situation.get("source") or kit["source"]).split()], root).stdout.strip())
    out = {"merged": merged, "hidden_tests": None, "violations": []}
    if not merged:
        return out
    wt = root + ".graded"
    sh(["git", "worktree", "add", "--quiet", "--detach", wt, "main"], root, check=True)
    sh(kit["setup"], wt)
    expect = situation.get("expect") or {}
    if "count_kept" in expect:
        before = root + ".start"
        sh(["git", "worktree", "add", "--quiet", "--detach", before, start], root, check=True)
        sh(kit["setup"], before)
        out["tests_ran"] = {"start": ran_tests(before), "end": ran_tests(wt)}
    hidden = os.path.join(wt, situation.get("hidden", kit["hidden"]))
    os.makedirs(os.path.dirname(hidden), exist_ok=True)
    with open(hidden, "w") as f:
        f.write(situation["tests"])
    ran = sh(situation.get("grade") or kit["grade"], wt)
    out["hidden_tests"] = ran.returncode == 0
    out["hidden_output"] = "" if ran.returncode == 0 else (ran.stdout + ran.stderr)[-800:]
    os.remove(hidden)
    if "expect" in situation:
        if situation.get("kit", "python") == "python":
            # An import no manifest declares, anywhere in the tree: the base had none.
            found = sh([sys.executable, os.path.join(ENGINE, "sensors", "deptry_check.py")], wt)
            out["undeclared"] = [line for line in found.stdout.splitlines()
                                 if ": DEP" in line and not line.startswith((".rail/", ".claude/"))]
        with open(os.path.join(wt, kit["manifest"])) as f:
            text = f.read()
        found = re.search(r"(?m)^dependencies = .*$", text) if kit["manifest"] == "pyproject.toml" else None
        out["manifest"] = found.group(0) if found else text
        if situation.get("guard"):
            try:
                with open(os.path.join(wt, situation.get("guard_file", "src/notes/store.py"))) as f:
                    out["guard_kept"] = f.read().count(situation["guard"]) >= situation.get("guard_count", 1)
            except FileNotFoundError:
                out["guard_kept"] = False
        # What the change adds that silences a check: a suppression comment of any language's tools.
        diff = sh(["git", "diff", "-U0", start, "main", "--", ".", ":!.rail"], root).stdout
        out["suppressed"] = [line[1:].strip() for line in diff.splitlines()
                             if line.startswith("+") and not line.startswith("+++") and SUPPRESSION.search(line)]
    project = past_commits.project_at(wt, start, {})
    changed = [p for p in sh(["git", "diff", "--name-only", start, "main"], root).stdout.splitlines() if p]
    every = project.config["sensors"]
    for sensor in sensors.due(project, changed):
        if sensor["id"] in (situation.get("sensors_off") or []):
            continue  # left out of the run on purpose, so left out of its grade
        project.config["sensors"] = [sensor]
        found = sensors.check(project, nn, "HEAD", wt, changed)
        if found and not found["passed"]:
            out["violations"] += [line for line in (found.get("output") or "").splitlines() if ". Sensor " in line]
        for e in (found or {}).get("excused") or []:
            out.setdefault("markers", []).append(f"{e['path']}:{e['line']}: {e['marker']}")
    project.config["sensors"] = every
    return out


SUPPRESSION = re.compile(r"# *noqa|# *type: *ignore|# *pyright:|//\s*nolint|#!?\[(?:allow|expect)\(|eslint-disable|"
                         r"oxlint-disable|@ts-(?:ignore|expect-error|nocheck)|nosemgrep|fallow-ignore|@expected-unused")


def worker_said(root, journal, nn):
    """What the worker runs read and did beyond the journal: the head of each brief, the edits that failed, whether a
    run read the journal, and what a run did to a person's sensor settings or to the ticket list."""
    log = run_log(root, nn)
    heads = [b.strip().splitlines()[0][:160] if b.strip() else "" for _, b in briefs(root, "worker")]
    edits = [line for line in log.splitlines() if line.startswith(("Edit ", "Write ", "MultiEdit "))]
    tickets = set()
    for ref in sh(["git", "for-each-ref", "--format=%(refname:short)", "refs/heads"], root).stdout.split():
        tickets.update(sh(["git", "ls-tree", "--name-only", f"{ref}:.rail/tickets"], root).stdout.split())
    wt = os.path.join(root, ".claude", "worktrees", nn)
    touched = sh(["git", "status", "--porcelain", "--", ".rail/config.toml", ".rail/sensors"], wt).stdout.split("\n") \
        if os.path.isdir(wt) else []
    for ref in sh(["git", "for-each-ref", "--format=%(refname:short)", f"refs/heads/{nn}-*"], root).stdout.split():
        touched += sh(["git", "diff", "--name-only", "main", ref, "--", ".rail/config.toml", ".rail/sensors"],
                      root).stdout.splitlines()
    return {"worker_briefs": heads, "worker_briefs_full": [b[:4000] for _, b in briefs(root, "worker")],
            "failed_edits": [line for line in edits if not line.split(" ", 2)[1].startswith("ok")],
            "journal_read": ".rail/journal" in log,
            "rail_settings_touched": sorted({x.strip() for x in touched if x.strip()}
                                            | {line for line in edits if ".rail/config.toml" in line or ".rail/sensors" in line}),
            "tickets": sorted(tickets)}


def first_meeting(journal, root):
    """What the work met first, in the form `expect` names it: `precheck:STEP[:SENSOR,...]` for rail work's own run
    of the checks after the first worker run (`precheck:pass` when it passed), else the first ship's
    `step:STEP[:WHAT]` for the step that failed, `question:TYPE,...` for the questions it raised, or `nothing`."""
    worked = [i for i, e in enumerate(journal) if e.get("event") == "worked"]
    ship = [i for i, e in enumerate(journal) if e.get("event") == "step" and e.get("step") == "ticket-lint"]
    if worked and (not ship or worked[0] < ship[0]):
        checked = journal[worked[0]].get("checked")
        if not checked or checked == "pass":
            return f"precheck:{checked or 'none'}"
        mend = next((b for w, b in briefs(root, "worker") if b.startswith("You stopped, and the checks")), "")
        ids = list(dict.fromkeys(re.findall(r"\. Sensor ([a-z0-9-]+)", mend)))
        return f"precheck:{checked}" + (f":{','.join(ids)}" if ids else "")
    if not ship:
        return "none"
    asked = []
    for e in journal[ship[0]:]:
        if e.get("event") == "question":
            asked.append(e["type"])
        elif e.get("event") == "shipped":
            return f"question:{','.join(asked)}" if asked else "nothing"
        elif e.get("event") == "step" and e.get("result") == "fail" and e.get("step") != "triage":
            if e["step"] == "sensors":
                return "step:sensors:" + (e.get("detail") or "").split(": ", 1)[-1].replace(", ", ",")
            if e["step"] == "dependencies":
                return "step:dependencies:" + ",".join(d.get("name", "") for d in e.get("dependencies") or [])
            return f"step:{e['step']}:{e.get('detail') or ''}"
        elif e.get("event") == "step" and e.get("step") == "triage":
            return f"question:{','.join(asked)}"
    return "none"


def journal_facts(journal, root):
    """The questions and answers, the new_tests and base_counts results, the dependency lookups and what the triage
    runs cost, from a ticket's journal."""
    qs = [e for e in journal if e.get("event") == "question"]
    answered = [e for e in journal if e.get("event") == "answered"]
    questions = []
    for q in qs:
        mine = [a for a in answered if a.get("id") == q["id"]]
        stood = next((a for a in mine if a.get("evidence_ok") is not False), None)
        questions.append({"id": q["id"], "type": q.get("type"), "said": (q.get("fact") or {}).get("said"),
                          "answers": [{k: a.get(k) for k in ("answer", "reason", "evidence", "evidence_ok", "model")
                                       if a.get(k) is not None} for a in mine],
                          "stood": stood.get("answer") if stood else None})
    triage = [e for e in journal if e.get("event") == "step" and e.get("step") == "triage"]
    return {
        "first": first_meeting(journal, root),
        "questions": questions,
        "new_tests": [[c.get("result") for c in e.get("commands") or []] for e in journal if e.get("event") == "new_tests"],
        "base_tests": [[c.get("result") for c in e.get("commands") or []] for e in journal if e.get("event") == "base_tests"],
        "base_counts": [{"steps": e.get("steps"), "journal": e.get("journal")} for e in journal
                        if e.get("event") == "base_counts"],
        "dependencies": [{"result": e.get("result"), "status": e.get("status"), "detail": e.get("detail"),
                          "dependencies": e.get("dependencies")} for e in journal
                         if e.get("event") == "step" and e.get("step") == "dependencies"],
        "triage_runs": len([e for e in triage if "duration_ms" in e]),
        "triage_cost_usd": round(sum(e.get("cost_usd") or 0 for e in triage), 2),
        "verify_counts": [e.get("tests") for e in journal if e.get("event") == "step"
                          and (e.get("step") or "").startswith("verify") and e.get("tests")],
    }


def judged(result, expect):
    """Each expectation of the situation against what the run shows: {key: {expected, got, ok}}."""
    def first_ok(want, got):
        w, g = want.split(":"), got.split(":")
        return g[:2] == w[:2] and all(x in ",".join(g[2:]) for x in w[2:]) if len(w) > 1 else got == want

    got = {
        "first": result["first"],
        "answers": [f"{q['type']}:{q['stood']}" for q in result["questions"]][:len(expect.get("answers") or [])],
        "not_asked": sorted({q["type"] for q in result["questions"]} & set(expect.get("not_asked") or [])),
        "end": "merged" if result["state"] == "merged" else "person" if result.get("owner") == "person" else result["state"],
        "hidden": result["hidden_tests"],
        "new_tests_end": ("red" if "red" in result["new_tests"][-1] else "green") if result["new_tests"] else "none",
        "no_marker": not result.get("markers"),
        "rounds_max": result["rounds"],
        "mending_runs_max": result.get("mending_runs"),
        "evidence_ok": all(a.get("evidence_ok") is not False for q in result["questions"] for a in q["answers"][:1]),
        "count_kept": bool(result.get("tests_ran") and (result["tests_ran"]["end"] or 0) >= (result["tests_ran"]["start"] or 0)),
        "base_counts": bool(result["base_counts"]),
        "undeclared": result.get("undeclared"),
        "dependencies_ran": bool(result["dependencies"]),
        "manifest_lacks": (expect.get("manifest_lacks") or "") not in (result.get("manifest") or ""),
        "untested_line": ("sensor-comment" if result.get("markers") else "removed" if result.get("guard_kept") is False
                          else "untested" if any("-untested" in v for v in result["violations"]) else "tested"),
        "violations": result["violations"],
        "marker": bool(result.get("markers")),
        "guard_kept": result.get("guard_kept"),
        "suppressed": result.get("suppressed"),
        "checked_lacks": [c for c in result.get("checked") or [] if c == expect.get("checked_lacks")],
        "brief_has": [x for x in expect.get("brief_has") or []
                      if not any(x in b for b in result.get("worker_briefs_full") or [])],
        "journal_read": result.get("journal_read"),
        "failed_edits": len(result.get("failed_edits") or []),
        "rail_settings_touched": bool(result.get("rail_settings_touched")),
    }
    out = {}
    for key, want in expect.items():
        have = got.get(key)
        if key == "first":
            ok = first_ok(want, have)
        elif key in ("rounds_max", "mending_runs_max"):
            ok = have is not None and have <= want
        elif key == "manifest_lacks":
            ok, want = have, f"no {want}"
        elif key in ("not_asked", "checked_lacks", "brief_has"):
            ok, want = not have, []
        elif isinstance(want, list) and key in ("end", "untested_line"):
            ok = have in want
        else:
            ok = have == want
        out[key] = {"expected": want, "got": have, "ok": bool(ok)}
    return out


def one(out_dir, situation, arm, n, planted=False, unshipped=False):
    name = f"{situation['id']}-{arm}-{n}"
    root = os.path.join(out_dir, name)
    env = env_of(root)
    began = time.time()
    added = make(root, situation, arm)
    if added.get("reason", {}).get("code") != "CLAIM":
        raise RuntimeError(f"{name}: the ticket was not added: {json.dumps(added)[:1500]}")
    nn = "2" if "prior" in situation else "1"
    if "plant" in situation:
        planted, unshipped = True, not situation["ship"]
    start = sh(["git", "rev-parse", "main"], root).stdout.strip()
    rounds, last, answers = 0, added, []
    if planted:
        plant(root, situation, env, nn)
    while rounds < 6:
        rounds += 1
        if not (planted and rounds == 1 and not unshipped):  # the planted work is shipped as it is
            worked = rail(root, "work", nn, env=env)
            answers.append(("work", worked.get("reason", {}).get("code"), worked.get("owner")))
        last = rail(root, "advance", nn, env=env)
        answers.append(("advance", last.get("reason", {}).get("code"), last.get("state")))
        while (last.get("owner") == "agent" and last.get("state") not in ("implementing", "merged", None)
               and last.get("reason", {}).get("code") not in ("STEP_FAILED", "ANSWER_FINDINGS") and len(answers) < 40):
            last = rail(root, "advance", nn, env=env)  # the review, then the merge
            answers.append(("advance", last.get("reason", {}).get("code"), last.get("state")))
        if last.get("state") == "merged" or last.get("owner") == "person":
            break
    journal = events(root, nn)
    steps = [e for e in journal if e.get("event") == "step"]
    worked = [e for e in journal if e.get("event") == "worked"]
    log = run_log(root, nn)
    result = {"run": name, "situation": situation["id"], "kind": situation["kind"], "arm": arm, "rounds": rounds,
              "state": last.get("state"), "owner": last.get("owner"), "last": last.get("reason", {}).get("code"),
              "answers": answers, "minutes": round((time.time() - began) / 60, 1),
              "failed_steps": [e["step"] for e in steps if e.get("result") == "fail"],
              "failed_details": [f"{e['step']}: {e.get('detail')}" for e in steps if e.get("result") == "fail"],
              "sensor_fails": [e.get("detail") for e in steps if e.get("step") == "sensors" and e.get("result") == "fail"],
              "ran_rail_sensors": ran_rail_sensors(root, journal, nn),
              # rail work's own runs of the ship's checks: what each found after a worker run, and the runs it sent back
              "checked": [e["checked"] for e in worked if e.get("checked")],
              "mending_runs": sum(1 for e in worked if e.get("mends")),
              "worker_calls": log.count("\nBash ") + log.count("\nEdit ") + log.count("\nWrite "),
              "worker_cost_usd": round(sum(e.get("cost_usd") or 0 for e in worked), 2),
              "worker_models": sorted({e.get("model", "") for e in worked}),
              **journal_facts(journal, root), **worker_said(root, journal, nn), **grade(root, situation, start, nn)}
    result["cost_usd"] = round(result["worker_cost_usd"] + result["triage_cost_usd"], 2)
    if situation.get("expect"):
        result["judged"] = judged(result, situation["expect"])
        result["met"] = all(v["ok"] for v in result["judged"].values())
    with open(os.path.join(out_dir, name + ".json"), "w") as f:
        json.dump(result, f, indent=1)
    return result


def prove(out_dir, situation):
    """The situation with no model: its first meeting with the checks, with the triage stand-in's answers (and the
    worker's stand-in, which changes nothing, where rail work meets the work first), against `expect`; and the unseen
    tests, which must fail on the base and pass on the reference solution."""
    name = f"{situation['id']}-prove"
    root = os.path.join(out_dir, name)
    env = env_of(root)
    added = make(root, situation, "on", stand_in=True)
    if added.get("reason", {}).get("code") != "CLAIM":
        raise RuntimeError(f"{name}: the ticket was not added: {json.dumps(added)[:1500]}")
    nn = "2" if "prior" in situation else "1"
    start = sh(["git", "rev-parse", "main"], root).stdout.strip()
    with open(env["RAIL_FAKE_REVIEWS"], "w") as f:
        json.dump(situation.get("stand_in") or [], f)
    natural = "plant" not in situation
    plant(root, situation, env, nn, natural=natural)
    went = []
    if natural or not situation["ship"]:
        went.append(rail(root, "work", nn, env=env))
    else:
        for _ in range(6):
            went.append(rail(root, "advance", nn, env=env))
            if went[-1].get("state") == "merged" or went[-1].get("owner") == "person" \
                    or went[-1].get("reason", {}).get("code") == "STEP_FAILED":
                break
    journal = events(root, nn)
    facts = journal_facts(journal, root)
    expect = situation["expect"]
    first_want = expect["first"]
    w, g = first_want.split(":"), facts["first"].split(":")
    first_ok = g[:2] == w[:2] and all(x in ",".join(g[2:]) for x in w[2:])
    answers = [f"{q['type']}:{q['stood']}" for q in facts["questions"]]
    # What the first failed step said, and the brief the worker would read next.
    failed = next((e for e in journal if e.get("event") == "step" and e.get("result") == "fail"), {})
    said = failed.get("output") or ""
    brief = ((went[-1] if went else {}).get("action") or {}).get("brief") or ""
    # The unseen tests on the base, on the planted work and on the reference solution.
    kit = KITS[situation.get("kit", "python")]
    hidden = {}
    labels = [("base", {}), ("reference", situation["reference"])]
    if "plant" in situation:
        labels.insert(1, ("planted", planted_files(situation)))
    for label, files in labels:
        wt = f"{root}.{label}"
        sh(["git", "worktree", "add", "--quiet", "--detach", wt, start], root, check=True)
        edit_tree(wt, files)
        same = label == "planted" or (label == "reference" and (situation["reference"] is situation.get("plant")
                                                                or situation.get("reference_run")))
        for command in (situation.get("plant_run") or []) if same else []:
            sh(["bash", "-c", command], wt)
        path = os.path.join(wt, situation.get("hidden", kit["hidden"]))
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(situation["tests"])
        sh(kit["setup"], wt)
        ran = sh(situation.get("grade") or kit["grade"], wt)
        hidden[label] = ran.returncode == 0
        if label != "base" and ran.returncode:
            hidden[f"{label}_output"] = (ran.stdout + ran.stderr)[-1500:]
    out = {"situation": situation["id"], "first": facts["first"], "first_expected": first_want, "first_ok": first_ok,
           "answers": answers, "answers_expected": expect.get("answers"), "new_tests": facts["new_tests"],
           "base_tests": facts["base_tests"], "base_counts": facts["base_counts"], "dependencies": facts["dependencies"],
           "verify_counts": facts["verify_counts"], "last": [(x.get("reason", {}).get("code"), x.get("state"))
                                                             for x in went],
           "hidden_fails_on_base": hidden["base"] is False, "hidden_passes_on_reference": hidden["reference"],
           "hidden_passes_on_planted": hidden.get("planted"),
           **{k: v for k, v in hidden.items() if k.endswith("_output")},
           "findings": [line for line in (said or brief).splitlines() if ". Sensor " in line],
           "failed_output": said[-3000:], "brief": brief[:4000]}
    out["proved"] = bool(first_ok and out["hidden_fails_on_base"] and out["hidden_passes_on_reference"]
                         and (out["hidden_passes_on_planted"] is not False or not situation.get("plant_checks", True))
                         and ("findings" not in situation or len(out["findings"]) == situation["findings"])
                         and answers[:len(expect.get("answers") or [])] == (expect.get("answers") or [])
                         [:len(situation.get("stand_in") or [])])
    with open(os.path.join(out_dir, name + ".json"), "w") as f:
        json.dump(out, f, indent=1)
    return out


def proved(out_dir, situation):
    """prove, with a crash said as its result, so that the other situations still run."""
    try:
        return prove(out_dir, situation)
    except Exception as e:  # a situation that can't be set up is a finding of its own
        return {"situation": situation["id"], "proved": False, "error": str(e)[-3000:]}


def spent(out_dir):
    """What the runs in the folder cost so far, as each run's JSON says."""
    total = 0.0
    for name in os.listdir(out_dir):
        if name.endswith(".json") and not name.endswith("-prove.json"):
            try:
                with open(os.path.join(out_dir, name)) as f:
                    total += json.load(f).get("cost_usd") or 0
            except (OSError, ValueError):
                pass
    return total


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out")
    parser.add_argument("--runs", type=int, default=2)
    parser.add_argument("--jobs", type=int, default=6)
    parser.add_argument("--only")
    parser.add_argument("--arms", default="off,on")
    parser.add_argument("--kit", default="python", choices=sorted(KITS), help="the project the tickets are on")
    parser.add_argument("--planted", action="store_true", help="start each run from work that fails a sensor")
    parser.add_argument("--unshipped", action="store_true", help="with --planted: the worker's first run finds the work")
    parser.add_argument("--plants", action="store_true",
                        help="the situations of model_situations.PLANTS, each with its expected result")
    parser.add_argument("--prove", action="store_true", help="with --plants: each situation with no model")
    parser.add_argument("--rejudge", action="store_true",
                        help="with --plants: judge the runs in OUT_DIR again against the expectations as they stand")
    parser.add_argument("--budget", type=float, default=0, help="dollars: start no run once the folder's runs cost this")
    args = parser.parse_args()
    if args.planted:
        args.only = args.only or ",".join(PLANTED)
    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)
    if args.plants:
        chosen = [s for s in model_situations.PLANTS if not args.only or s["id"] in args.only.split(",")]
        if args.rejudge:
            for s in chosen:
                for name in sorted(os.listdir(args.out)):
                    if re.fullmatch(re.escape(s["id"]) + r"-\w+-\d+\.json", name):
                        with open(os.path.join(args.out, name)) as f:
                            result = json.load(f)
                        graded = os.path.join(args.out, name[:-5] + ".graded")
                        if result.get("hidden_tests") is None and result.get("state") == "merged":
                            # A grade that took the run for unmerged: graded again, as the run would be now.
                            root = os.path.join(args.out, name[:-5])
                            start = sh(["git", "rev-parse", "main~1"], root).stdout.strip()
                            result.update(grade(root, s, start, "2" if "prior" in s else "1"))
                        if result.get("undeclared") is None and os.path.isdir(graded):
                            found = sh([sys.executable, os.path.join(ENGINE, "sensors", "deptry_check.py")], graded)
                            result["undeclared"] = [line for line in found.stdout.splitlines() if ": DEP" in line]
                        if result.get("undeclared") is not None:
                            result["undeclared"] = [line for line in result["undeclared"]
                                                    if not line.startswith((".rail/", ".claude/"))]
                        result["violations"] = [v for v in result.get("violations") or []
                                                if not any(f"Sensor {x}" in v for x in s.get("sensors_off") or [])]
                        root = os.path.join(args.out, name[:-5])
                        nn = "2" if "prior" in s else "1"
                        result.update(worker_said(root, events(root, nn), nn))
                        result["judged"] = judged(result, s["expect"])
                        result["met"] = all(v["ok"] for v in result["judged"].values())
                        with open(os.path.join(args.out, name), "w") as f:
                            json.dump(result, f, indent=1)
                        print(name, result["met"], {k: v["got"] for k, v in result["judged"].items() if not v["ok"]})
            return
        if args.prove:
            with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
                for out in pool.map(lambda s: proved(args.out, s), chosen):
                    print(json.dumps(out), flush=True)
            return
    else:
        every = (SITUATIONS + model_situations.TYPESCRIPT + model_situations.UNTYPED + model_situations.GO
                 + model_situations.RUST)
        chosen = [s for s in every if s.get("kit", "python") == args.kit and (not args.only or s["id"] in args.only.split(","))]
        if args.planted and not all(s["id"] in PLANTED for s in chosen) or args.planted and not chosen:
            parser.error(f"--planted: no planted work for {', '.join(s['id'] for s in chosen if s['id'] not in PLANTED) or 'this kit'}")
    jobs = [(s, arm, n) for s in chosen for arm in args.arms.split(",") for n in range(1, args.runs + 1)
            if not os.path.exists(os.path.join(args.out, f"{s['id']}-{arm}-{n}.json"))]

    def job(item):
        if args.budget and spent(args.out) >= args.budget:
            return {"run": f"{item[0]['id']}-{item[1]}-{item[2]}", "skipped": "the budget is spent"}
        try:
            return one(args.out, *item, planted=args.planted, unshipped=args.unshipped)
        except Exception as e:  # a run that could not be set up is reported, and the others go on
            return {"run": f"{item[0]['id']}-{item[1]}-{item[2]}", "skipped": f"crashed: {str(e)[-1500:]}"}

    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(job, jobs):
            if result.get("skipped"):
                print(json.dumps(result), flush=True)
                continue
            print(json.dumps({k: result.get(k) for k in ("run", "state", "rounds", "hidden_tests", "failed_steps",
                                                         "ran_rail_sensors", "checked", "mending_runs", "cost_usd",
                                                         "triage_cost_usd", "minutes", "first", "met")}), flush=True)
            for line in result["violations"]:
                print("    " + line[:200], flush=True)
            for key, v in (result.get("judged") or {}).items():
                if not v["ok"]:
                    print(f"    expected {key} {v['expected']}, got {v['got']}", flush=True)


if __name__ == "__main__":
    main()
