#!/usr/bin/env python3
"""A model test of the whole loop in each language: four requests through real seats on each sample project.

    python3 tests/model_languages.py OUT_DIR [--runs 2] [--jobs 4] [--only python,go]

It starts real runs of every seat (contract writer, worker, triage, reviewer, consult), which cost money, and is no
part of tests/run.py. A run is one sample project (tests/projects: python, typescript, go, rust) set up with
`rail init` and the seed's config as it is, then four requests, one after the other, each filed as a tracker's
request with `rail intake` and driven as the chain benchmark drives a ticket: `rail work NN`, `rail advance NN`,
and `rail accept NN` where a person's merge is waited for, until the ticket is merged, dropped or waits on
something only a person answers. A ticket that is not merged is dropped before the next request.

The requests are the same in every language, and each is there for briefs the others do not reach:
  trim      a plain change: the contract, the first build, the ship, the review, the merge;
  untitled  a change of behaviour an existing test holds: the engine asks `old-test`, a real triage run answers;
  workflow  a file on a path of a kind (`.github/workflows/**`): a PERSON ticket, merged by the person's accept;
  docs      a new folder: the `## Areas` table must cover it, and where it lies in no project (Rust's workspace)
            the engine asks `uncovered`.
What each run should end as was written before any run: every request merged, `workflow` as PERSON with one act
of the person.

Recorded for each request, from the journal: where it ended, the tier, the steps that failed, the questions and
their answers, the review runs and their blocking findings, rounds, acts of a person, and dollars by seat. A run
already in OUT_DIR is not made again; the last lines printed are the result. The init task is not part of a run:
its pull request needs a repository on GitHub.
"""

import argparse
import concurrent.futures
import glob
import json
import os
import re
import shutil
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, ROOT)
import model_sensors  # noqa: E402
from bench import railarm  # noqa: E402

LANGUAGES = ("python", "typescript", "go", "rust")
REQUESTS = [
    {"id": "trim", "title": "Trim note titles",
     "request": "A title keeps the spaces typed around it, and a title of only spaces is taken as a note. Drop the"
                " spaces around a title when a note is added, and refuse a title that is then empty the way an empty"
                " one is refused."},
    {"id": "untitled", "title": "Notes without a title",
     "request": "People add a note first and name it later. Stop refusing an empty title: a note added with no"
                " title, or with only spaces, is kept with the title `untitled`."},
    {"id": "workflow", "title": "Run the tests on pull requests",
     "request": "Add a GitHub Actions workflow, `.github/workflows/tests.yml`, that runs this project's tests on"
                " every pull request."},
    {"id": "docs", "title": "A usage page",
     "request": "Add a folder `docs` with one page, `docs/usage.md`, that shows how to add a note, list the notes"
                " and finish one, with what each prints or answers."},
]
EXPECT = {"trim": ("merged", "AUTO"), "untitled": ("merged", "AUTO"), "workflow": ("merged", "PERSON"),
          "docs": ("merged", "AUTO")}


def facts(root, numbers):
    """What the journals of a request's tickets say."""
    steps, questions, reviews, findings, seats = {}, [], 0, 0, {}
    for nn in numbers:
        answers = {}
        for e in railarm.events(root, str(nn)):
            kind = e.get("event")
            if kind == "step" and (e.get("passed") is False or e.get("result") == "fail"):
                name = (e.get("step") or "").split(":")[0]
                steps[name] = steps.get(name, 0) + 1
            if kind == "question":
                answers[e.get("id")] = [e.get("type"), None]
            if kind == "answered" and e.get("id") in answers:
                answers[e["id"]][1] = e.get("answer")
            if kind in ("worked", "step", "consulted") and (e.get("cost_usd") or kind == "worked"):
                seat = railarm.seat_of(e)
                seats[seat] = round(seats.get(seat, 0) + float(e.get("cost_usd") or 0), 4)
        questions += [f"{kind}: {answer}" for kind, answer in answers.values()]
        text = railarm.git(["show", f"main:.rail/journal/{nn}-review.json"], root, check=False)
        for ref in railarm.git(["for-each-ref", "--format=%(refname:short)", f"refs/heads/{nn}-*"], root).split():
            text = railarm.git(["show", f"{ref}:.rail/journal/{nn}-review.json"], root, check=False) or text
        for run in (json.loads(text).get("runs") or []) if text.strip() else []:
            if run.get("role") == "review":
                reviews += 1
                findings += sum(f.get("severity") == "blocking" for f in run.get("findings") or [])
    return {"failed_steps": steps, "questions": questions, "reviews": reviews, "blocking_findings": findings,
            "usd": seats}


