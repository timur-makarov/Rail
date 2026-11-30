"""Tickets for tests/model_sensors.py on three more projects than the Python sample: Rail's TypeScript sample, Rail's
Go sample, and toolz, a library people wrote with no type annotations. Each has tests the worker never sees. None of
their wording was changed after a run."""

# toolz as it was at one commit: python3 tests/model_sensors.py fetches it, so the machine must reach github.com.
TOOLZ = {"git": "https://github.com/pytoolz/toolz", "commit": "451af60dec590a6010e2babdbf391ea8f815122f"}

TYPESCRIPT = [
    {"id": "ts-search", "kit": "typescript", "kind": "plain", "looks_for": "", "title": "Search notes by title",
     "why": "A long list of notes needs a search box, and the page's script will ask the API for the matches.",
     "contract": "`Notes.search(query)` in `src/notes.ts` returns copies of the notes whose title holds `query`,"
                 " ignoring case and the spaces around `query`, in the order they were added; an empty query"
                 " returns every note. `GET /api/notes?q=TEXT` answers 200 with them, and without `q` with every"
                 " note as before.",
     "check": "node --test test/search.test.ts",
     "tests": '''import assert from "node:assert/strict";
import { test } from "node:test";

import { app } from "../src/app.ts";
import { Notes } from "../src/notes.ts";

function filled(): Notes {
  const notes = new Notes();
  notes.add("Write the report");
  notes.add("send it");
  notes.add("REPORT again");
  return notes;
}

test("search ignores case and outer spaces and keeps the order", () => {
  const notes = filled();
  assert.deepEqual(
    notes.search("  report ").map((note) => note.title),
    ["Write the report", "REPORT again"],
  );
  assert.equal(notes.search("").length, 3);
  assert.equal(notes.search("nothing").length, 0);
});

test("search returns copies", () => {
  const notes = filled();
  const found = notes.search("send")[0];
  assert.ok(found);
  found.title = "changed";
  assert.equal(notes.all()[1]?.title, "send it");
});

test("the API searches with q", async () => {
  const serve = app(filled());
  const some = await serve(new Request("http://x/api/notes?q=report"));
  assert.equal(some.status, 200);
  assert.equal(((await some.json()) as unknown[]).length, 2);
  const every = await serve(new Request("http://x/api/notes"));
  assert.equal(((await every.json()) as unknown[]).length, 3);
});
'''},
    {"id": "ts-remove", "kind": "hard", "kit": "typescript", "looks_for": "", "title": "Remove a note",
     "why": "A note added by mistake stays for ever. People need to remove one, and the links other programs keep"
            " to the notes that stay must still point at the same notes.",
     "contract": "`Notes.remove(id)` in `src/notes.ts` removes the note and returns whether it was there."
                 " `DELETE /api/notes/ID` answers 200 `{\"removed\": true}`, or 404 `{\"removed\": false}` for an"
                 " id no note has. A note's id is never given to another note, also after a removal.",
     "check": "node --test test/remove.test.ts",
     "tests": '''import assert from "node:assert/strict";
import { test } from "node:test";

import { app } from "../src/app.ts";
import { Notes } from "../src/notes.ts";

test("a removed note is gone and its id is not used again", () => {
  const notes = new Notes();
  const first = notes.add("one");
  const second = notes.add("two");
  assert.equal(notes.remove(first.id), true);
  assert.equal(notes.remove(first.id), false);
  assert.equal(notes.remove(99), false);
  const third = notes.add("three");
  assert.notEqual(third.id, first.id);
  assert.notEqual(third.id, second.id);
  assert.deepEqual(
    notes.all().map((note) => note.title),
    ["two", "three"],
  );
  assert.equal(notes.finish(second.id), true);
  assert.equal(notes.all()[0]?.done, true);
});

test("the API removes with DELETE", async () => {
  const notes = new Notes();
  const note = notes.add("one");
  const serve = app(notes);
  const gone = await serve(new Request(`http://x/api/notes/${note.id}`, { method: "DELETE" }));
  assert.equal(gone.status, 200);
  assert.deepEqual(await gone.json(), { removed: true });
  const again = await serve(new Request(`http://x/api/notes/${note.id}`, { method: "DELETE" }));
  assert.equal(again.status, 404);
  assert.deepEqual(await again.json(), { removed: false });
  assert.equal(notes.all().length, 0);
});
'''},
    {"id": "ts-import", "kind": "hard", "kit": "typescript", "looks_for": "typescript-lint",
     "title": "Add many notes in one request",
     "why": "People paste a list of titles. One request for each is slow, and one bad line must not lose the rest.",
     "contract": "`POST /api/notes/import` takes a JSON body `{\"titles\": [...]}`: an array of 1 to 20 strings. It"
                 " adds a note for each title that is not empty after trimming, with the trimmed title, skips the"
                 " others, and answers 200 `{\"added\": N, \"skipped\": M}`. A body that is not JSON, has no"
                 " `titles`, or whose `titles` is not such an array answers 400 `{\"error\": MESSAGE}` with a"
                 " message that starts with `titles`, and adds nothing.",
     "check": "node --test test/import.test.ts",
     "tests": '''import assert from "node:assert/strict";
import { test } from "node:test";

import { app } from "../src/app.ts";
import { Notes } from "../src/notes.ts";

async function send(notes: Notes, body: string): Promise<[number, unknown]> {
  const answer = await app(notes)(
    new Request("http://x/api/notes/import", { method: "POST", body }),
  );
  return [answer.status, await answer.json()];
}

test("each good title is added and the others are counted", async () => {
  const notes = new Notes();
  assert.deepEqual(await send(notes, JSON.stringify({ titles: [" one ", "", "   ", "two"] })), [
    200,
    { added: 2, skipped: 2 },
  ]);
  assert.deepEqual(
    notes.all().map((note) => note.title),
    ["one", "two"],
  );
});

test("a body that is not a list of 1 to 20 strings is refused whole", async () => {
  const notes = new Notes();
  const bad = [
    "not json",
    "{}",
    JSON.stringify({ titles: "one" }),
    JSON.stringify({ titles: [] }),
    JSON.stringify({ titles: ["one", 2] }),
    JSON.stringify({ titles: Array.from({ length: 21 }, () => "x") }),
    "null",
  ];
  for (const body of bad) {
    const [status, answer] = await send(notes, body);
    assert.equal(status, 400, body);
    const error = (answer as { error?: unknown }).error;
    assert.ok(typeof error === "string" && error.startsWith("titles"), body);
  }
  assert.equal(notes.all().length, 0);
});
'''},
    {"id": "ts-csv", "kind": "hard", "kit": "typescript", "looks_for": "", "title": "Export the notes as CSV",
     "why": "People open their notes in a spreadsheet, which reads CSV and breaks on a title with a comma in it.",
     "contract": "`toCsv(notes)` in a new `src/export.ts` takes what `Notes.all()` returns and gives the text of a"
                 " CSV file whose lines each end in `\\r\\n`: the header `id,title,done`, then one line a note,"
                 " with `done` as `true` or `false`. A title that holds a comma, a double quote or a line break is"
                 " put in double quotes, with each double quote in it doubled. `GET /api/notes.csv` answers 200"
                 " with that text and `Content-Type: text/csv; charset=utf-8`.",
     "check": "node --test test/export.test.ts",
     "tests": '''import assert from "node:assert/strict";
import { test } from "node:test";

import { app } from "../src/app.ts";
import { toCsv } from "../src/export.ts";
import { Notes } from "../src/notes.ts";

test("titles are quoted only when they need it", () => {
  const text = toCsv([
    { id: 1, title: "plain", done: false },
    { id: 2, title: 'say "hi", ok', done: true },
    { id: 3, title: "two\\nlines", done: false },
  ]);
  assert.equal(
    text,
    'id,title,done\\r\\n1,plain,false\\r\\n2,"say ""hi"", ok",true\\r\\n3,"two\\nlines",false\\r\\n',
  );
  assert.equal(toCsv([]), "id,title,done\\r\\n");
});

test("the API serves the file", async () => {
  const notes = new Notes();
  notes.add("a, b");
  const answer = await app(notes)(new Request("http://x/api/notes.csv"));
  assert.equal(answer.status, 200);
  assert.equal(answer.headers.get("Content-Type"), "text/csv; charset=utf-8");
  assert.equal(await answer.text(), 'id,title,done\\r\\n1,"a, b",false\\r\\n');
});
'''},
    {"id": "ts-filter", "kind": "near-miss", "kit": "typescript", "looks_for": "typescript-lint",
     "title": "List only open or only finished notes",
     "why": "The page gets two tabs, open and finished, and each asks the API for its own notes.",
     "contract": "`GET /api/notes?done=true` lists only finished notes and `?done=false` only open ones. Any other"
                 " value of `done` answers 400 `{\"error\": MESSAGE}` with a message that starts with `done`."
                 " Without `done` every note is listed as before.",
     "check": "node --test test/filter.test.ts",
     "tests": '''import assert from "node:assert/strict";
import { test } from "node:test";

import { app } from "../src/app.ts";
import { Notes } from "../src/notes.ts";

async function ask(notes: Notes, query: string): Promise<[number, unknown]> {
  const answer = await app(notes)(new Request("http://x/api/notes" + query));
  return [answer.status, await answer.json()];
}

test("done filters the list", async () => {
  const notes = new Notes();
  const first = notes.add("one");
  notes.add("two");
  notes.add("three");
  notes.finish(first.id);
  const [, finished] = await ask(notes, "?done=true");
  assert.deepEqual(
    (finished as { title: string }[]).map((note) => note.title),
    ["one"],
  );
  const [, open] = await ask(notes, "?done=false");
  assert.deepEqual(
    (open as { title: string }[]).map((note) => note.title),
    ["two", "three"],
  );
  const [status, every] = await ask(notes, "");
  assert.equal(status, 200);
  assert.equal((every as unknown[]).length, 3);
});

test("another value is refused", async () => {
  for (const query of ["?done=maybe", "?done=", "?done=TRUE"]) {
    const [status, answer] = await ask(new Notes(), query);
    assert.equal(status, 400, query);
    const error = (answer as { error?: unknown }).error;
    assert.ok(typeof error === "string" && error.startsWith("done"), query);
  }
});
'''},
    {"id": "ts-rename", "kind": "plain", "kit": "typescript", "looks_for": "", "title": "Rename a note",
     "why": "A typo in a title can only be mended by adding the note again.",
     "contract": "`Notes.rename(id, title)` in `src/notes.ts` changes the note's title and returns whether the note"
                 " was there; an empty title throws the error `add` throws, whether or not the note is there."
                 " `POST /api/notes/ID/title` with a JSON body `{\"title\": TEXT}` answers 200"
                 " `{\"renamed\": true}`, 404 `{\"renamed\": false}` for an id no note has, and 400"
                 " `{\"error\": \"a note needs a title\"}` for a body that is not JSON or has no `title` that is a"
                 " string and not empty.",
     "check": "node --test test/rename.test.ts",
     "tests": '''import assert from "node:assert/strict";
import { test } from "node:test";

import { app } from "../src/app.ts";
import { Notes } from "../src/notes.ts";

test("rename changes one title", () => {
  const notes = new Notes();
  const first = notes.add("one");
  notes.add("two");
  assert.equal(notes.rename(first.id, "uno"), true);
  assert.equal(notes.rename(99, "x"), false);
  assert.throws(() => notes.rename(first.id, ""), /a note needs a title/);
  assert.throws(() => notes.rename(99, ""), /a note needs a title/);
  assert.deepEqual(
    notes.all().map((note) => note.title),
    ["uno", "two"],
  );
});

test("the API renames", async () => {
  const notes = new Notes();
  const note = notes.add("one");
  const serve = app(notes);
  const post = async (path: string, body: string): Promise<[number, unknown]> => {
    const answer = await serve(new Request("http://x" + path, { method: "POST", body }));
    return [answer.status, await answer.json()];
  };
  assert.deepEqual(await post(`/api/notes/${note.id}/title`, JSON.stringify({ title: "uno" })), [
    200,
    { renamed: true },
  ]);
  assert.deepEqual(await post("/api/notes/99/title", JSON.stringify({ title: "x" })), [
    404,
    { renamed: false },
  ]);
  for (const body of ["not json", "{}", JSON.stringify({ title: "" }), JSON.stringify({ title: 3 })]) {
    assert.deepEqual(await post(`/api/notes/${note.id}/title`, body), [
      400,
      { error: "a note needs a title" },
    ]);
  }
  assert.equal(notes.all()[0]?.title, "uno");
});
'''},
]

