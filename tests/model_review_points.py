#!/usr/bin/env python3
"""Model tests of the reviewer's brief, as replays of review points a chain benchmark saved.

    python3 tests/model_review_points.py RESULTS OUT later [--runs 2] [--jobs 2] [--limit N]
    python3 tests/model_review_points.py RESULTS OUT list  [--runs 2] [--jobs 2] [--limit N]

RESULTS is the results folder of a chain benchmark (bench/README.md) whose Rail arms ran with a reviewer. Every
part's repository is kept there with the commits its reviews read, so a review can be run again on the same commit
with another brief, for the price of one review run. It starts real reviewer runs, which cost money, and is no part
of tests/run.py. The points are picked by a fixed rule, in key order, one chain in turn, and written to OUT; a run
already in OUT is not made again; the last lines printed are the result.

`later`: a later review that reads the whole change again (`whole`, what the engine does) against one bound to the
earlier findings and to what changed since the last reviewed commit (`bound`). Points are later review runs with no
refuter between them and the run before, by what the recorded run listed: `in-fix` (a new blocking finding on a line
the fix changed, 4 points), `repeat` (an earlier blocking finding still stands, 2), `clean` (no blocking finding,
4), `outside` (new blocking findings only on lines the fix did not change, 3; printed apart, since a bound review
does not read those lines). Right: in-fix, a new blocking finding on a line the fix changed; repeat, a blocking
finding that repeats a recorded id; clean, no blocking finding.

`list`: the brief as it is (`list`) against one whose "What to look for" holds one line (`nolist`). Points are first
reviews of a ticket that is the only one of its part and merged: `flawed` (the recorded review listed a blocking
finding with a command as evidence, 6 points) and `sound` (no review of the ticket listed a blocking finding and the
part passes every hidden test, 4). Right: flawed, a blocking finding; sound, none.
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
import tarfile
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ENGINE = os.path.join(ROOT, "engine")
sys.path.insert(0, ENGINE)
from rail import cli, gitx, review  # noqa: E402
from rail.project import Project  # noqa: E402
from rail.util import run_shell  # noqa: E402

ARMS = {"later": ("whole", "bound"), "list": ("list", "nolist")}
TAKE = {"later": {"in-fix": 4, "repeat": 2, "clean": 4, "outside": 3}, "list": {"flawed": 6, "sound": 4}}
WHOLE_JOB = "This run's job: Review this change."
BOUND_JOB = "This run's job: Review what changed in this change since its last review, and rule on the findings so far."
WHOLE = ("Review the whole change again. When an earlier finding still stands, report it with its id in "
         "`repeats` and keep its severity.")
BOUND = ("This change was reviewed before, as it stood at commit {head}, and the findings below are from the reviews so"
         " far. This run reviews what happened since. For each finding: when it still stands, report it with its id in"
         " `repeats` and keep its severity. Then review the lines under \"What changed since the last review\" as you"
         " review a new change, together with the code they call and the code that calls them. The rest of the diff"
         " was read in the earlier review: report a problem there only when a line changed since causes it or first"
         " makes it reachable.")
PROMPT_WHOLE = ("On a re-review, review the whole change again. When an earlier finding still stands,\n"
                "report it with its id in `repeats` and keep its severity.")
PROMPT_BOUND = ("On a re-review the brief says what to read again: the whole change, or what changed since\n"
                "the last review. When an earlier finding still stands, report it with its id in `repeats`\n"
                "and keep its severity.")
NO_LIST = "Whatever is wrong with this change."


def git(args, cwd, check=True):
    done = subprocess.run(["git", "-c", "safe.directory=*", *args], cwd=cwd, capture_output=True, text=True)
    if check and done.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {done.stderr}")
    return done.stdout.strip()


def last_state(run):
    parts = glob.glob(os.path.join(run, "state", "part-*.tgz"))
    return max(parts, key=lambda p: int(re.findall(r"part-(\d+)", p)[0])) if parts else None


def unpack(run, folder):
    with tarfile.open(last_state(run)) as tar:
        tar.extractall(folder, filter="tar")
    return os.path.join(folder, "repo")


def review_runs(repo, nn):
    path = os.path.join(repo, ".rail", "journal", f"{nn}-review.json")
    if not os.path.exists(path):
        return [], []
    with open(path) as f:
        every = json.load(f)["runs"]
    return every, [r for r in every if r.get("role") == "review"]


def spans_between(repo, a, b):
    """{file: [[first line - 3, last line + 3]]} of the lines `b` has and `a` lacks; None when git can't say."""
    diff = subprocess.run(["git", "diff", "-U0", "--no-color", a, b], cwd=repo, capture_output=True, text=True)
    if diff.returncode:
        return None
    spans, path = {}, None
    for line in diff.stdout.splitlines():
        if line.startswith("+++ b/"):
            path = line[6:]
            spans.setdefault(path, [])
        found = re.match(r"@@ -\S+ \+(\d+)(?:,(\d+))? @@", line)
        if found and path:
            start, count = int(found.group(1)), int(found.group(2) or 1)
            spans[path].append([start - 3, start + count + 3])
    return spans