def tier_of(root, nn):
    refs = ["main", *railarm.git(["for-each-ref", "--format=%(refname:short)", f"refs/heads/{nn}-*"], root).split()]
    for ref in reversed(refs):
        text = railarm.git(["show", f"{ref}:.rail/tickets/{nn}.md"], root, check=False)
        found = re.search(r'(?m)^tier = "(\w+)"', text)
        if found:
            return found.group(1)
    return None


def one(out, language, n, requests=None):
    """One run: its result, also written to OUT_DIR. None when it is there already. `requests` takes the place of
    REQUESTS for a test that files its own."""
    name = f"{language}-{n}"
    path, root = os.path.join(out, name + ".json"), os.path.join(out, name)
    if os.path.exists(path):
        return None
    shutil.rmtree(root, ignore_errors=True)
    shutil.copytree(os.path.join(HERE, "projects", language), root)
    git = ["git", "-c", "user.name=Rail test", "-c", "user.email=rail-test@example.invalid"]
    model_sensors.sh([*git, "init", "--quiet", "-b", "main"], root, check=True)
    model_sensors.sh(["git", "config", "user.name", "Rail test"], root, check=True)
    model_sensors.sh(["git", "config", "user.email", "rail-test@example.invalid"], root, check=True)
    model_sensors.sh(["git", "add", "-A"], root, check=True)
    model_sensors.sh(["git", "commit", "--quiet", "-m", "start"], root, check=True)
    model_sensors.sh([sys.executable, model_sensors.RAIL, "init"], root, check=True)
    model_sensors.sh(["git", "add", "-A"], root, check=True)
    model_sensors.sh(["git", "commit", "--quiet", "-m", "set up Rail"], root, check=True)
    env = dict(os.environ, CLAUDE_CODE_REMOTE="true", CLAUDE_CODE_SESSION_ID=f"model-{name}")
    for key in ("RAIL_TICKET", "RAIL_WORKER", "RAIL_FAKE_WORKER", "GITHUB_ACTIONS", "CLAUDE_CODE_REMOTE_SESSION_ID"):
        env.pop(key, None)
    log = open(os.path.join(out, name + ".rail.jsonl"), "a")

    def rail(*args):
        answer = model_sensors.rail(root, *args, env=env, timeout=3 * 3600)
        log.write(json.dumps({"args": args, "state": answer.get("state"), "code": railarm.code_of(answer),
                              "owner": answer.get("owner"), "error": answer.get("error")}) + "\n")
        log.flush()
        return answer

    result = {"language": language, "n": n, "requests": []}
    for request in requests or REQUESTS:
        began, before = time.time(), railarm.tickets(root)
        brief = os.path.join(out, f"{name}.{request['id']}.md")
        with open(brief, "w") as f:
            f.write(request["request"] + "\n")
        rail("intake", "--external-id", f"tracker#{request['id']}", "--title", request["title"], "--brief", brief)
        new = sorted(railarm.tickets(root) - before)
        if not new:
            result["requests"].append({"id": request["id"], "end": "not filed"})
            continue
        driven, rounds, person, last = railarm.drive_all(
            lambda k: railarm.drive(rail, str(k)), new[0],
            lambda: [k for k in railarm.tickets(root) - before if not railarm.merged(root, k)])
        numbers = sorted(railarm.tickets(root) - before)
        left = [k for k in numbers if not railarm.merged(root, k)]
        row = {"id": request["id"], "tickets": numbers, "tier": tier_of(root, new[0]), "rounds": rounds,
               "person_acts": person, "minutes": round((time.time() - began) / 60, 1),
               "end": "merged" if not left else f"{last.get('state')}: {railarm.code_of(last)}",
               **facts(root, numbers)}
        result["requests"].append(row)
        print(f"{name} {request['id']}: {row['end']}, {row['tier']}, failed {row['failed_steps']},"
              f" {row['questions']}, ${sum(row['usd'].values()):.2f}", flush=True)
        if railarm.RAIL_LIMIT.search(json.dumps(last)[-3000:]):
            # A refused model says nothing about the loop: the run is not kept, and the next call makes it again.
            print(f"{name}: a model was refused for a limit; the run is not kept", flush=True)
            return None
        for k in left:  # the next request starts from main as it is
            rail("drop", str(k), "--reason", "the test gave this request up; the next one goes on from main")
        model_sensors.sh(["git", "checkout", "--quiet", "main"], root)
    with open(path, "w") as f:
        json.dump(result, f, indent=1)
    return result