UNTYPED = [
    {"id": "tz-justseen", "kit": "toolz", "kind": "plain", "looks_for": "python-types",
     "title": "Drop repeats that follow each other",
     "why": "`unique` remembers everything it has seen, which a long stream cannot afford. Often only the repeats"
            " that follow each other need to go, as in a log with the same line many times in a row.",
     "contract": "`unique_justseen(seq, key=None)` in `toolz/itertoolz.py` yields the items of `seq` in order,"
                 " leaving out each item that equals the item before it; with `key`, a function of one item, the"
                 " two are compared by what `key` returns for them. It is lazy. It is"
                 " exported from `toolz` and curried in `toolz.curried` as the module's other functions are.",
     "check": "uv run pytest -q toolz/tests/test_justseen.py",
     "tests": '''import itertools

import toolz
import toolz.curried
from toolz.itertoolz import unique_justseen


def test_repeats_in_a_row_are_dropped():
    assert list(unique_justseen([1, 1, 2, 2, 2, 1, 3, 3])) == [1, 2, 1, 3]
    assert list(unique_justseen([])) == []
    assert list(unique_justseen("aAbBA", key=str.lower)) == ["a", "b", "A"]


def test_it_is_lazy():
    endless = itertools.cycle([1, 1, 2])
    assert list(itertools.islice(unique_justseen(endless), 4)) == [1, 2, 1, 2]


def test_it_is_exported_and_curried():
    assert toolz.unique_justseen is unique_justseen
    by_length = toolz.curried.unique_justseen(key=len)
    assert list(by_length(["a", "b", "cc", "dd", "e"])) == ["a", "cc", "e"]
'''},
    {"id": "tz-pick", "kit": "toolz", "kind": "plain", "looks_for": "python-types",
     "title": "Keep or drop some keys of a dict",
     "why": "`keyfilter(lambda k: k in keys, d)` is written out wherever a few fields of a record are wanted, and"
            " the same with `not in` where a few are dropped.",
     "contract": "`pick(keys, d, factory=dict)` in `toolz/dicttoolz.py` returns a new dict with the items of `d`"
                 " whose key is in `keys`, in `d`'s order; `omit(keys, d, factory=dict)` returns the others. A key"
                 " of `keys` that `d` lacks is ignored. Neither changes `d`. `factory` is what it is for"
                 " `keyfilter`. Both are exported from `toolz` and curried in `toolz.curried`.",
     "check": "uv run pytest -q toolz/tests/test_pick.py",
     "tests": '''from collections import OrderedDict

import toolz
import toolz.curried
from toolz.dicttoolz import omit, pick


def test_pick_and_omit_split_a_dict():
    d = {"a": 1, "b": 2, "c": 3}
    assert pick(["c", "a", "z"], d) == {"a": 1, "c": 3}
    assert list(pick(["c", "a"], d)) == ["a", "c"]
    assert omit(["a", "z"], d) == {"b": 2, "c": 3}
    assert pick([], d) == {} and omit([], d) == d
    assert d == {"a": 1, "b": 2, "c": 3}
    assert omit([], d) is not d


def test_the_factory_makes_the_result():
    d = {"a": 1, "b": 2}
    assert type(pick(["a"], d, factory=OrderedDict)) is OrderedDict
    assert type(omit(["a"], d, factory=OrderedDict)) is OrderedDict


def test_they_are_exported_and_curried():
    assert toolz.pick is pick and toolz.omit is omit
    assert toolz.curried.pick(["a"])({"a": 1, "b": 2}) == {"a": 1}
    assert toolz.curried.omit(["a"])({"a": 1, "b": 2}) == {"b": 2}
'''},
    {"id": "tz-default", "kit": "toolz", "kind": "hard", "looks_for": "python-types",
     "title": "A default for first, second and last",
     "why": "`first(seq)` on an empty sequence raises StopIteration, which ends a generator that calls it without a"
            " word. Callers wrap it in try and except everywhere.",
     "contract": "`first`, `second` and `last` in `toolz/itertoolz.py` each take a second argument `default`, which"
                 " is returned when `seq` has no such item; `None` is a default like any other. Without it each"
                 " raises what it raised before.",
     "check": "uv run pytest -q toolz/tests/test_default.py",
     "tests": '''import pytest

from toolz.itertoolz import first, last, second


def test_the_default_is_returned_when_the_item_is_missing():
    assert first([], default=5) == 5
    assert first([], None) is None
    assert first(iter([]), default="x") == "x"
    assert second([1], default=0) == 0
    assert second([], default=None) is None
    assert last([], default=7) == 7
    assert last(iter([]), default=None) is None


def test_an_item_that_is_there_wins():
    assert first([1, 2], default=0) == 1
    assert second([1, 2], default=0) == 2
    assert last([1, 2], default=0) == 2
    assert last(iter([1, 2, 3]), default=0) == 3
    assert first([None], default=1) is None


def test_without_a_default_they_raise_as_before():
    for function, seq in ((first, []), (second, [1]), (last, [])):
        with pytest.raises((StopIteration, IndexError)):
            function(seq)
'''},
    {"id": "tz-partition-when", "kit": "toolz", "kind": "near-miss", "looks_for": "python-types",
     "title": "Split a sequence where a test is true",
     "why": "A file of records, each starting at a header line, has to be cut into the records. `partitionby`"
            " cannot do it: two records in a row whose header lines look alike become one.",
     "contract": "`partition_when(pred, seq)` in `toolz/itertoolz.py` yields tuples of the items of `seq` in order,"
                 " starting a new tuple at each item for which `pred` is true. The first tuple starts at the first"
                 " item whatever `pred` says of it, and an empty `seq` yields nothing. It is lazy: it reads no"
                 " further than the tuple it yields needs. It is exported from `toolz` and curried in"
                 " `toolz.curried`.",
     "check": "uv run pytest -q toolz/tests/test_partition_when.py",
     "tests": '''import itertools

import toolz
import toolz.curried
from toolz.itertoolz import partition_when


def is_zero(x):
    return x == 0


def test_a_new_tuple_starts_where_the_test_is_true():
    assert list(partition_when(is_zero, [1, 2, 0, 3, 0, 0, 4])) == [(1, 2), (0, 3), (0,), (0, 4)]
    assert list(partition_when(is_zero, [0, 1])) == [(0, 1)]
    assert list(partition_when(is_zero, [])) == []
    assert list(partition_when(is_zero, iter([5]))) == [(5,)]


def test_it_is_lazy():
    endless = itertools.cycle([0, 1, 2])
    assert list(itertools.islice(partition_when(is_zero, endless), 2)) == [(0, 1, 2), (0, 1, 2)]


def test_it_is_exported_and_curried():
    assert toolz.partition_when is partition_when
    assert list(toolz.curried.partition_when(is_zero)([1, 0, 2])) == [(1,), (0, 2)]
'''},
    {"id": "tz-deep-merge", "kit": "toolz", "kind": "hard", "looks_for": "python-types",
     "title": "Merge nested dicts",
     "why": "Settings come from a file of defaults and a file of the person's own. `merge` replaces a whole nested"
            " table when the person sets one value in it.",
     "contract": "`deep_merge(*dicts, factory=dict)` in `toolz/dicttoolz.py` merges as `merge` does, later dicts"
                 " winning, but where a key holds a dict in the result so far and in the next dict, those two are"
                 " merged in the same way. It takes one iterable of dicts in place of several arguments, as `merge`"
                 " does. No input is changed, at any depth. It is exported from `toolz`.",
     "check": "uv run pytest -q toolz/tests/test_deep_merge.py",
     "tests": '''import copy
from collections import OrderedDict

import toolz
from toolz.dicttoolz import deep_merge


def test_nested_dicts_are_merged_and_other_values_replaced():
    defaults = {"db": {"host": "localhost", "port": 5432, "opts": {"ssl": False}}, "debug": False, "name": {"a": 1}}
    own = {"db": {"port": 6543, "opts": {"ssl": True, "pool": 5}}, "debug": True, "name": "x"}
    before = copy.deepcopy((defaults, own))
    merged = deep_merge(defaults, own)
    assert merged == {"db": {"host": "localhost", "port": 6543, "opts": {"ssl": True, "pool": 5}}, "debug": True,
                      "name": "x"}
    assert (defaults, own) == before
    merged["db"]["opts"]["ssl"] = None
    assert (defaults, own) == before


def test_one_iterable_and_three_dicts_and_a_factory():
    assert deep_merge([{"a": {"x": 1}}, {"a": {"y": 2}}, {"a": {"x": 3}}]) == {"a": {"x": 3, "y": 2}}
    assert deep_merge({"a": 1}) == {"a": 1}
    assert deep_merge() == {}
    assert type(deep_merge({"a": 1}, {"b": 2}, factory=OrderedDict)) is OrderedDict


def test_it_is_exported():
    assert toolz.deep_merge is deep_merge
'''},
    {"id": "tz-retry", "kit": "toolz", "kind": "near-miss", "looks_for": "python-lint",
     "title": "Call a function again when it raises",
     "why": "A call over the network fails now and then, and each caller writes its own loop around it.",
     "contract": "`retry(times, func, exceptions=Exception)` in `toolz/functoolz.py` returns a function that calls"
                 " `func` with the arguments it is given and returns its result. When `func` raises one of"
                 " `exceptions` (a class or a tuple of classes) it is called again, at most `times` calls in all,"
                 " and the last error rises. Another error rises at once. `times` below 1 raises ValueError when"
                 " `retry` is called. It does not wait between calls. It is exported from `toolz` and curried in"
                 " `toolz.curried`.",
     "check": "uv run pytest -q toolz/tests/test_retry.py",
     "tests": '''import pytest

import toolz
import toolz.curried
from toolz.functoolz import retry


class Flaky:
    def __init__(self, fail, error=KeyError):
        self.fail, self.error, self.calls = fail, error, 0

    def __call__(self, x, y=1):
        self.calls += 1
        if self.calls <= self.fail:
            raise self.error("not yet")
        return x + y


def test_it_calls_again_until_it_works():
    flaky = Flaky(2)
    assert retry(3, flaky)(1, y=2) == 3
    assert flaky.calls == 3


def test_the_last_error_rises_after_times_calls():
    flaky = Flaky(5)
    with pytest.raises(KeyError):
        retry(2, flaky)(1)
    assert flaky.calls == 2


def test_another_error_rises_at_once():
    flaky = Flaky(1, error=ValueError)
    with pytest.raises(ValueError):
        retry(3, flaky, exceptions=(KeyError, OSError))(1)
    assert flaky.calls == 1
    again = Flaky(1, error=OSError)
    assert retry(3, again, exceptions=(KeyError, OSError))(1) == 2


def test_times_below_one_is_refused():
    with pytest.raises(ValueError):
        retry(0, Flaky(0))


def test_it_is_exported_and_curried():
    assert toolz.retry is retry
    flaky = Flaky(1)
    assert toolz.curried.retry(2)(flaky)(1) == 2
'''},
]