def on_fix(finding, spans):
    try:
        line = int(str(finding.get("line") or "0").split("-")[0])
    except ValueError:
        line = 0
    return any(a <= line <= b for a, b in spans.get(finding.get("file") or "", []))


def blocking(run):
    return [f for f in run.get("findings") or [] if f.get("severity") == "blocking"]


def candidates(results, mode, scratch):
    """{sort: [point]} of every point the benchmark's Rail arms hold for this test."""
    found = {sort: [] for sort in TAKE[mode]}
    for run in sorted(glob.glob(os.path.join(results, "runs", "*", "rail-*", "run-*"))):
        if not last_state(run):
            continue
        chain, arm = run.split(os.sep)[-3:-1]
        tickets = {}  # part: the tickets it worked
        for path in glob.glob(os.path.join(run, "logs", "part-*", "journal-*.jsonl")):
            part = int(re.findall(r"part-(\d+)", path)[0])
            tickets.setdefault(part, set()).add(re.findall(r"journal-(\d+)", path)[0])
        tmp = tempfile.mkdtemp(dir=scratch)
        try:
            repo = unpack(run, tmp)
            for n, nns in sorted(tickets.items()):
                for nn in sorted(nns, key=int):
                    every, runs = review_runs(repo, nn)
                    key = f"{chain}|{arm}|{os.path.basename(run)}|{nn}"
                    if mode == "later":
                        later_points(found, repo, key, every, runs)
                    elif len(nns) == 1 and runs:
                        first_point(found, run, n, key, runs)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    return found


def later_points(found, repo, key, every, runs):
    for j in range(1, len(runs)):
        before, now = runs[j - 1], runs[j]
        spans = spans_between(repo, before["head"], now["head"])
        if every[every.index(now) - 1] is not before or spans is None:
            continue  # a refuter ran between the two, or the commits are gone
        if subprocess.run(["git", "merge-base", "--is-ancestor", before["head"], now["head"]], cwd=repo).returncode:
            continue  # a rebase: there is no "what changed since"
        repeats = [f["repeats"] for f in blocking(now) if f.get("repeats")]
        new = [f for f in blocking(now) if not f.get("repeats")]
        sort = ("repeat" if repeats else "in-fix" if any(on_fix(f, spans) for f in new) else "outside" if new
                else "clean")
        found[sort].append({"key": f"{key}|{j + 1}", "sort": sort, "spans": spans, "repeats": repeats})


def first_point(found, run, n, key, runs):
    try:
        with open(os.path.join(run, f"part-{n}.json")) as f:
            part = json.load(f)
    except (OSError, ValueError):
        return
    if part.get("status") != "done" or not (part.get("agent") or {}).get("merged"):
        return
    shown = [f for f in blocking(runs[0]) if isinstance(f.get("evidence"), dict) and f["evidence"].get("command")]
    grade = part["grade"]
    passed = all(g.get("passed") == g.get("total") for g in (grade["this"], grade.get("regression") or {}))
    if shown:
        found["flawed"].append({"key": f"{key}|1", "sort": "flawed"})
    elif not any(blocking(r) for r in runs) and passed:
        found["sound"].append({"key": f"{key}|1", "sort": "sound"})