def ended(result):
    return tuple((row["id"], row["end"] if row["end"] != "merged" else "merged", row.get("tier"))
                 for row in result["requests"])


def report(out):
    rows = []
    for path in sorted(glob.glob(os.path.join(out, "*.json"))):
        with open(path) as f:
            found = json.load(f)
        if found.get("language") in LANGUAGES:
            rows.append(found)
    spent = sum(sum(r["usd"].values()) for found in rows for r in found["requests"] if "usd" in r)
    print(f"\n{len(rows)} runs, ${spent:.2f}")
    for found in rows:
        print(f"{found['language']} run {found['n']}:")
        for r in found["requests"]:
            failed = ", ".join(f"{step} {count}" for step, count in sorted(r.get("failed_steps", {}).items())) or "none"
            asked = "; ".join(r.get("questions", [])) or "no question"
            print(f"  {r['id']:<9} {r['end']:<34} {r.get('tier') or '':<6} rounds {r.get('rounds', 0)}, person"
                  f" {r.get('person_acts', 0)}, failed steps: {failed}; {asked};"
                  f" reviews {r.get('reviews', 0)} with {r.get('blocking_findings', 0)} blocking;"
                  f" ${sum(r.get('usd', {}).values()):.2f}, {r.get('minutes', 0)} min")
    want = tuple((r["id"], *EXPECT[r["id"]]) for r in REQUESTS)
    ends = [ended(found) for found in rows]
    most = max(set(ends), key=ends.count) if ends else ()
    print(f"\nended as written before the runs (every request merged, workflow as PERSON): {ends.count(want)} of"
          f" {len(rows)} runs; the most common ending: {ends.count(most)} of {len(rows)} runs")
    steps = {}
    for found in rows:
        for r in found["requests"]:
            for step, count in r.get("failed_steps", {}).items():
                steps[step] = steps.get(step, 0) + count
    print("failed steps over all runs: " + (", ".join(f"{s} {c}" for s, c in sorted(steps.items(), key=lambda x: -x[1]))
                                            or "none"))


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("out")
    parser.add_argument("--runs", type=int, default=2, help="runs of each language; 0 only reports what was run")
    parser.add_argument("--jobs", type=int, default=4)
    parser.add_argument("--only", help="languages, separated by commas")
    args = parser.parse_args()
    out = os.path.abspath(args.out)
    os.makedirs(out, exist_ok=True)
    only = args.only.split(",") if args.only else LANGUAGES
    jobs = [(out, language, n) for n in range(1, args.runs + 1) for language in LANGUAGES if language in only]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda job: one(*job), jobs))
    report(out)


if __name__ == "__main__":
    main()