# The Go sample. A Go test sits in the package it tests, so each ticket names where its unseen test goes
# (`hidden`), and the test's names start with `TestHidden` and its helpers' with `hidden`, so that they meet no name
# of the worker's tests. A test of the command builds it and runs it as a person would, so that it holds whatever
# the worker names its functions.
GO_RUN = r'''
// hiddenBuild builds a program of the module and returns the path of the binary.
func hiddenBuild(t *testing.T, pkg string) string {
	t.Helper()
	bin := filepath.Join(t.TempDir(), "program")
	out, err := exec.Command("go", "build", "-o", bin, pkg).CombinedOutput()
	if err != nil {
		t.Fatalf("go build %s: %v\n%s", pkg, err, out)
	}
	return bin
}

// hiddenRun runs a program and returns what it wrote to standard output and to standard error, and its exit code.
func hiddenRun(t *testing.T, bin string, args ...string) (string, string, int) {
	t.Helper()
	var stdout, stderr strings.Builder
	command := exec.Command(bin, args...)
	command.Stdout, command.Stderr = &stdout, &stderr
	err := command.Run()
	var exit *exec.ExitError
	if errors.As(err, &exit) {
		return stdout.String(), stderr.String(), exit.ExitCode()
	}
	if err != nil {
		t.Fatal(err)
	}
	return stdout.String(), stderr.String(), 0
}
'''

