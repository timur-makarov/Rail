#!/usr/bin/env python3
"""The hand-sorted history as an answer key: real triage runs answer `old-test` on each red result (rail docs triage).

Each red result in old-test.json goes through a real engine. The parent's tree is the base of a new repository with
no history, so the run cannot read the commit it is asked about. The commit's message, with the messages of the
commits a merge brought, is the ticket's `## Request`, and the commit's diff is the ticket's change. The lint,
sensors, rules and reviewer are off: `verify` is the repository's test command, the engine runs it with the base's
tests and raises the question itself, and the triage command of Rail's own config answers it. Where the engine then
raises `new-test` too, that answer is kept beside the first, with the hand sort of new-test.json.

    python3 tests/history/old_test_answers.py WORK_FOLDER [--runs N] [--jobs N] [--repo NAME]

WORK_FOLDER is the one old_tests.py uses, and is made when missing. The run needs what old_tests.py needs and the
`claude` command line signed in; a run costs about 8 cents. A run that is already in WORK_FOLDER/answers is not
made again, and `--runs 0` only gathers. The results are in old-test-answers.json beside this file. No part of the
test suite runs this.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
import tomllib
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "bench"))
import tomlw  # noqa: E402
from old_tests import REPOS, sh, test_globs  # noqa: E402

RESULTS = os.path.join(HERE, "old-test-answers.json")
GIT = ["git", "-c", "user.name=Rail test", "-c", "user.email=rail-test@example.invalid"]
# The brief goes to the run and the run's output to a file beside the result, for the cost.
LOGGED = '{ tee "$RAIL_ANSWERS.brief"; } | '


def request_of(clone, parent, commit):
    """The commit's message, and under it the message of each commit a merge brought: what the hand sort read."""
    own = sh(["git", "log", "-1", "--format=%B", commit], clone).strip()
    brought = sh(["git", "log", "--no-merges", "--reverse", "--format=%x1e%B", f"{parent}..{commit}"], clone)
    rest = [m.strip() for m in brought.split("\x1e") if m.strip() and m.strip() != own]
    if not rest:
        return own
    listed = "\n\n".join("- " + m.replace("\n", "\n  ") for m in rest)
    return f"{own}\n\nThe commits it brings, oldest first:\n\n{listed}"


def project(root, repo, work, env):
    """rail init in `root`, with everything off but verify, the run with the base's tests and the triage step."""
    sh([*GIT, "init", "--quiet", "-b", "main"], root)
    sh(["git", "config", "user.name", "Rail test"], root)
    sh(["git", "config", "user.email", "rail-test@example.invalid"], root)
    sh(["git", "add", "-A", "-f"], root)
    sh(["git", "commit", "--quiet", "-m", "start"], root)
    done = subprocess.run([sys.executable, os.path.join(ROOT, "bin", "rail"), "init"], cwd=root, env=env,
                          capture_output=True, text=True)
    if done.returncode != 0:
        raise RuntimeError(f"rail init failed: {done.stdout[-1500:]}{done.stderr[-1500:]}")
    path = os.path.join(root, ".rail", "config.toml")
    with open(path, "rb") as f:
        config = tomllib.load(f)
    command = repo["command"].format(work=work)
    config["init"]["other_manifests"] = ["**"]  # no project of a language: its lint and setup are not the question
    config["projects"] = [{"name": "all", "paths": ["**"], "verify": command}]
    config["commands"]["base_checks"] = False
    config["tests"]["paths"] = test_globs(repo["profile"])
    config["review"]["skip_paths"] = ["**"]
    config.update(sensors_off=["*"], rules=[])
    config["size"]["cap"] = 1000000
    config["sweep"].update(after=0, every=0)
    config["triage"]["command"] = f'{LOGGED}{config["review"]["command"]} | tee -a "$RAIL_ANSWERS.out"'
    with open(path, "w") as f:
        f.write(tomlw.dumps(config))
    sh(["git", "add", "-A"], root)
    sh(["git", "commit", "--quiet", "-m", "set up Rail"], root)
    return command