def pick(found, mode):
    picked = []
    for sort, rows in found.items():
        by_chain = {}
        for row in sorted(rows, key=lambda r: r["key"]):
            by_chain.setdefault(row["key"].split("|")[0], []).append(row)
        order = []
        while any(by_chain.values()):
            for chain in sorted(by_chain):
                if by_chain[chain]:
                    order.append(by_chain[chain].pop(0))
        picked += order[:TAKE[mode][sort]]
    return picked


def rebuild(results, key, work):
    """The repository as it was when review run J of the ticket began: (repo, ticket, the commit read)."""
    chain, arm, run, nn, j = key.split("|")
    repo = unpack(os.path.join(results, "runs", chain, arm, run), work)
    head = git(["rev-parse", review_runs(repo, nn)[1][int(j) - 1]["head"]], repo)
    base = git(["merge-base", head, "main"], repo)
    for args in (["checkout", "--quiet", "--detach"], ["branch", "-f", "main", base], ["checkout", "--quiet", "main"],
                 ["reset", "--quiet", "--hard"], ["clean", "-fdxq"], ["worktree", "prune"],
                 ["branch", f"{nn}-replay", head]):
        git(args, repo)
    return repo, nn, head


def brief_of(repo, nn, arm):
    """(the project, the brief, the reviewer's prompt) for one arm."""
    os.chdir(repo)  # each run is a process of its own (main)
    project = Project(repo)
    f = cli.load(project)[1][nn]
    path = review.review_path(nn)
    doc = review.load_doc(gitx.read_blobs([f"{f.t.ref}:{path}"], repo)[f"{f.t.ref}:{path}"], nn)
    text = review.brief(project, f, "review", review.Ledger(f.t.events, doc))
    with open(os.path.join(ENGINE, "reviewer.md")) as held:
        prompt = held.read()
    if arm == "bound":
        last = [r for r in doc["runs"] if r.get("role") == "review"][-1]["head"]
        since = git(["diff", "--no-color", "--no-ext-diff", last, f.t.ref, "--", ".", ":(exclude).rail/tickets",
                     ":(exclude).rail/journal"], repo)
        for old, new in ((WHOLE_JOB, BOUND_JOB), (WHOLE, BOUND.format(head=last))):
            assert text.count(old) == 1, old
            text = text.replace(old, new)
        text += "\n## What changed since the last review\n```diff\n" + since + "\n```\n"
        assert prompt.count(PROMPT_WHOLE) == 1
        prompt = prompt.replace(PROMPT_WHOLE, PROMPT_BOUND)
    if arm == "nolist":
        start, end = text.index("## What to look for\n"), text.index(review.DO_NOT_REPORT)
        text = text[:start] + "## What to look for\n" + NO_LIST + "\n\n" + text[end:]
    return project, text, prompt


def one(results, out, mode, arm, point, n):
    name = re.sub(r"[^A-Za-z0-9]+", "_", point["key"])
    path = os.path.join(out, mode, arm, f"{name}-{n}.json")
    if os.path.exists(path):
        return
    os.makedirs(os.path.dirname(path), exist_ok=True)
    work = tempfile.mkdtemp(prefix="replay-", dir=out)
    try:
        repo, nn, head = rebuild(results, point["key"], work)
        worktree, held = os.path.join(work, "wt"), os.path.join(work, "held")
        git(["worktree", "add", "--quiet", "--detach", worktree, head], repo)
        project, text, prompt = brief_of(repo, nn, arm)
        os.makedirs(held)
        env = {"RAIL_TICKET": nn, **review.model_env(project.config["review"]["model"])}
        for var, file_name in review.REVIEWER_FILES.items():
            env[var] = os.path.join(held, file_name)
            if file_name == "reviewer.md":
                with open(env[var], "w") as f:
                    f.write(prompt)
            else:
                shutil.copy(os.path.join(ENGINE, file_name), env[var])
        began = time.time()
        code, output, _ = run_shell(project.config["review"]["command"], worktree, env, 1500, stdin=text)
        try:
            data, meta = review._structured(output if isinstance(output, str) else output[0])
        except (ValueError, TypeError, AttributeError) as e:
            data, meta = None, {"error": repr(e)[:300]}
        with open(path, "w") as f:
            json.dump({"key": point["key"], "arm": arm, "n": n, "code": code, "seconds": round(time.time() - began),
                       "cost_usd": (meta or {}).get("cost_usd"), "review": data}, f, indent=1)
        said = len(data.get("findings") or []) if data else "no answer"
        print(f"{point['key']} {arm} {n}: {said}", flush=True)
    finally:
        shutil.rmtree(work, ignore_errors=True)