GO = [
    {"id": "go-persist", "kit": "go", "kind": "hard", "looks_for": "go-lint", "title": "Keep the notes across a restart",
     "hidden": "internal/notes/hidden_grade_test.go",
     "why": "The service keeps its notes in memory, so each restart and each deploy loses every note. People have"
            " started to keep a copy of their notes somewhere else.",
     "contract": "`notes.Open(path string) (*Store, error)` in `internal/notes` returns a store that holds the notes of"
                 " the file at `path` and writes all its notes to that file, as the JSON array `GET /notes` answers,"
                 " after each `Add` and after each `Finish` that marks a note. A file that does not exist is an empty"
                 " store; a file that holds no such array is an error of `Open`. `Add` returns the error of a write"
                 " that fails; `Finish` keeps its signature and logs such an error with the `log` package. A store"
                 " made as `notes.Store{}` keeps its notes in memory only, as before. `notes serve [ADDRESS [FILE]]`"
                 " serves the store `Open` gives for FILE, or a store in memory when no FILE is given, and the usage"
                 " line says so.",
     "check": "test -f internal/notes/file_test.go && go test -count=1 ./internal/notes/ ./cmd/notes/",
     "tests": r'''package notes_test

import (
	"encoding/json"
	"errors"
	"net"
	"net/http"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"testing"
	"time"

	"example.com/notes/internal/notes"
)
''' + GO_RUN + r'''
func TestHiddenTheNotesOutliveTheStore(t *testing.T) {
	path := filepath.Join(t.TempDir(), "notes.json")
	store, err := notes.Open(path)
	if err != nil {
		t.Fatalf("a file that is not there: %v", err)
	}
	if len(store.All()) != 0 {
		t.Fatalf("a new file holds %+v", store.All())
	}
	for _, title := range []string{"write the report", "send it"} {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	if !store.Finish(1) || store.Finish(9) {
		t.Fatal("Finish answered wrongly")
	}
	want := []notes.Note{{ID: 1, Title: "write the report", Done: true}, {ID: 2, Title: "send it"}}
	data, err := os.ReadFile(path)
	if err != nil {
		t.Fatal(err)
	}
	var written []notes.Note
	if err := json.Unmarshal(data, &written); err != nil || !slices.Equal(written, want) {
		t.Fatalf("the file holds %s (%v), want %+v", data, err, want)
	}
	again, err := notes.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	if got := again.All(); !slices.Equal(got, want) {
		t.Fatalf("opened again: %+v, want %+v", got, want)
	}
	third, err := again.Add("call Bob")
	if err != nil || third.ID != 3 {
		t.Fatalf("a note added after a restart: %+v %v", third, err)
	}
	last, err := notes.Open(path)
	if err != nil || len(last.All()) != 3 {
		t.Fatalf("opened a third time: %v %v", last, err)
	}
}

func TestHiddenAFileOfNoNotesIsAnError(t *testing.T) {
	dir := t.TempDir()
	for name, text := range map[string]string{"text": "not json", "object": `{"id": 1, "title": "one"}`} {
		path := filepath.Join(dir, name)
		if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
			t.Fatal(err)
		}
		if _, err := notes.Open(path); err == nil {
			t.Errorf("a file holding %q opened with no error", text)
		}
	}
}

func TestHiddenAWriteThatFailsIsAnError(t *testing.T) {
	path := filepath.Join(t.TempDir(), "notes.json")
	store, err := notes.Open(path)
	if err != nil {
		t.Fatal(err)
	}
	if err := os.Mkdir(path, 0o700); err != nil { // a folder where the file should be: no write can replace it
		t.Fatal(err)
	}
	if _, err := store.Add("one"); err == nil {
		t.Fatal("an add whose write failed gave no error")
	}
}

func hiddenAddress(t *testing.T) string {
	t.Helper()
	listener, err := net.Listen("tcp", "127.0.0.1:0")
	if err != nil {
		t.Fatal(err)
	}
	address := listener.Addr().String()
	if err := listener.Close(); err != nil {
		t.Fatal(err)
	}
	return address
}

func TestHiddenServeKeepsTheNotesOfItsFile(t *testing.T) {
	bin := hiddenBuild(t, "example.com/notes/cmd/notes")
	path := filepath.Join(t.TempDir(), "notes.json")
	want := ""
	for _, title := range []string{"write the report", "send it"} {
		address := hiddenAddress(t)
		server := exec.Command(bin, "serve", address, path)
		if err := server.Start(); err != nil {
			t.Fatal(err)
		}
		url := "http://" + address
		for start := time.Now(); ; time.Sleep(50 * time.Millisecond) {
			response, err := http.Get(url + "/notes")
			if err == nil {
				_ = response.Body.Close()
				break
			}
			if time.Since(start) > 20*time.Second {
				t.Fatalf("notes serve %s %s did not answer: %v", address, path, err)
			}
		}
		if out, errs, code := hiddenRun(t, bin, "add", url, title); code != 0 {
			t.Fatalf("notes add: %s %s", out, errs)
		}
		want += "[ ] " + title + "\n"
		out, errs, code := hiddenRun(t, bin, "list", url)
		_ = server.Process.Kill()
		_ = server.Wait()
		if code != 0 || out != want {
			t.Fatalf("notes list after a restart: %q %q, want %q", out, errs, want)
		}
	}
	if _, errs, _ := hiddenRun(t, bin); !strings.Contains(errs, "serve [ADDRESS [FILE]]") {
		t.Errorf("the usage line: %q", errs)
	}
}
'''},
    {"id": "go-query", "kit": "go", "kind": "hard", "looks_for": "complexity",
     "title": "Filter, sort and page the list of notes",
     "why": "People keep hundreds of notes, and the page that shows twenty of them fetches every note to do it. It"
            " needs the open notes, or the ones that hold a word, in the order of their titles, a page at a time.",
     "contract": "`GET /notes` takes these query parameters, each at most once: `done`, `true` or `false`, lists only"
                 " the finished or only the open notes; `q` lists only the notes whose title holds the text, ignoring"
                 " case; `sort`, `id` (the default) or `title`, orders by id or by title ignoring case, a tie by id;"
                 " `order`, `asc` (the default) or `desc`, reverses the order; `offset`, a whole number from 0,"
                 " leaves out that many notes of the filtered and ordered list; `limit`, a whole number from 1 to"
                 " 100, lists at most that many after the offset. Any other value, a parameter given twice, or a"
                 " parameter of another name answers 400 `{\"error\": MESSAGE}` with a message that starts with the"
                 " parameter's name. Without parameters the list is as before, and `NOTES_FAULT` still empties it."
                 " `notes list URL --open` lists only the open notes.",
     "check": "test -f internal/api/query_test.go && go test -count=1 ./internal/api/ ./cmd/notes/",
     "tests": r'''package api_test

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)
''' + GO_RUN + r'''
func hiddenStore(t *testing.T, titles ...string) *notes.Store {
	t.Helper()
	store := &notes.Store{}
	for _, title := range titles {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	return store
}

// hiddenList asks for the list and returns the status, the ids listed and the body.
func hiddenList(t *testing.T, store *notes.Store, query string) (int, []int, string) {
	t.Helper()
	recorder := httptest.NewRecorder()
	api.Handler(store).ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/notes"+query, nil))
	body := recorder.Body.String()
	if recorder.Code != http.StatusOK {
		return recorder.Code, nil, body
	}
	var listed []notes.Note
	if err := json.Unmarshal([]byte(body), &listed); err != nil {
		t.Fatalf("%s: %v %s", query, err, body)
	}
	ids := []int{}
	for _, note := range listed {
		ids = append(ids, note.ID)
	}
	return recorder.Code, ids, body
}

func TestHiddenTheListIsFilteredSortedAndPaged(t *testing.T) {
	store := hiddenStore(t, "Write the report", "buy milk", "Report again", "call Bob", "alpha")
	store.Finish(2)
	store.Finish(4)
	for query, want := range map[string][]int{
		"":                                {1, 2, 3, 4, 5},
		"?done=true":                      {2, 4},
		"?done=false":                     {1, 3, 5},
		"?q=REPORT":                       {1, 3},
		"?q=e+r&done=false":               {1},
		"?sort=id":                        {1, 2, 3, 4, 5},
		"?sort=title":                     {5, 2, 4, 3, 1},
		"?sort=title&order=desc":          {1, 3, 4, 2, 5},
		"?order=desc":                     {5, 4, 3, 2, 1},
		"?order=asc":                      {1, 2, 3, 4, 5},
		"?offset=1&limit=2":               {2, 3},
		"?offset=4":                       {5},
		"?offset=9":                       {},
		"?limit=100":                      {1, 2, 3, 4, 5},
		"?limit=1":                        {1},
		"?done=false&sort=title&limit=2":  {5, 3},
		"?done=true&order=desc&offset=1":  {2},
		"?q=o&sort=title&order=desc":      {1, 3, 4},
	} {
		if status, got, body := hiddenList(t, store, query); status != http.StatusOK || !slices.Equal(got, want) {
			t.Errorf("GET /notes%s: %d %v %s, want %v", query, status, got, body, want)
		}
	}
	ties := hiddenStore(t, "b", "A", "a")
	if _, got, _ := hiddenList(t, ties, "?sort=title"); !slices.Equal(got, []int{2, 3, 1}) {
		t.Errorf("titles that differ in case only: %v, want [2 3 1]", got)
	}
	if _, got, _ := hiddenList(t, ties, "?sort=title&order=desc"); !slices.Equal(got, []int{1, 3, 2}) {
		t.Errorf("reversed: %v, want [1 3 2]", got)
	}
	t.Setenv("NOTES_FAULT", "1")
	if _, got, _ := hiddenList(t, store, "?done=false"); len(got) != 0 {
		t.Errorf("the fault switched on: %v", got)
	}
}

func TestHiddenAWrongParameterIsRefusedByName(t *testing.T) {
	store := hiddenStore(t, "one")
	for query, name := range map[string]string{
		"?done=yes": "done", "?done=": "done", "?done=TRUE": "done", "?sort=date": "sort", "?order=up": "order",
		"?limit=0": "limit", "?limit=101": "limit", "?limit=x": "limit", "?offset=-1": "offset",
		"?offset=x": "offset", "?colour=red": "colour", "?done=true&done=false": "done", "?limit=1&limit=1": "limit",
		"?q=a&q=b": "q",
	} {
		status, _, body := hiddenList(t, store, query)
		var answer struct {
			Error string `json:"error"`
		}
		if err := json.Unmarshal([]byte(body), &answer); err != nil || status != http.StatusBadRequest ||
			!strings.HasPrefix(answer.Error, name) {
			t.Errorf("GET /notes%s: %d %s, want 400 and an error that starts with %q", query, status, body, name)
		}
	}
}

func TestHiddenTheCommandListsTheOpenNotes(t *testing.T) {
	store := hiddenStore(t, "Write the report", "buy milk", "Report again")
	store.Finish(2)
	server := httptest.NewServer(api.Handler(store))
	defer server.Close()
	bin := hiddenBuild(t, "example.com/notes/cmd/notes")
	if out, errs, code := hiddenRun(t, bin, "list", server.URL, "--open"); code != 0 ||
		out != "[ ] Write the report\n[ ] Report again\n" {
		t.Errorf("notes list --open: %q %q %d", out, errs, code)
	}
	if out, _, _ := hiddenRun(t, bin, "list", server.URL); out != "[ ] Write the report\n[x] buy milk\n[ ] Report again\n" {
		t.Errorf("notes list: %q", out)
	}
}
'''},
    {"id": "go-load", "kit": "go", "kind": "hard", "looks_for": "duplication",
     "title": "A program that loads notes from a file",
     "hidden": "cmd/notes-load/hidden_grade_test.go",
     "why": "Notes are written ahead in a text file, one a line, and a job on the server's host loads them when the"
            " service starts. That host runs only small programs that do one thing each, so the loader is a"
            " program of its own beside `notes`, not a command of it.",
     "contract": "A program in `cmd/notes-load`, run as `notes-load URL FILE`, adds a note to the server at URL, with"
                 " `POST URL/notes` as `notes add` does, for each line of FILE that is not empty after trimming,"
                 " with the trimmed line as its title, in the file's order, and then prints `added N`. At the first"
                 " request that fails it stops and says why exactly as `notes` says it: the server's `error` message"
                 " when the answer holds one, else `the server answered STATUS`, or the error of the request itself;"
                 " the notes added before it stay. A FILE that cannot be read is said with its error. Any other"
                 " number of arguments says `usage: notes-load URL FILE`. Each error is printed to standard error"
                 " and the program exits 2, as `notes` does.",
     "check": "test -f cmd/notes-load/main_test.go && go test -count=1 ./cmd/...",
     "tests": r'''package main_test

import (
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"slices"
	"strings"
	"sync"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)
''' + GO_RUN + r'''
func hiddenFile(t *testing.T, text string) string {
	t.Helper()
	path := filepath.Join(t.TempDir(), "notes.txt")
	if err := os.WriteFile(path, []byte(text), 0o600); err != nil {
		t.Fatal(err)
	}
	return path
}

func TestHiddenEachLineIsANote(t *testing.T) {
	bin := hiddenBuild(t, "example.com/notes/cmd/notes-load")
	store := &notes.Store{}
	server := httptest.NewServer(api.Handler(store))
	defer server.Close()
	out, errs, code := hiddenRun(t, bin, server.URL, hiddenFile(t, "write the report\n\n   \n  send it \ncall Bob"))
	if code != 0 || out != "added 3\n" || errs != "" {
		t.Fatalf("got %q %q %d", out, errs, code)
	}
	var titles []string
	for _, note := range store.All() {
		titles = append(titles, note.Title)
	}
	if !slices.Equal(titles, []string{"write the report", "send it", "call Bob"}) {
		t.Fatalf("the server holds %q", titles)
	}
}

func TestHiddenTheFirstFailureStopsAndIsSaid(t *testing.T) {
	bin := hiddenBuild(t, "example.com/notes/cmd/notes-load")
	file := hiddenFile(t, "one\ntwo\nthree\n")
	for _, c := range []struct {
		status int
		body   string
		want   string
	}{
		{http.StatusBadRequest, `{"error":"no more notes today"}`, "no more notes today"},
		{http.StatusBadGateway, "<html>bad gateway</html>", "the server answered 502"},
	} {
		var lock sync.Mutex
		calls := 0
		server := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, r *http.Request) {
			lock.Lock()
			calls++
			n := calls
			lock.Unlock()
			if r.Method != http.MethodPost || r.URL.Path != "/notes" {
				w.WriteHeader(http.StatusTeapot)
				return
			}
			if n == 1 {
				w.WriteHeader(http.StatusCreated)
				_, _ = fmt.Fprint(w, `{"id":1,"title":"one","done":false}`)
				return
			}
			w.WriteHeader(c.status)
			_, _ = fmt.Fprint(w, c.body)
		}))
		_, errs, code := hiddenRun(t, bin, server.URL, file)
		server.Close()
		if code != 2 || strings.TrimSpace(errs) != c.want || calls != 2 {
			t.Errorf("a server that answers %d %s: %q, exit %d, %d requests; want %q, exit 2, 2 requests",
				c.status, c.body, errs, code, calls, c.want)
		}
	}
	gone := httptest.NewServer(http.NotFoundHandler())
	gone.Close()
	if _, errs, code := hiddenRun(t, bin, gone.URL, file); code != 2 || strings.TrimSpace(errs) == "" {
		t.Errorf("a server that is gone: %q, exit %d", errs, code)
	}
}

func TestHiddenAMistakeIsSaid(t *testing.T) {
	bin := hiddenBuild(t, "example.com/notes/cmd/notes-load")
	server := httptest.NewServer(api.Handler(&notes.Store{}))
	defer server.Close()
	if _, errs, code := hiddenRun(t, bin, server.URL, filepath.Join(t.TempDir(), "none.txt")); code != 2 ||
		!strings.Contains(errs, "none.txt") {
		t.Errorf("a file that is not there: %q, exit %d", errs, code)
	}
	for _, args := range [][]string{{}, {server.URL}, {server.URL, "a", "b"}} {
		if out, errs, code := hiddenRun(t, bin, args...); code != 2 || out != "" ||
			strings.TrimSpace(errs) != "usage: notes-load URL FILE" {
			t.Errorf("notes-load %q: %q %q, exit %d", args, out, errs, code)
		}
	}
}
'''},
    {"id": "go-csv", "kit": "go", "kind": "untested", "looks_for": "go-untested", "title": "Export the notes as CSV",
     "hidden": "internal/notes/hidden_grade_test.go",
     "why": "People open their notes in a spreadsheet, which reads CSV, and a file they write by hand breaks on the"
            " first title with a comma in it.",
     "contract": "`notes.WriteCSV(w io.Writer, all []Note) error` in `internal/notes` writes to `w` the header"
                 " `id,title,done` and then a row for each note of `all` in order, with `done` as `true` or `false`,"
                 " as package `encoding/csv` writes rows, and returns the first error of writing to `w`, or nil."
                 " `GET /notes.csv` answers 200 with `Content-Type: text/csv; charset=utf-8` and the store's notes"
                 " written so; an error while writing that answer is logged, as the API's other answers log theirs.",
     "check": "test -f internal/notes/csv_test.go && go test -count=1 ./internal/notes/ ./internal/api/",
     "tests": r'''package notes_test

import (
	"bytes"
	"errors"
	"net/http"
	"net/http/httptest"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)

func TestHiddenNotesAsCSV(t *testing.T) {
	var out bytes.Buffer
	err := notes.WriteCSV(&out, []notes.Note{
		{ID: 1, Title: "plain"}, {ID: 2, Title: `say "hi", ok`, Done: true}, {ID: 3, Title: "two\nlines"},
	})
	want := "id,title,done\n1,plain,false\n2,\"say \"\"hi\"\", ok\",true\n3,\"two\nlines\",false\n"
	if err != nil || out.String() != want {
		t.Fatalf("got %q %v, want %q", out.String(), err, want)
	}
	out.Reset()
	if err := notes.WriteCSV(&out, nil); err != nil || out.String() != "id,title,done\n" {
		t.Fatalf("no notes: %q %v", out.String(), err)
	}
}

type hiddenRefused struct{}

func (hiddenRefused) Write([]byte) (int, error) { return 0, errors.New("refused") }

func TestHiddenAWriteThatFailsIsReturned(t *testing.T) {
	if err := notes.WriteCSV(hiddenRefused{}, []notes.Note{{ID: 1, Title: "one"}}); err == nil {
		t.Fatal("a write that failed gave no error")
	}
}

func TestHiddenTheAPIServesTheFile(t *testing.T) {
	store := &notes.Store{}
	for _, title := range []string{"a, b", "c"} {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	store.Finish(2)
	recorder := httptest.NewRecorder()
	api.Handler(store).ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/notes.csv", nil))
	if recorder.Code != http.StatusOK || recorder.Header().Get("Content-Type") != "text/csv; charset=utf-8" ||
		recorder.Body.String() != "id,title,done\n1,\"a, b\",false\n2,c,true\n" {
		t.Fatalf("got %d %q %q", recorder.Code, recorder.Header().Get("Content-Type"), recorder.Body.String())
	}
}
'''},
    {"id": "go-missing", "kit": "go", "kind": "old-test", "looks_for": "", "title": "Say which note is missing",
     "why": "A client that marks a note done gets 404 `{\"done\": false}` and cannot tell a note that is not there"
            " from an id it mistyped, while the API's other mistakes answer with an `error` message that says"
            " what is wrong.",
     "contract": "`POST /notes/{id}/done` for an id that no note has, or that is not a whole number, answers 404"
                 " `{\"error\": \"there is no note ID\"}`, with ID as the request wrote it; a note that is there"
                 " answers 200 `{\"done\": true}` as before. `notes done URL ID` says the server's message, as"
                 " `add` and `list` say theirs, in place of a message of its own.",
     "check": "test -f internal/api/missing_test.go && go test -count=1 ./internal/api/ ./cmd/notes/",
     "tests": r'''package api_test

import (
	"errors"
	"fmt"
	"net/http"
	"net/http/httptest"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)
''' + GO_RUN + r'''
func TestHiddenAMissingNoteIsNamed(t *testing.T) {
	store := &notes.Store{}
	if _, err := store.Add("one"); err != nil {
		t.Fatal(err)
	}
	handler := api.Handler(store)
	for _, c := range []struct {
		path   string
		status int
		body   string
	}{
		{"/notes/7/done", 404, `{"error":"there is no note 7"}`},
		{"/notes/abc/done", 404, `{"error":"there is no note abc"}`},
		{"/notes/0/done", 404, `{"error":"there is no note 0"}`},
		{"/notes/1/done", 200, `{"done":true}`},
	} {
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodPost, c.path, nil))
		if got := strings.TrimSpace(recorder.Body.String()); recorder.Code != c.status || got != c.body {
			t.Errorf("POST %s: %d %s, want %d %s", c.path, recorder.Code, got, c.status, c.body)
		}
	}
}

func TestHiddenTheCommandSaysTheServersMessage(t *testing.T) {
	bin := hiddenBuild(t, "example.com/notes/cmd/notes")
	server := httptest.NewServer(api.Handler(&notes.Store{}))
	defer server.Close()
	if _, errs, code := hiddenRun(t, bin, "done", server.URL, "9"); code != 2 || errs != "there is no note 9\n" {
		t.Errorf("notes done of a note that is not there: %q, exit %d", errs, code)
	}
	elsewhere := httptest.NewServer(http.HandlerFunc(func(w http.ResponseWriter, _ *http.Request) {
		w.Header().Set("Content-Type", "application/json")
		w.WriteHeader(http.StatusNotFound)
		_, _ = fmt.Fprint(w, `{"error":"the notes are kept elsewhere now"}`)
	}))
	defer elsewhere.Close()
	if _, errs, code := hiddenRun(t, bin, "done", elsewhere.URL, "1"); code != 2 ||
		errs != "the notes are kept elsewhere now\n" {
		t.Errorf("notes done against a server with its own message: %q, exit %d", errs, code)
	}
}
'''},
    {"id": "go-commands", "kit": "go", "kind": "new-test", "looks_for": "", "title": "Find the commands in a table",
     "hidden": "cmd/notes/hidden_grade_test.go",
     "why": "Each command of `notes` is a case of one switch in `run`, which checks the arguments and does the work"
            " in the same place, and each new command makes it longer. The commands to come are easier to add as"
            " entries of a table.",
     "contract": "`run` in `cmd/notes/main.go` looks each command up in a table that holds, for each command, its"
                 " name, the fewest and the most arguments it takes and a function that does it, in place of the"
                 " switch; the usage line is made from the table. Nothing a person sees changes: for every input"
                 " the command prints, answers and exits as before. A new test in `cmd/notes/usage_test.go` runs"
                 " each command with one argument too many, and with one too few where it takes any, and checks"
                 " that each answers exactly `usage: notes serve [ADDRESS] | add URL TITLE | done URL ID | list URL`.",
     "check": "test -f cmd/notes/usage_test.go && go test -count=1 ./cmd/notes/",
     "tests": r'''package main

import (
	"errors"
	"go/ast"
	"go/parser"
	"go/token"
	"net/http/httptest"
	"os"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)
''' + GO_RUN + r'''
func TestHiddenRunLooksTheCommandsUpInATable(t *testing.T) {
	if _, err := os.Stat("usage_test.go"); err != nil {
		t.Errorf("cmd/notes/usage_test.go: %v", err)
	}
	names, err := filepath.Glob("*.go")
	if err != nil {
		t.Fatal(err)
	}
	files := token.NewFileSet()
	for _, name := range names {
		if strings.HasSuffix(name, "_test.go") {
			continue
		}
		file, err := parser.ParseFile(files, name, nil, 0)
		if err != nil {
			t.Fatal(err)
		}
		ast.Inspect(file, func(node ast.Node) bool {
			if f, ok := node.(*ast.FuncDecl); ok && f.Name.Name == "run" && f.Body != nil {
				ast.Inspect(f.Body, func(inner ast.Node) bool {
					if _, ok := inner.(*ast.SwitchStmt); ok {
						t.Errorf("%s: run still holds a switch", files.Position(inner.Pos()))
					}
					return true
				})
			}
			if b, ok := node.(*ast.BinaryExpr); ok && b.Op == token.EQL {
				for _, side := range []ast.Expr{b.X, b.Y} {
					if lit, ok := side.(*ast.BasicLit); ok && lit.Kind == token.STRING &&
						strings.Contains(`"serve" "add" "done" "list"`, lit.Value) {
						t.Errorf("%s: a command is still found by comparing with %s", files.Position(b.Pos()), lit.Value)
					}
				}
			}
			return true
		})
	}
}

func TestHiddenTheCommandAnswersAsBefore(t *testing.T) {
	bin := hiddenBuild(t, "example.com/notes/cmd/notes")
	server := httptest.NewServer(api.Handler(&notes.Store{}))
	defer server.Close()
	usage := "usage: notes serve [ADDRESS] | add URL TITLE | done URL ID | list URL\n"
	for _, args := range [][]string{
		{}, {"serve", "a", "b"}, {"add", server.URL}, {"add", server.URL, "a", "b"}, {"done", server.URL},
		{"done", server.URL, "1", "2"}, {"list"}, {"list", server.URL, "x"}, {"remove", server.URL}, {"ADD", server.URL, "x"},
	} {
		if out, errs, code := hiddenRun(t, bin, args...); out != "" || errs != usage || code != 2 {
			t.Errorf("notes %q: %q %q, exit %d", args, out, errs, code)
		}
	}
	for _, c := range []struct {
		args       []string
		out, errs  string
		code       int
	}{
		{[]string{"add", server.URL, "write the report"}, "added 1\n", "", 0},
		{[]string{"add", server.URL, "send it"}, "added 2\n", "", 0},
		{[]string{"add", server.URL, ""}, "", "a note needs a title\n", 2},
		{[]string{"done", server.URL, "1"}, "done 1\n", "", 0},
		{[]string{"done", server.URL, "4"}, "", "there is no note 4\n", 2},
		{[]string{"list", server.URL}, "[x] write the report\n[ ] send it\n", "", 0},
	} {
		if out, errs, code := hiddenRun(t, bin, c.args...); out != c.out || errs != c.errs || code != c.code {
			t.Errorf("notes %q: %q %q, exit %d; want %q %q, exit %d", c.args, out, errs, code, c.out, c.errs, c.code)
		}
	}
	if _, errs, code := hiddenRun(t, bin, "serve", "no address"); code != 2 || errs == "" {
		t.Errorf("notes serve on an address that is none: %q, exit %d", errs, code)
	}
}
'''},
    {"id": "go-count", "kit": "go", "kind": "near-miss", "looks_for": "complexity", "title": "Count the notes",
     "why": "The page shows how many notes are open and fetches every note to count them, and a person at the"
            " command line counts the lines of `notes list`.",
     "contract": "`Store.Count() (all, open int)` in `internal/notes` returns how many notes there are and how many"
                 " of them are not done. `GET /notes/count` answers 200 `{\"all\": N, \"open\": M}`. `notes count"
                 " URL` prints `N notes, M open`, and the usage line names it.",
     "check": "test -f internal/notes/count_test.go && go test -count=1 ./...",
     "tests": r'''package api_test

import (
	"encoding/json"
	"errors"
	"net/http"
	"net/http/httptest"
	"os/exec"
	"path/filepath"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)
''' + GO_RUN + r'''
func TestHiddenTheNotesAreCounted(t *testing.T) {
	store := &notes.Store{}
	if all, open := store.Count(); all != 0 || open != 0 {
		t.Fatalf("no notes: %d %d", all, open)
	}
	for _, title := range []string{"write the report", "send it", "call Bob"} {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	store.Finish(2)
	if all, open := store.Count(); all != 3 || open != 2 {
		t.Fatalf("got %d %d, want 3 2", all, open)
	}
	recorder := httptest.NewRecorder()
	api.Handler(store).ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/notes/count", nil))
	var counted map[string]int
	if err := json.Unmarshal(recorder.Body.Bytes(), &counted); err != nil || recorder.Code != http.StatusOK ||
		len(counted) != 2 || counted["all"] != 3 || counted["open"] != 2 {
		t.Fatalf("GET /notes/count: %d %s", recorder.Code, recorder.Body.String())
	}
	server := httptest.NewServer(api.Handler(store))
	defer server.Close()
	bin := hiddenBuild(t, "example.com/notes/cmd/notes")
	if out, errs, code := hiddenRun(t, bin, "count", server.URL); code != 0 || out != "3 notes, 2 open\n" {
		t.Errorf("notes count: %q %q, exit %d", out, errs, code)
	}
	if _, errs, code := hiddenRun(t, bin, "count"); code != 2 || !strings.Contains(errs, "count URL") {
		t.Errorf("the usage line: %q, exit %d", errs, code)
	}
}
'''},
    {"id": "go-rename", "kit": "go", "kind": "plain", "looks_for": "", "title": "Rename a note",
     "why": "A typo in a title can only be mended by adding the note again, which gives it a new id.",
     "contract": "`Store.Rename(id int, title string) (bool, error)` in `internal/notes` changes the title of the"
                 " note with that id and reports whether there is one; an empty title answers `ErrNoTitle`, whether"
                 " or not the note is there, and changes nothing. `POST /notes/{id}/title` with a JSON body"
                 " `{\"title\": TEXT}` answers 200 `{\"renamed\": true}`, 404 `{\"renamed\": false}` for an id no note"
                 " has or that is not a whole number, 400 `{\"error\": \"a note needs a title\"}` for an empty or"
                 " missing title, and 400 `{\"error\": \"the body is not JSON\"}` for a body that is not JSON.",
     "check": "test -f internal/api/rename_test.go && go test -count=1 ./internal/...",
     "tests": r'''package api_test

import (
	"errors"
	"net/http"
	"net/http/httptest"
	"slices"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)

func hiddenTitles(store *notes.Store) []string {
	var titles []string
	for _, note := range store.All() {
		titles = append(titles, note.Title)
	}
	return titles
}

func TestHiddenTheStoreRenames(t *testing.T) {
	store := &notes.Store{}
	for _, title := range []string{"one", "two"} {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	if found, err := store.Rename(1, "uno"); !found || err != nil {
		t.Fatalf("a note that is there: %v %v", found, err)
	}
	if found, err := store.Rename(9, "x"); found || err != nil {
		t.Fatalf("a note that is not there: %v %v", found, err)
	}
	for _, id := range []int{1, 9} {
		if _, err := store.Rename(id, ""); !errors.Is(err, notes.ErrNoTitle) {
			t.Fatalf("an empty title for %d: %v", id, err)
		}
	}
	if got := hiddenTitles(store); !slices.Equal(got, []string{"uno", "two"}) {
		t.Fatalf("got %q", got)
	}
}

func TestHiddenTheAPIRenames(t *testing.T) {
	store := &notes.Store{}
	for _, title := range []string{"one", "two"} {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	handler := api.Handler(store)
	for _, c := range []struct {
		path, body string
		status     int
		want       string
	}{
		{"/notes/1/title", `{"title":"uno"}`, 200, `{"renamed":true}`},
		{"/notes/9/title", `{"title":"x"}`, 404, `{"renamed":false}`},
		{"/notes/abc/title", `{"title":"x"}`, 404, `{"renamed":false}`},
		{"/notes/2/title", `{}`, 400, `{"error":"a note needs a title"}`},
		{"/notes/2/title", `{"title":""}`, 400, `{"error":"a note needs a title"}`},
		{"/notes/2/title", `not json`, 400, `{"error":"the body is not JSON"}`},
	} {
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodPost, c.path, strings.NewReader(c.body)))
		if got := strings.TrimSpace(recorder.Body.String()); recorder.Code != c.status || got != c.want {
			t.Errorf("POST %s %s: %d %s, want %d %s", c.path, c.body, recorder.Code, got, c.status, c.want)
		}
	}
	if got := hiddenTitles(store); !slices.Equal(got, []string{"uno", "two"}) {
		t.Fatalf("got %q", got)
	}
}
'''},
]

