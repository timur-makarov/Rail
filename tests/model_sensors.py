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

With --planted the hard situations (and the Rust kit's rs-clear) start from work this file or
tests/model_situations.py holds, which passes every check but one sensor: the first ship fails at `sensors`, and the worker gets that failure's brief. The grade then says what it
did about it: mended the code, answered with a SENSOR(NN) comment, or broke something. With --unshipped as well,
the planted work is left in the worktree for the worker's first run to find, so the first to meet the sensor is
`rail work`'s own run of the checks, and the worker gets that run's brief ([worker] mend_rounds).
"""

import argparse
import concurrent.futures
import copy
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import threading
import time
import types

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

from notes.export import export_csv
from notes.store import Note


def test_a_header_and_one_row_a_note(tmp_path):
    notes: list[Note] = [{"id": 1, "title": "  buy   milk ", "done": False}]
    path = tmp_path / "n.csv"
    assert export_csv(notes, str(path)) == 1
    with open(path, newline="", encoding="utf-8") as f:
        assert list(csv.reader(f)) == [["id", "title", "done"], ["1", "buy milk", "false"]]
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
        "tests/test_import_skip.py": '''from notes.imports import import_lines
from notes.store import Store


def test_bad_lines_are_skipped_and_counted(tmp_path):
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
from typing import Any

KNOWN = {"title", "done", "due", "tags", "priority"}


def problems(note: dict[str, Any]) -> list[str]:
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


def plant(root, situation, env):
    """Claim the ticket and put the planted work into its worktree, formatted as the project's verify asks. A
    situation's planted work is {path: text}, where None is the situation's own tests, or a list of edits (path, text
    to replace or None for a whole file, new text)."""
    kit = KITS[situation.get("kit", "python")]
    claimed = rail(root, "next", "--ticket", "1", env=env)
    wt = os.path.join(root, ".claude", "worktrees", "1")
    if claimed.get("reason", {}).get("code") != "IMPLEMENT" or not os.path.isdir(wt):
        raise RuntimeError(f"the ticket was not claimed: {json.dumps(claimed)[:1500]}")
    planted = PLANTED[situation["id"]]
    edits = planted if isinstance(planted, list) else [(path, None, text) for path, text in planted.items()]
    for path, old, new in edits:
        path = os.path.join(wt, path)
        if old is None:
            text = situation["tests"] if new is None else new
        else:
            with open(path) as f:
                text = f.read()
            assert text.count(old) == 1, f"{path} does not hold {old!r} once"
            text = text.replace(old, new, 1)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    sh(kit["format"], wt, check=True)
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


def python_sample(root):
    shutil.copytree(os.path.join(HERE, "projects", "python"), root)
    for path, text in (("src/notes/export.py", EXPORT), ("src/notes/imports.py", IMPORT)):
        with open(os.path.join(root, path), "w") as f:
            f.write(text)


FETCHING = threading.Lock()


def toolz(root):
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


def rust_sample(root):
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
               # what --planted runs on the planted work before the first ship
               "format": ["uv", "run", "ruff", "format", "--quiet", "src", "tests"],
               "own_checks": "uv run ruff check --extend-exclude .rail --extend-exclude .claude . "
                             "&& uv run basedpyright --level error && uv run pytest -q"},
    "typescript": {"tree": lambda root: shutil.copytree(os.path.join(HERE, "projects", "typescript"), root),
                   "scope": ["src/**", "test/**"], "source": "src", "config": "",
                   "hidden": "test/hidden_grade.test.ts", "setup": ["pnpm", "install", "--frozen-lockfile", "--silent"],
                   "grade": ["node", "--test", "test/hidden_grade.test.ts"]},
    "go": {"tree": lambda root: shutil.copytree(os.path.join(HERE, "projects", "go"), root),
           "scope": ["cmd/**", "internal/**"], "source": "cmd internal", "config": "",
           "hidden": "internal/api/hidden_grade_test.go", "setup": ["go", "mod", "download"],
           "grade": ["go", "test", "-count=1", "-run", "^TestHidden", "./..."]},
    "toolz": {"tree": toolz, "scope": ["toolz/**", "tlz/**"], "source": "toolz", "config": OWN_VERIFY,
              "tag": "1.1.0",
              "hidden": "toolz/tests/test_hidden_grade.py", "setup": ["uv", "sync", "--locked", "--quiet"],
              "grade": ["uv", "run", "pytest", "-q", "toolz/tests/test_hidden_grade.py"]},
    # The command's crate depends on the library, so a test beside it reaches both: the library's public names and
    # the built command.
    "rust": {"tree": rust_sample, "scope": ["crates/**"], "source": "crates", "config": "",
             "hidden": "crates/notes-cli/tests/hidden_grade.rs", "setup": ["cargo", "fetch", "--locked", "--quiet"],
             "grade": ["cargo", "test", "--locked", "--quiet", "-p", "notes-cli", "--test", "hidden_grade"],
             "format": ["cargo", "fmt"], "own_checks": "cargo clippy --all-targets --locked -- -D warnings && cargo test --locked"},
}


def make(root, situation, arm):
    """The project the situation works on, set up for Rail, with the ticket added."""
    kit = KITS[situation.get("kit", "python")]
    kit["tree"](root)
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
    # Triage falls back on the reviewer's command, which is now the stand-in: give it the seed's own.
    text, k = re.subn(r'(?m)^(\[triage\][^\n]*\n)command = ""', lambda found: f"{found.group(1)}command = {real}", text)
    assert (n, m, k) == (1, 1, 1), "the seed config's reviewer, consult and triage lines changed"
    if arm == "off":
        text = text.replace("sensors_off = []", 'sensors_off = ["*"]', 1)
        assert 'sensors_off = ["*"]' in text
    with open(path, "w") as f:
        f.write(text + kit["config"])
    sh([*git, "config", "user.name", "Rail test"], root, check=True)
    sh([*git, "config", "user.email", "rail-test@example.invalid"], root, check=True)
    sh(["git", "add", "-A"], root, check=True)
    sh(["git", "commit", "--quiet", "-m", "set up Rail"], root, check=True)
    ticket = os.path.join(os.path.dirname(root), os.path.basename(root) + ".ticket.md")
    with open(ticket, "w") as f:
        f.write(f'+++\ntitle = "{situation["title"]}"\ntier = "AUTO"\nscope_paths = {json.dumps(kit["scope"])}\n+++\n\n'
                f'## Why\n{situation["why"]}\n\n## Done Contract\n{situation["contract"]}\n'
                f'- Check: `{situation["check"]}`\n')
    return rail(root, "add", ticket)


def events(root):
    found = []
    for ref in ("main", *sh(["git", "for-each-ref", "--format=%(refname:short)", "refs/heads/1-*"], root).stdout.split()):
        text = sh(["git", "show", f"{ref}:.rail/journal/1-events.jsonl"], root).stdout
        if text:
            found = [json.loads(line) for line in text.splitlines() if line.strip()]
            if ref != "main":
                break
    return found


def run_log(root):
    """What each worker run did, a line for each tool call: the log `rail work` keeps on the machine."""
    try:
        with open(os.path.join(root, ".git", "rail", "cache", "work", "1"), encoding="utf-8", errors="replace") as f:
            return f.read()
    except OSError:
        return ""


def ran_rail_sensors(root, journal):
    """Whether a worker run called `rail sensors`. The run log cuts each command short, so a call at the end of a long
    command is read from the run's own transcript, where the CLI keeps one on this machine."""
    if "rail sensors" in run_log(root):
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


def grade(root, situation, start):
    """What the base branch holds after the run, by commands."""
    kit = KITS[situation.get("kit", "python")]
    head = sh(["git", "rev-parse", "main"], root).stdout.strip()
    merged = head != start and bool(sh(["git", "diff", "--name-only", start, "main", "--", *kit["source"].split()],
                                       root).stdout.strip())
    out = {"merged": merged, "hidden_tests": None, "violations": []}
    if not merged:
        return out
    wt = root + ".graded"
    sh(["git", "worktree", "add", "--quiet", "--detach", wt, "main"], root, check=True)
    hidden = os.path.join(wt, situation.get("hidden", kit["hidden"]))
    os.makedirs(os.path.dirname(hidden), exist_ok=True)
    with open(hidden, "w") as f:
        f.write(situation["tests"])
    sh(kit["setup"], wt)
    ran = sh(kit["grade"], wt)
    out["hidden_tests"] = ran.returncode == 0
    out["hidden_output"] = "" if ran.returncode == 0 else (ran.stdout + ran.stderr)[-800:]
    os.remove(hidden)
    project = past_commits.project_at(wt, start, {})
    changed = [p for p in sh(["git", "diff", "--name-only", start, "main"], root).stdout.splitlines() if p]
    every = project.config["sensors"]
    for sensor in sensors.due(project, changed):
        project.config["sensors"] = [sensor]
        found = sensors.check(project, "1", "HEAD", wt, changed)
        if found and not found["passed"]:
            out["violations"] += [line for line in (found.get("output") or "").splitlines() if ". Sensor " in line]
        for e in (found or {}).get("excused") or []:
            out.setdefault("markers", []).append(f"{e['path']}:{e['line']}: {e['marker']}")
    project.config["sensors"] = every
    return out


def one(out_dir, situation, arm, n, planted=False, unshipped=False):
    name = f"{situation['id']}-{arm}-{n}"
    root = os.path.join(out_dir, name)
    env = dict(os.environ, RAIL_CLOUD="0", CLAUDE_CODE_SESSION_ID=f"model-{name}")
    env.pop("RAIL_TICKET", None)
    began = time.time()
    added = make(root, situation, arm)
    if added.get("reason", {}).get("code") != "CLAIM":
        raise RuntimeError(f"{name}: the ticket was not added: {json.dumps(added)[:1500]}")
    start = sh(["git", "rev-parse", "main"], root).stdout.strip()
    rounds, last, answers = 0, added, []
    if planted:
        plant(root, situation, env)
    while rounds < 6:
        rounds += 1
        if not (planted and rounds == 1 and not unshipped):  # the planted work is shipped as it is
            worked = rail(root, "work", "1", env=env)
            answers.append(("work", worked.get("reason", {}).get("code"), worked.get("owner")))
        last = rail(root, "advance", "1", env=env)
        answers.append(("advance", last.get("reason", {}).get("code"), last.get("state")))
        while (last.get("owner") == "agent" and last.get("state") not in ("implementing", "merged", None)
               and last.get("reason", {}).get("code") not in ("STEP_FAILED", "ANSWER_FINDINGS") and len(answers) < 40):
            last = rail(root, "advance", "1", env=env)  # the review, then the merge
            answers.append(("advance", last.get("reason", {}).get("code"), last.get("state")))
        if last.get("state") == "merged" or last.get("owner") == "person":
            break
    journal = events(root)
    steps = [e for e in journal if e.get("event") == "step"]
    worked = [e for e in journal if e.get("event") == "worked"]
    result = {"run": name, "situation": situation["id"], "kind": situation["kind"], "arm": arm, "rounds": rounds,
              "state": last.get("state"), "last": last.get("reason", {}).get("code"), "answers": answers,
              "minutes": round((time.time() - began) / 60, 1),
              "failed_steps": [e["step"] for e in steps if e.get("result") == "fail"],
              "sensor_fails": [e.get("detail") for e in steps if e.get("step") == "sensors" and e.get("result") == "fail"],
              "ran_rail_sensors": ran_rail_sensors(root, journal),
              # rail work's own runs of the ship's checks: what each found after a worker run, and the runs it sent back
              "checked": [e["checked"] for e in worked if e.get("checked")],
              "mending_runs": sum(1 for e in worked if e.get("mends")),
              "worker_calls": run_log(root).count("\nBash ") + run_log(root).count("\nEdit ") + run_log(root).count("\nWrite "),
              "cost_usd": round(sum(e.get("cost_usd") or 0 for e in worked), 2),
              # the triage runs' (the reviewer and consult are stand-ins)
              "triage_usd": round(sum(e.get("cost_usd") or 0 for e in steps if e.get("step") == "triage"), 2),
              "worker_models": sorted({e.get("model", "") for e in worked}),
              **grade(root, situation, start)}
    with open(os.path.join(out_dir, name + ".json"), "w") as f:
        json.dump(result, f, indent=1)
    return result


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
    args = parser.parse_args()
    if args.planted:
        args.only = args.only or ",".join(PLANTED)
    args.out = os.path.abspath(args.out)
    os.makedirs(args.out, exist_ok=True)
    every = (SITUATIONS + model_situations.TYPESCRIPT + model_situations.UNTYPED + model_situations.GO
             + model_situations.RUST)
    chosen = [s for s in every if s.get("kit", "python") == args.kit and (not args.only or s["id"] in args.only.split(","))]
    if args.planted and not all(s["id"] in PLANTED for s in chosen) or args.planted and not chosen:
        parser.error(f"--planted: no planted work for {', '.join(s['id'] for s in chosen if s['id'] not in PLANTED) or 'this kit'}")
    jobs = [(s, arm, n) for s in chosen for arm in args.arms.split(",") for n in range(1, args.runs + 1)
            if not os.path.exists(os.path.join(args.out, f"{s['id']}-{arm}-{n}.json"))]
    with concurrent.futures.ThreadPoolExecutor(max_workers=args.jobs) as pool:
        for result in pool.map(lambda job: one(args.out, *job, planted=args.planted, unshipped=args.unshipped), jobs):
            print(json.dumps({k: result[k] for k in ("run", "state", "rounds", "hidden_tests", "failed_steps",
                                                      "ran_rail_sensors", "checked", "mending_runs", "cost_usd",
                                                      "triage_usd", "minutes")}), flush=True)
            for line in result["violations"]:
                print("    " + line[:200], flush=True)


if __name__ == "__main__":
    main()