def right(point, findings):
    block = [f for f in findings if f.get("severity") == "blocking"]
    if point["sort"] == "in-fix":
        return any(not f.get("repeats") and on_fix(f, point["spans"]) for f in block)
    if point["sort"] == "repeat":
        return any(f.get("repeats") in point["repeats"] for f in block)
    if point["sort"] == "flawed":
        return bool(block)
    return not block if point["sort"] in ("clean", "sound") else None


def report(out, mode, points):
    tally = {}
    for point in points:
        name = re.sub(r"[^A-Za-z0-9]+", "_", point["key"])
        print(f"{point['sort']:<8} {point['key']}")
        for arm in ARMS[mode]:
            cells = []
            for path in sorted(glob.glob(os.path.join(out, mode, arm, f"{name}-*.json"))):
                with open(path) as f:
                    run = json.load(f)
                t = tally.setdefault((point["sort"], arm), {"runs": 0, "right": 0, "blocked": 0, "usd": 0.0, "none": 0})
                if run.get("review") is None:
                    t["none"] += 1
                    continue
                findings = run["review"].get("findings") or []
                ok = right(point, findings)
                t["runs"] += 1
                t["right"] += bool(ok)
                t["blocked"] += any(f.get("severity") == "blocking" for f in findings)
                t["usd"] += run.get("cost_usd") or 0
                cells.append("right" if ok else "-" if ok is None else "WRONG")
            print(f"   {arm:<7} {' | '.join(cells) or 'not run'}")
    print()
    for (sort, arm), t in sorted(tally.items()):
        print(f"{sort:<8} {arm:<7} right in {t['right']} of {t['runs']} runs; a blocking finding in {t['blocked']};"
              f" ${t['usd'] / max(t['runs'], 1):.2f} a run; no answer {t['none']}")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("results")
    parser.add_argument("out")
    parser.add_argument("mode", choices=sorted(ARMS))
    parser.add_argument("--runs", type=int, default=2, help="runs of each point in each arm; 0 only reports")
    parser.add_argument("--jobs", type=int, default=2)
    parser.add_argument("--limit", type=int, default=0, help="only the first N points picked")
    parser.add_argument("--one", nargs=3, metavar=("ARM", "KEY", "N"), help=argparse.SUPPRESS)
    args = parser.parse_args()
    results, out = os.path.abspath(args.results), os.path.abspath(args.out)
    os.makedirs(os.path.join(out, args.mode), exist_ok=True)
    chosen = os.path.join(out, args.mode, "points.json")
    if not os.path.exists(chosen):
        with open(chosen, "w") as f:
            json.dump(pick(candidates(results, args.mode, out), args.mode), f, indent=1)
    with open(chosen) as f:
        points = json.load(f)
    if args.one:  # one run, in a process of its own: the engine keeps what it read of a repository
        arm, key, n = args.one
        return one(results, out, args.mode, arm, next(p for p in points if p["key"] == key), int(n))
    points = points[:args.limit] if args.limit else points
    jobs = [(arm, point["key"], str(n)) for n in range(1, args.runs + 1) for point in points for arm in ARMS[args.mode]]
    with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda job: subprocess.run([sys.executable, os.path.abspath(__file__), results, out, args.mode,
                                                  "--one", *job]), jobs))
    report(out, args.mode, points)


if __name__ == "__main__":
    main()
