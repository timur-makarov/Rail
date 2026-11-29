#!/usr/bin/env python3
"""New tests against old code, on real history: what the `new-test` question would have met (rail docs triage).

For each repository old_tests.py names, every one of its last commits that adds or edits a test file and touches
another file is run twice: as it is, then with the parent's version of every file outside the profile's test
paths, as ship does for a ticket. Green both times is the fact that raises `new-test`: no test of the commit fails
without the rest of the commit.

The results are in new-test.json beside this file, with each green commit listed. `red_with_own_tests` counts the
commits whose own tests fail on this machine: nothing can be said about those.

    python3 tests/history/new_tests.py WORK_FOLDER [--repo NAME] [--jobs N]

WORK_FOLDER is the one old_tests.py uses, and old_tests.py makes it. No part of the test suite runs this.
"""

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from old_tests import REPOS, match_any, run, sh, test_globs  # noqa: E402

RESULTS = os.path.join(HERE, "new-test.json")


def parts(clone, parent, commit, globs):
    """(the test files the commit adds or edits, [(status, path)] of the other files it touches)."""
    tests, others = [], []
    for row in sh(["git", "diff", "--name-status", "--no-renames", parent, commit], clone).splitlines():
        status, path = row.split("\t")[0][:1], row.split("\t")[-1]
        if match_any(globs, path):
            if status != "D":
                tests.append(path)
        else:
            others.append((status, path))
    return tests, others


def one(repo, command, globs, folder, commit):
    """One commit in one checkout: None when it is not of the kind, else its row."""
    parents = sh(["git", "rev-list", "--parents", "-n", "1", commit], folder).split()[1:]
    if not parents:
        return None
    tests, others = parts(folder, parents[0], commit, globs)
    if not tests or not others:
        return None
    sh(["git", "checkout", "--quiet", "--force", "--detach", commit], folder)
    sh(["git", "clean", "-fdq"], folder)
    row = {"commit": commit[:12], "subject": sh(["git", "log", "-1", "--format=%s", commit], folder).strip(),
           "tests": tests, "others": [path for _, path in others]}
    green, _ = run(command, folder)
    if not green:
        row["result"] = "red with its own tests"
    else:
        had = [path for status, path in others if status != "A"]
        for at in range(0, len(had), 200):
            sh(["git", "checkout", parents[0], "--", *had[at:at + 200]], folder)
        for status, path in others:
            if status == "A":
                os.remove(os.path.join(folder, path))
        green, _ = run(command, folder)
        row["result"] = "green" if green else "red"
        sh(["git", "reset", "--quiet", "--hard", commit], folder)
        sh(["git", "clean", "-fdq"], folder)
    print(f"{repo['name']} {row['commit']} {row['result']}", flush=True)
    return row


def read(repo, work, jobs):
    clone = os.path.join(work, repo["name"])
    if not os.path.isdir(clone):
        sh(["git", "clone", "--quiet", repo["url"], clone], work)
    command = repo["command"].format(work=work)
    globs = test_globs(repo["profile"])
    commits = sh(["git", "rev-list", "--first-parent", "-n", str(repo["commits"]), repo["head"]], clone).split()
    folders = []
    for n in range(jobs):
        folder = f"{clone}-job{n}"
        if not os.path.isdir(folder):
            sh(["git", "worktree", "add", "--quiet", "--detach", folder, repo["head"]], clone)
        folders.append(folder)

    def share(n):
        return [one(repo, command, globs, folders[n], commit) for commit in commits[n::jobs]]

    with ThreadPoolExecutor(jobs) as pool:
        done = list(pool.map(share, range(jobs)))
    order = {commit[:12]: n for n, commit in enumerate(commits)}
    rows = sorted((row for part in done for row in part if row), key=lambda row: order[row["commit"]])
    return {"url": repo["url"], "head": repo["head"], "profile": repo["profile"], "command": repo["command"],
            "commits_read": len(commits), "tests_and_other_files": len(rows),
            "red": sum(r["result"] == "red" for r in rows), "green": sum(r["result"] == "green" for r in rows),
            "red_with_own_tests": sum(r["result"] == "red with its own tests" for r in rows),
            "results": [r for r in rows if r["result"] == "green"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("work")
    parser.add_argument("--repo", action="append", help="only this repository; may be given more than once")
    parser.add_argument("--jobs", type=int, default=4, help="checkouts of each repository to run at once")
    args = parser.parse_args()
    work = os.path.abspath(args.work)
    held = {}
    if os.path.exists(RESULTS):
        with open(RESULTS) as f:
            held = json.load(f)
    for repo in REPOS:
        if args.repo and repo["name"] not in args.repo:
            continue
        kept = {r["commit"]: r for r in (held.get(repo["name"]) or {}).get("results", []) if r.get("answer")}
        found = read(repo, work, args.jobs)
        for row in found["results"]:
            row.update({key: kept[row["commit"]][key] for key in ("answer", "why")
                        if row["commit"] in kept and key in kept[row["commit"]]})
        answers = [row["answer"] for row in found["results"] if row.get("answer")]
        found["answers"] = {answer: answers.count(answer) for answer in sorted(set(answers))}
        held[repo["name"]] = found
        with open(RESULTS, "w") as f:
            json.dump(held, f, indent=1)
            f.write("\n")


if __name__ == "__main__":
    main()