def spent(path):
    """Dollars the triage runs reported: each printed one JSON object."""
    if not os.path.exists(path):
        return 0.0
    with open(path) as f:
        text = f.read()
    total, decoder, at = 0.0, json.JSONDecoder(), 0
    while (at := text.find("{", at)) >= 0:
        try:
            found, at = decoder.raw_decode(text, at)
            total += (found.get("total_cost_usd") or 0) if isinstance(found, dict) else 0
        except ValueError:
            at += 1
    return round(total, 4)


def one(repo, row, n, work):
    """One run of one commit: its result, also written to WORK/answers. None when it is there already."""
    name = f"{repo['name']}-{row['commit']}-{n}"
    out = os.path.join(work, "answers", name)
    if os.path.exists(out + ".json"):
        return None
    clone, root = os.path.join(work, repo["name"]), os.path.join(work, "answers", name)
    for path in (out + ".brief", out + ".out"):
        if os.path.exists(path):
            os.remove(path)
    shutil.rmtree(root, ignore_errors=True)
    os.makedirs(root)
    env = dict(os.environ, CLAUDE_CODE_REMOTE="true", RAIL_ANSWERS=out, PYTHONDONTWRITEBYTECODE="1")
    for key in ("RAIL_TICKET", "RAIL_WORKER", "GITHUB_ACTIONS", "CLAUDE_CODE_REMOTE_SESSION_ID"):
        env.pop(key, None)
    began = time.time()
    commit = sh(["git", "rev-parse", row["commit"]], clone).strip()
    parent = sh(["git", "rev-parse", f"{commit}^1"], clone).strip()
    tree = subprocess.run(["git", "archive", parent], cwd=clone, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", root], input=tree, check=True)
    command = project(root, repo, work, env)

    def rail(*args):
        done = subprocess.run([os.path.join(root, ".rail", "bin", "rail"), *args, "--json"], cwd=root, env=env,
                              capture_output=True, text=True)
        try:
            return json.loads(done.stdout)
        except ValueError:
            return {"reason": {"code": "NO_JSON"}, "error": (done.stdout + done.stderr)[-2000:]}

    title = row["subject"].replace("\\", "\\\\").replace('"', '\\"')
    with open(out + ".ticket.md", "w") as f:
        f.write(f'+++\ntitle = "{title}"\ntier = "AUTO"\nscope_paths = ["**"]\n+++\n\n'
                f"## Request\n{request_of(clone, parent, commit)}\n\n"
                "## Why\nThe project's maintainers asked for it in these words.\n\n"
                f"## Done Contract\n- What the request describes is done.\n- Check: `{command}`\n")
    rail("add", out + ".ticket.md")
    claimed = rail("next", "--ticket", "1")
    worktree = os.path.join(root, ".claude", "worktrees", "1")
    if claimed.get("reason", {}).get("code") != "IMPLEMENT" or not os.path.isdir(worktree):
        raise RuntimeError(f"{name}: the ticket was not claimed: {json.dumps(claimed)[:1500]}")
    diff = subprocess.run(["git", "diff", "--binary", "-M", parent, commit], cwd=clone, capture_output=True, check=True)
    subprocess.run(["git", "apply", "--index", "--binary", "-"], cwd=worktree, input=diff.stdout, check=True)
    sh(["git", "commit", "--quiet", "-m", row["subject"]], worktree)
    last = rail("advance", "1")
    refs = sh(["git", "for-each-ref", "--format=%(refname:short)", "refs/heads/1-*"], root).split()
    events = [json.loads(line) for line in
              sh(["git", "show", f"{refs[0]}:.rail/journal/1-events.jsonl"], root).splitlines() if line.strip()]
    said = {e["type"]: {k: e.get(k) for k in ("answer", "reason", "evidence") if e.get(k)}
            for e in events if e.get("event") == "answered"}
    failed = [s["step"] for s in last.get("steps", []) if s.get("result") == "fail"]
    result = {"repo": repo["name"], "commit": row["commit"], "n": n, "asked": [e["type"] for e in events
                                                                             if e.get("event") == "question"],
              "old-test": said.get("old-test"), "new-test": said.get("new-test"), "failed": failed,
              "cost_usd": spent(out + ".out"), "minutes": round((time.time() - began) / 60, 1)}
    print(f"{name}: sorted {row['answer']}, answered {(said.get('old-test') or {}).get('answer')}", flush=True)
    if "old-test" not in said:
        # A run that never reached the question (a test that failed with the commit's own tests, a model that was
        # refused) says nothing: it is not kept, and the next call makes it again.
        print(f"{name}: no answer, not kept: {failed} {json.dumps(last)[:600]}", flush=True)
        return None
    with open(out + ".json", "w") as f:
        json.dump(result, f, indent=1)
    shutil.rmtree(root, ignore_errors=True)
    return result


def gather(work, held):
    """old-test-answers.json: for each sorted commit, the hand sort and what each run answered."""
    with open(os.path.join(HERE, "new-test.json")) as f:
        new_key = {(name, r["commit"]): r["answer"] for name, found in json.load(f).items() for r in found["results"]}
    folder, results = os.path.join(work, "answers"), {}
    for name, found in held.items():
        rows = []
        for row in found["results"]:
            runs, n = [], 1
            while os.path.exists(path := os.path.join(folder, f"{name}-{row['commit']}-{n}.json")):
                with open(path) as f:
                    runs.append(json.load(f))
                n += 1
            if runs:
                new = [r["new-test"] for r in runs if r.get("new-test")]
                rows.append({"commit": row["commit"], "subject": row["subject"], "sorted": row["answer"],
                             "answers": [r["old-test"] for r in runs],
                             **({"new_test_sorted": new_key.get((name, row["commit"])), "new_test_answers": new}
                                if new else {})})
        if rows:
            results[name] = rows
    with open(RESULTS, "w") as f:
        json.dump(results, f, indent=1)
        f.write("\n")
    return results


GO = ("contract", "moved")


def report(results):
    runs = [(row["sorted"], a["answer"]) for rows in results.values() for row in rows for a in row["answers"]]
    print(f"\n{len(runs)} runs of {sum(len(rows) for rows in results.values())} commits")
    for sort in ("contract", "moved", "lost"):
        print(f"sorted {sort}: " + ", ".join(f"{answer} {runs.count((sort, answer))}" for answer in (*GO, "lost")))
    stop = [answer for sort, answer in runs if sort == "lost"]
    go = [answer for sort, answer in runs if sort in GO]
    print(f"the same answer: {sum(sort == answer for sort, answer in runs)} of {len(runs)}; stopped where sorted"
          f" lost: {stop.count('lost')} of {len(stop)}; let through where sorted contract or moved:"
          f" {sum(answer in GO for answer in go)} of {len(go)}")
    new = [(row["new_test_sorted"], a["answer"]) for rows in results.values() for row in rows
           for a in row.get("new_test_answers", [])]
    print(f"new-test, where it was raised too: the same answer in {sum(sort == answer for sort, answer in new)} of"
          f" {len(new)} runs")


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("work")
    parser.add_argument("--runs", type=int, default=2, help="runs of each commit; 0 only gathers what was run")
    parser.add_argument("--jobs", type=int, default=3)
    parser.add_argument("--repo", action="append", help="only this repository; may be given more than once")
    args = parser.parse_args()
    work = os.path.abspath(args.work)
    os.makedirs(os.path.join(work, "answers"), exist_ok=True)
    with open(os.path.join(HERE, "old-test.json")) as f:
        held = json.load(f)
    jobs = []
    for repo in REPOS:
        if args.runs and (not args.repo or repo["name"] in args.repo):
            if not os.path.isdir(os.path.join(work, repo["name"])):
                sh(["git", "clone", "--quiet", repo["url"], os.path.join(work, repo["name"])], work)
            jobs += [(repo, row, n) for n in range(1, args.runs + 1) for row in held[repo["name"]]["results"]
                     if row.get("answer")]
    runner = os.path.join(work, "node_modules", "vitest")
    if any(repo["name"] == "ufo" for repo, _, _ in jobs) and not os.path.isdir(runner):
        with open(os.path.join(work, "package.json"), "w") as f:
            f.write('{"name": "history-tools", "private": true}\n')
        sh(["npm", "install", "--no-audit", "--no-fund", "vitest@3", "typescript"], work)
    with ThreadPoolExecutor(args.jobs) as pool:
        list(pool.map(lambda job: one(*job, work), jobs))
    report(gather(work, held))


if __name__ == "__main__":
    main()
