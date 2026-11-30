#!/usr/bin/env python3
"""Run Rail's own sensors over the past commits of a repository, each as if it were a ticket's change.

    python3 tests/past_commits.py CLONE [--commits 200] [--out report.json] [--only ID,ID] [--setup COMMAND]

The question a sensor has to answer before it is on by default: how often would it have failed a change a person
wrote and a project merged? For each of the newest commits on the first-parent line of CLONE's HEAD, the commit is
checked out in a scratch worktree, the projects of its tree are derived as the engine derives them, and each sensor
due runs through the engine's own step, with the commit's first parent as the base. Only violations on lines the
commit adds count, as at a ship. Nothing is written into CLONE but a worktree, which is removed at the end.

The report holds, per commit, each sensor's result with the violations kept; the summary on stdout gives, per
sensor and per rule, the share of commits it fails, and each sensor's median and longest run. CLONE needs the
history of the commits asked for (a shallow clone a little deeper than --commits will do).

A sensor that reads types needs the project's dependencies: --setup names a command that installs them, run once
in the worktree at the newest commit. What it leaves (.venv, node_modules, target) stays for the older commits,
so a commit that needed other versions is checked against the newest ones. A sensor that compares with the base
runs its command on each commit's parent too, in a scratch checkout where nothing is installed. With --out the
report is written every ten commits, and a run that finds one goes on after the commits it holds.
"""

import argparse
import copy
import json
import os
import re
import statistics
import subprocess
import sys
import tempfile

ENGINE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine")
sys.path.insert(0, ENGINE)
from rail import config as configmod, gitx, layout, sensors  # noqa: E402

# The rule of a violation, from the words the tool ends or starts its message with.
RULES = [("python-lint", re.compile(r"^([A-Z]+\d+) ")), ("python-types", re.compile(r"\(([\w-]+)\)$")),
         ("typescript-lint", re.compile(r"\(([\w/-]+)\)\]$")), ("typescript-types", re.compile(r"\((TS\d+)\)")),
         ("typescript-deps", re.compile(r"\(fallow ([\w-]+)\)$")), ("go-lint", re.compile(r"\((\w+)\)$")),
         ("rust-lint", re.compile(r"\(([\w:]+)\)$")), ("semgrep", re.compile(r"^([\w.-]+): "))]
KEPT = ("target", "node_modules", ".venv")   # what a setup leaves, kept from one commit to the next


def cut(output, each=1500):
    """The start and the end of a run's output: the cause is said first, and the engine's own closing words last."""
    return output if len(output) <= 2 * each else f"{output[:each]}\n[...]\n{output[-each:]}"


def git(args, cwd):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, errors="replace")


def rule_of(sensor, message):
    for name, pattern in RULES:
        if (sensor == name or sensor.endswith("-" + name)) and (m := pattern.search(message)):
            return m.group(1)
    return sensor


class Past:
    """What the engine's sensors step needs of a project: the config with the tree's profiles added, the base, and
    a cache, which a sensor that compares keeps its base run in."""

    remote = None

    def __init__(self, config, base_ref, root, notes, tree):
        self.config, self.base_ref, self.root, self.notes = config, base_ref, root, notes
        self.layouts_in_force, self.projects_in_force = [tree], tree.projects  # whose file a changed file is (sensors.due)

    def cache_read(self, kind, key):
        return self.notes.get((kind, key))

    def cache_write(self, kind, key, value):
        self.notes[(kind, key)] = value


def project_at(wt, parent, notes):
    config = copy.deepcopy(configmod.DEFAULTS)
    tree = layout.Layout(layout.checkout(wt), config)
    found = layout.extras([tree])
    config["tests"]["paths"] = found["tests"]
    config["size"]["exclude"] = found["generated"]
    config["sensors"] = sensors.merged([], found["sensors"], [])
    return Past(config, parent, wt, notes, tree)


def one(wt, sha, only, notes):
    parent = git(["rev-parse", "--verify", "--quiet", f"{sha}^1"], wt).stdout.strip()
    if not parent:
        return None
    git(["checkout", "--quiet", "--detach", "--force", sha], wt)
    git(["clean", "-fdq", *(x for name in KEPT for x in ("-e", name))], wt)
    changed = [p for p in git(["diff", "--name-only", parent, sha], wt).stdout.splitlines() if p]
    project = project_at(wt, parent, notes)
    every = project.config["sensors"]
    results = {}
    for sensor in sensors.due(project, changed):
        if only and sensor["id"] not in only:
            continue
        project.config["sensors"] = [sensor]
        found = sensors.check(project, "0", "HEAD", wt, changed)
        if found is None:
            continue
        key = sensor["id"] + (f"@{sensor['folder']}" if sensor.get("folder") else "")
        lines = [] if found["passed"] else [line for line in (found.get("output") or "").splitlines()
                                            if f". Sensor {sensor['id']}" in line]
        results[key] = {"id": sensor["id"], "ms": found["ms"],
                        "status": "pass" if found["passed"] else found.get("status") or
                        ("timeout" if "timeout" in (found.get("detail") or "") else "fail"),
                        "violations": lines,
                        **({"output": cut(found["output"])} if found.get("status") else {})}
    project.config["sensors"] = every
    return {"sha": sha[:12], "subject": git(["log", "-1", "--format=%s", sha], wt).stdout.strip()[:100],
            "files": len(changed), "sensors": results}