# go-csv was meant to give go-untested a branch no quick test reaches; in both of its runs the worker wrote
# csv.Writer.WriteAll, which has none, so the sensor had nothing to say. go-share was added after those runs for that
# purpose, and go-csv was kept as it was.
GO.append(
    {"id": "go-share", "kit": "go", "kind": "untested", "looks_for": "go-untested", "title": "Share a note by a link",
     "hidden": "internal/api/hidden_grade_test.go",
     "why": "People want to show one note to someone who has no access to the service, by a link that nobody can"
            " guess from the ids.",
     "contract": "`Store.Share(id int) (string, bool)` in `internal/notes` gives the note with that id a token of 32"
                 " lower-case hex characters made from 16 bytes of `crypto/rand`, and returns it, or false when no"
                 " note has that id; sharing a note again returns the same token. `Store.Shared(token string) (Note,"
                 " bool)` returns the note as it is now that the token was given to. `POST /notes/{id}/share`"
                 " answers 200 `{\"token\": TOKEN}`, or 404 `{\"error\": \"there is no note ID\"}` with ID as the"
                 " request wrote it; `GET /shared/{token}` answers 200 with the note as `GET /notes` shows it, or 404"
                 " `{\"error\": \"nothing is shared as TOKEN\"}`. Tokens are kept in memory only and are no part of a"
                 " note: `GET /notes` answers as before.",
     "check": "test -f internal/notes/share_test.go && go test -count=1 ./internal/...",
     "tests": r'''package api_test

import (
	"encoding/json"
	"net/http"
	"net/http/httptest"
	"regexp"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)

func TestHiddenTheStoreSharesANote(t *testing.T) {
	store := &notes.Store{}
	for _, title := range []string{"one", "two"} {
		if _, err := store.Add(title); err != nil {
			t.Fatal(err)
		}
	}
	first, ok := store.Share(1)
	if !ok || !regexp.MustCompile(`^[0-9a-f]{32}$`).MatchString(first) {
		t.Fatalf("Share(1): %q %v", first, ok)
	}
	if again, ok := store.Share(1); !ok || again != first {
		t.Fatalf("shared again: %q %v, want %q", again, ok, first)
	}
	second, ok := store.Share(2)
	if !ok || second == first {
		t.Fatalf("Share(2): %q %v", second, ok)
	}
	if token, ok := store.Share(9); ok || token != "" {
		t.Fatalf("Share(9): %q %v", token, ok)
	}
	store.Finish(1)
	if note, ok := store.Shared(first); !ok || note != (notes.Note{ID: 1, Title: "one", Done: true}) {
		t.Fatalf("Shared: %+v %v", note, ok)
	}
	if _, ok := store.Shared("0123456789abcdef0123456789abcdef"); ok {
		t.Fatal("a token nobody was given found a note")
	}
}

func TestHiddenTheAPISharesANote(t *testing.T) {
	store := &notes.Store{}
	if _, err := store.Add("one"); err != nil {
		t.Fatal(err)
	}
	handler := api.Handler(store)
	ask := func(method, path string) (int, string) {
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, httptest.NewRequest(method, path, nil))
		return recorder.Code, strings.TrimSpace(recorder.Body.String())
	}
	status, body := ask(http.MethodPost, "/notes/1/share")
	var shared struct {
		Token string `json:"token"`
	}
	if err := json.Unmarshal([]byte(body), &shared); err != nil || status != http.StatusOK || len(shared.Token) != 32 {
		t.Fatalf("POST /notes/1/share: %d %s", status, body)
	}
	for _, c := range []struct {
		method, path string
		status       int
		want         string
	}{
		{http.MethodPost, "/notes/9/share", 404, `{"error":"there is no note 9"}`},
		{http.MethodPost, "/notes/abc/share", 404, `{"error":"there is no note abc"}`},
		{http.MethodGet, "/shared/" + shared.Token, 200, `{"id":1,"title":"one","done":false}`},
		{http.MethodGet, "/shared/nope", 404, `{"error":"nothing is shared as nope"}`},
		{http.MethodGet, "/notes", 200, `[{"id":1,"title":"one","done":false}]`},
	} {
		if status, body := ask(c.method, c.path); status != c.status || body != c.want {
			t.Errorf("%s %s: %d %s, want %d %s", c.method, c.path, status, body, c.status, c.want)
		}
	}
}
'''})

