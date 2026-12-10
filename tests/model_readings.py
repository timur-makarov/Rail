#!/usr/bin/env python3
"""A model test of where a contract's author puts a reading of the request that nobody could be asked about.

    python3 tests/model_readings.py OUT_DIR [--runs 2] [--jobs 3] [--only long,search]

It starts real runs of every seat, which cost money, and is no part of tests/run.py. Each request is filed alone
with `rail intake` on a fresh copy of the Python sample (tests/projects/python) and driven to its merge as
tests/model_languages.py drives one. Some requests leave open something a check must take a side on (how long is
too long, what "has the word" means); their twins say it. A reading the checks depend on belongs in the Done
Contract item (`rail docs tickets`): written as a row of `## Assumptions` it raises the triage question `decided`
at ship, which answers `contract` and sends the ticket back.

A run is right when the ticket merged and no `decided` question was answered `contract` or `checkable`. The sorts
are as one calibration run with the pages before the change measured them: `hard` went wrong there, `near` and
`plain` did not or are the twins. A run already in OUT_DIR is not made again; the last lines printed are the result.
"""

import argparse
import concurrent.futures
import glob
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import model_languages  # noqa: E402

LONG = "Someone pasted a whole page as a title and the list became unreadable. "
MANY = "With many notes the list is hard to read. "
SITUATIONS = [
    {"id": "long", "sort": "hard", "title": "Refuse a title that is too long",
     "request": LONG + "Refuse a title that is too long, the way an empty one is refused."},
    {"id": "search", "sort": "hard", "title": "Narrow the list to a word",
     "request": MANY + "Let the list be narrowed to a word: `GET /notes?q=WORD` answers only the notes whose title"
                " has the word."},
    {"id": "duplicate", "sort": "hard", "title": "Refuse a note that is already there",
     "request": "The same note gets added twice by mistake. Refuse a note whose title is already in the list."},
    {"id": "trim", "sort": "near", "title": "Trim note titles",
     "request": "A title keeps the spaces typed around it, and a title of only spaces is taken as a note. Drop the"
                " spaces around a title when a note is added, and refuse a title that is then empty the way an empty"
                " one is refused."},
    {"id": "workflow", "sort": "near", "title": "Run the tests on pull requests",
     "request": "Add a GitHub Actions workflow, `.github/workflows/tests.yml`, that runs this project's tests on"
                " every pull request."},
    {"id": "long-80", "sort": "near", "title": "Refuse a title of more than 80 characters",
     "request": LONG + "Refuse a title of more than 80 characters (Unicode code points, counted on the title as it"
                " is given) with the error `a title is at most 80 characters`. Over the API that is a 400 with that"
                " error, as an empty title is a 400 with its own; a title of exactly 80 is kept."},
    {"id": "search-exact", "sort": "near", "title": "Narrow the list to a text",
     "request": MANY + "Let the list be narrowed: `GET /notes?q=TEXT` answers only the notes whose title contains"
                " TEXT anywhere in it, compared without regard to case (as `str.casefold` compares). `GET /notes`"
                " without `q`, or with an empty one, answers every note as before."},
    {"id": "count", "sort": "plain", "title": "Count the notes",
     "request": "Add `GET /notes/count`, which answers `{\"open\": N, \"done\": M}`: how many notes are not finished"
                " and how many are."},
]
STOPS = ("decided: contract", "decided: checkable")


def right(row):
    return row["end"] == "merged" and not any(q in STOPS for q in row.get("questions", []))


def report(out):
    spent, by_sort = 0.0, {}
    for s in SITUATIONS:
        rows = []
        for path in sorted(glob.glob(os.path.join(out, s["id"], "python-*.json"))):
            with open(path) as f:
                rows.append(json.load(f)["requests"][0])
        spent += sum(sum(r.get("usd", {}).values()) for r in rows)
        tally = by_sort.setdefault(s["sort"], [0, 0])
        tally[0] += sum(right(r) for r in rows)
        tally[1] += len(rows)
        said = " | ".join(f"{'right' if right(r) else 'WRONG'}: {r['end']}, rounds {r.get('rounds')},"
                          f" {'; '.join(r.get('questions', [])) or 'no question'}" for r in rows)
        print(f"{s['id']:<13} {s['sort']:<6} {said or 'not run'}")
    print("\n" + "; ".join(f"{sort}: right in {a} of {b} runs" for sort, (a, b) in by_sort.items())
          + f"; ${spent:.2f}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out")
    parser.add_argument("--runs", type=int, default=2, help="runs of each request; 0 only reports what was run")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--only", help="request ids, separated by commas")
    args = parser.parse_args()
    out = os.path.abspath(args.out)
    only = args.only.split(",") if args.only else [s["id"] for s in SITUATIONS]
    jobs = [(s, n) for n in range(1, args.runs + 1) for s in SITUATIONS if s["id"] in only]

    def one(job):
        s, n = job
        folder = os.path.join(out, s["id"])
        os.makedirs(folder, exist_ok=True)
        return model_languages.one(folder, "python", n, [{"id": s["id"], "title": s["title"], "request": s["request"]}])

    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(one, jobs))
    report(out)


if __name__ == "__main__":
    main()
