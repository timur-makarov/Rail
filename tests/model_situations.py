"""Tickets for tests/model_sensors.py on two more projects than the Python sample: Rail's TypeScript sample, and
toolz, a library people wrote with no type annotations. Each has tests the worker never sees. None of their wording
was changed after a run."""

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