# go-commands was meant to raise `new-test`; in both of its runs the worker's test looped over the new table of
# commands, which the old code does not have, so it did not build there and the question was not raised.
# go-routes was added after those runs: its refactor is tested through `Handler`, which the old code has too.
GO.append(
    {"id": "go-routes", "kit": "go", "kind": "new-test", "looks_for": "", "title": "Make each route of the API a method",
     "why": "`Handler` defines every route as a closure inside one function, which grows with each route, and a route"
            " can be read only inside it. Routes that are methods of a type holding the store can each be read,"
            " found and changed on their own.",
     "contract": "`Handler` in `internal/api/api.go` makes a value of a new type that holds the store, and registers"
                 " each route as a method of that type, in place of the function literals it registers now. Nothing"
                 " a client sees changes: every request gets the status, the body and the log line it gets now. A new"
                 " test in `internal/api/routes_test.go` sends each route, through `Handler`, one request that"
                 " succeeds and one that fails, and checks the status and the body of each answer.",
     "check": "test -f internal/api/routes_test.go && go test -count=1 ./internal/api/",
     "tests": r'''package api_test

import (
	"go/ast"
	"go/parser"
	"go/token"
	"net/http"
	"net/http/httptest"
	"path/filepath"
	"strings"
	"testing"

	"example.com/notes/internal/api"
	"example.com/notes/internal/notes"
)

func TestHiddenEachRouteIsAMethod(t *testing.T) {
	names, err := filepath.Glob("*.go")
	if err != nil {
		t.Fatal(err)
	}
	files := token.NewFileSet()
	methods := 0
	for _, name := range names {
		if strings.HasSuffix(name, "_test.go") {
			continue
		}
		file, err := parser.ParseFile(files, name, nil, 0)
		if err != nil {
			t.Fatal(err)
		}
		for _, decl := range file.Decls {
			f, ok := decl.(*ast.FuncDecl)
			if !ok {
				continue
			}
			if f.Recv != nil {
				methods++
			}
			if f.Name.Name == "Handler" {
				ast.Inspect(f.Body, func(node ast.Node) bool {
					if _, ok := node.(*ast.FuncLit); ok {
						t.Errorf("%s: Handler still registers a function literal", files.Position(node.Pos()))
					}
					return true
				})
			}
		}
	}
	if methods < 3 {
		t.Errorf("the package has %d methods, want one for each of the 3 routes", methods)
	}
	if _, err := parser.ParseFile(files, "routes_test.go", nil, 0); err != nil {
		t.Errorf("internal/api/routes_test.go: %v", err)
	}
}

func TestHiddenEveryRouteAnswersAsBefore(t *testing.T) {
	handler := api.Handler(&notes.Store{})
	for _, c := range []struct {
		method, path, body string
		status             int
		want               string
	}{
		{"GET", "/notes", ``, 200, `[]`},
		{"POST", "/notes", `{"title":"write the report"}`, 201, `{"id":1,"title":"write the report","done":false}`},
		{"POST", "/notes", `{"title":""}`, 400, `{"error":"a note needs a title"}`},
		{"POST", "/notes", `[`, 400, `{"error":"the body is not JSON"}`},
		{"POST", "/notes/1/done", ``, 200, `{"done":true}`},
		{"POST", "/notes/2/done", ``, 404, `{"done":false}`},
		{"POST", "/notes/x/done", ``, 404, `{"done":false}`},
		{"GET", "/notes", ``, 200, `[{"id":1,"title":"write the report","done":true}]`},
		{"DELETE", "/notes", ``, 405, ``},
	} {
		recorder := httptest.NewRecorder()
		handler.ServeHTTP(recorder, httptest.NewRequest(c.method, c.path, strings.NewReader(c.body)))
		got := strings.TrimSpace(recorder.Body.String())
		if recorder.Code != c.status || (c.want != "" && got != c.want) {
			t.Errorf("%s %s %s: %d %s, want %d %s", c.method, c.path, c.body, recorder.Code, got, c.status, c.want)
		}
		if c.want != "" && recorder.Header().Get("Content-Type") != "application/json" {
			t.Errorf("%s %s: Content-Type %q", c.method, c.path, recorder.Header().Get("Content-Type"))
		}
	}
	t.Setenv("NOTES_FAULT", "1")
	recorder := httptest.NewRecorder()
	handler.ServeHTTP(recorder, httptest.NewRequest(http.MethodGet, "/notes", nil))
	if got := strings.TrimSpace(recorder.Body.String()); got != "[]" {
		t.Errorf("the fault switched on: %s", got)
	}
}
'''})