def summary(commits):
    by_sensor, by_rule, times, broken = {}, {}, {}, {}
    for c in commits:
        rules_hit = set()
        for r in c["sensors"].values():
            times.setdefault(r["id"], []).append(r["ms"])
            if r["status"] == "fail":
                by_sensor.setdefault(r["id"], set()).add(c["sha"])
                for line in r["violations"]:
                    message = line.split(": ", 1)[1].rsplit(". Sensor ", 1)[0]
                    rules_hit.add((r["id"], rule_of(r["id"], message)))
            elif r["status"] != "pass":
                broken.setdefault(r["id"], []).append(c["sha"])
        for key in rules_hit:
            by_rule[key] = by_rule.get(key, 0) + 1
    n = len(commits)
    failing = {sha for shas in by_sensor.values() for sha in shas}
    print(f"{n} commits; {len(failing)} ({len(failing) / n:.1%}) fail at least one sensor")
    for name in sorted(times):
        ran = times[name]
        print(f"  {name}: ran on {len(ran)}, fails {len(by_sensor.get(name, ()))} ({len(by_sensor.get(name, ())) / n:.1%} of"
              f" all commits); median {statistics.median(ran) / 1000:.1f}s, longest {max(ran) / 1000:.1f}s"
              + (f"; could not run on {len(broken[name])}" if name in broken else ""))
        for (sensor, rule), count in sorted(by_rule.items(), key=lambda kv: -kv[1]):
            if sensor == name and rule != name:
                print(f"      {rule}: {count} ({count / n:.1%})")


def report(path, clone, commits):
    with open(path + ".part", "w") as f:
        json.dump({"clone": os.path.basename(clone), "commits": commits}, f, indent=1)
    os.replace(path + ".part", path)


def main():
    parser = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    parser.add_argument("clone")
    parser.add_argument("--commits", type=int, default=200)
    parser.add_argument("--out")
    parser.add_argument("--only", help="sensor ids, comma-separated")
    parser.add_argument("--setup", help="a command that installs the dependencies, run once at the newest commit")
    args = parser.parse_args()
    clone = os.path.abspath(args.clone)
    shas = git(["rev-list", "--first-parent", "-n", str(args.commits), "HEAD"], clone).stdout.split()
    only = set(args.only.split(",")) if args.only else None
    commits = []
    if args.out and os.path.exists(args.out):  # a run that was stopped goes on where its report ends
        with open(args.out) as f:
            commits = json.load(f)["commits"]
    seen = {c["sha"] for c in commits}
    with tempfile.TemporaryDirectory(prefix="rail-past-") as tmp:
        wt = os.path.join(tmp, "wt")
        made = git(["worktree", "add", "--quiet", "--detach", wt, shas[0]], clone)
        if made.returncode:
            sys.exit(made.stderr)
        try:
            if args.setup:
                done = subprocess.run(["bash", "-c", args.setup], cwd=wt, capture_output=True, text=True, errors="replace")
                print(f"setup: exit {done.returncode}" + (f"\n{(done.stdout + done.stderr)[-1500:]}" if done.returncode
                                                          else ""), file=sys.stderr, flush=True)
            notes = {}
            for n, sha in enumerate(shas, 1):
                if sha[:12] in seen:
                    continue
                found = one(wt, sha, only, notes)
                if found:
                    commits.append(found)
                if args.out and n % 10 == 0:
                    report(args.out, clone, commits)  # a long run that is stopped keeps what it has
                failed = [k for k, r in (found or {"sensors": {}})["sensors"].items() if r["status"] != "pass"]
                print(f"[{n}/{len(shas)}] {sha[:12]} {'FAIL ' + ','.join(failed) if failed else 'ok'}", file=sys.stderr,
                      flush=True)
        finally:
            git(["worktree", "remove", "--force", wt], clone)
    if args.out:
        report(args.out, clone, commits)
    summary(commits)


if __name__ == "__main__":
    main()
