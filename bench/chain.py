"""The chain driver: one problem, one arm, one run number, its checkpoints in order on one repository.

RESULTS/runs/PROBLEM/ARM/run-K/
  part-N.json         the part's result, written when the part ends: status done, not_run or error, the agent's cost,
                      the grade, the taint search
  part-N.agent.json   the agent's side of a part that ended, written before its grade: a driver stopped while grading
                      grades it again and does not run the agent again
  state/part-N.tgz    the repository after part N (part-0: before the first part), so a stopped chain goes on
  logs/part-N/        the prompt or ticket, every stream, the egress log
  repo/  home/        the working repository and the agents' home, while the chain runs

Rerunning the same command skips every part that is done. A part that did not run (a rate or usage limit, an
overload, a failed sign-in) is written as not_run, never as the arm's failure; the driver then starts no new part
anywhere and says so, and the next run of the command runs that part again from the state before it."""

import fcntl
import os
import tarfile
import threading
import time

from . import arms as armsmod
from . import grade as grademod
from . import isolation, project, railarm, taint, usage
from .common import BENCH, BenchError, now_iso, read_json, rmtree, say, write, write_json

# Grades at once: some hidden tests time a process, and a machine busy with many grades makes them fail by chance.
GRADING = threading.Semaphore(2)
BUILD = {".venv", "__pycache__", ".pytest_cache", ".ruff_cache", "node_modules", ".mypy_cache"}


class Stop(Exception):
    """A part did not run because of a limit of the machine: no new part starts."""


class Layout:
    """Where the bench keeps everything: the results folder (never visible to an agent)."""

    def __init__(self, results, problems_dir=None):
        self.results = os.path.realpath(results)
        self.problems = os.path.realpath(problems_dir or os.path.join(self.results, "problems"))
        self.runs = os.path.join(self.results, "runs")
        self.starts = os.path.join(self.results, "start")
        self.scratch = os.path.join(self.results, "scratch")
        self.prove = os.path.join(self.results, "prove")
        self.grader = os.path.join(self.results, "grader")
        for d in (self.results, self.runs, self.scratch):
            os.makedirs(d, exist_ok=True)
        os.chmod(self.results, 0o700)

    def chain_dir(self, problem, arm, run):
        return os.path.join(self.runs, problem, arm.label, f"run-{run}")


class Chain:
    def __init__(self, layout, problem, arm, run, grader, stop, limit=0, fake_plan=None):
        self.layout, self.problem, self.arm, self.run = layout, problem, arm, run
        self.grader, self.stop = grader, stop
        self.dir = layout.chain_dir(problem.name, arm, run)
        self.repo = os.path.join(self.dir, "repo")
        self.home = os.path.join(self.dir, "home")
        self.limit = min(limit or len(problem), len(problem))
        self.fake_plan = fake_plan
        self.name = f"{problem.name} {arm.label} run-{run}"

    # --- files ---

    def part_path(self, n, suffix=""):
        return os.path.join(self.dir, f"part-{n}{suffix}.json")

    def state_path(self, n):
        return os.path.join(self.dir, "state", f"part-{n}.tgz")

    def logs(self, n):
        path = os.path.join(self.dir, "logs", f"part-{n}")
        os.makedirs(path, exist_ok=True)
        return path

    def save_state(self, n):
        path = self.state_path(n)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path + ".packing"
        with tarfile.open(tmp, "w:gz") as tar:
            tar.add(self.repo, arcname="repo", filter=lambda i: None if os.path.basename(i.name) in BUILD else i)
        os.replace(tmp, path)
        write(os.path.join(self.dir, "repo.at"), str(n))

    def restore(self, n):
        """The repository as part n left it: kept when it is already there, else unpacked from its state."""
        if os.path.isdir(self.repo) and (open(os.path.join(self.dir, "repo.at")).read().strip()
                                         if os.path.exists(os.path.join(self.dir, "repo.at")) else "") == str(n):
            return
        rmtree(self.repo)
        with tarfile.open(self.state_path(n)) as tar:
            tar.extractall(self.dir, filter="tar")
        write(os.path.join(self.dir, "repo.at"), str(n))

    # --- the chain ---

    def go(self):
        os.makedirs(self.dir, exist_ok=True)
        with open(os.path.join(self.dir, "lock"), "w") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                say(self.name, "another driver holds this chain: skipped")
                return None
            return self._go()

    def _go(self):
        if not os.path.exists(self.state_path(0)):
            rmtree(self.repo)
            project.create(self.repo, self.layout.starts, self.problem)
            if self.arm.rail:
                railarm.install(self)
            self.save_state(0)
        sandbox = None
        try:
            for n in range(1, self.limit + 1):
                done = read_json(self.part_path(n))
                if done and done.get("status") == "done":
                    continue
                if done and done.get("status") == "error":
                    say(self.name, f"cp{n} ended in an error before; delete {self.part_path(n)} to run it again")
                    return None
                if self.stop.is_set():
                    return None
                if sandbox is None:
                    sandbox = isolation.Sandbox(os.path.join(self.dir, "sandbox"), self.home,
                                                os.path.join(self.layout.results, "agent-cache"),
                                                os.path.join(self.dir, "egress.jsonl"))
                if not self.part(n, sandbox):
                    return None
        finally:
            if sandbox:
                sandbox.close()
        summary = {"problem": self.problem.name, **self.arm.describe(), "run": self.run, "at": now_iso(),
                   "parts": [read_json(self.part_path(n)) for n in range(1, self.limit + 1)]}
        write_json(os.path.join(self.dir, "chain.json"), summary)
        rmtree(self.repo)
        return summary

    def part(self, n, sandbox):
        """Run and grade part n. Returns whether the chain goes on."""
        agent = read_json(self.part_path(n, ".agent"))
        if not (agent and os.path.exists(self.state_path(n))):
            self.restore(n - 1)
            write(os.path.join(self.dir, "repo.at"), f"working on {n}")  # from here on the copy is not part n-1's
            began = time.time()
            try:
                agent = self.work(n, sandbox)
            except BenchError as e:
                self.fail(n, f"{e}")
                return False
            agent.update(began=began, wall_s=round(time.time() - began, 1))
            if agent.get("not_run"):
                write_json(self.part_path(n), {"status": "not_run", "checkpoint": n, "why": agent["not_run"],
                                               "at": now_iso(), "agent": agent})
                say(self.name, f"cp{n} NOT RUN: {agent['not_run']}")
                self.stop.set()
                raise Stop(agent["not_run"])
            agent["commit"] = grademod.commit_of(self.repo, "main")
            self.save_state(n)
            write_json(self.part_path(n, ".agent"), agent)
        try:
            with GRADING:
                g = grademod.grade(self.grader, self.problem, self.repo if os.path.isdir(self.repo) else
                                   self.unpacked(n), agent["commit"], n, self.layout.scratch)
        except BenchError as e:
            self.fail(n, f"grade: {e}")
            return False
        hits = taint.search([self.logs(n), os.path.join(self.home, ".claude", "projects")], self.problem,
                            [self.layout.results])
        hits = [h for h in hits if not h["file"].startswith(self.home) or os.path.getmtime(h["file"]) >= agent["began"]]
        result = {"status": "done", "problem": self.problem.name, **self.arm.describe(), "run": self.run,
                  "checkpoint": n, "at": now_iso(), "agent": agent, "grade": g, "tainted": bool(hits),
                  "taint": hits[:20]}
        write_json(self.part_path(n), result)
        say(self.name, f"cp{n}", f"this {g['this']['passed']}/{g['this']['total']}",
            f"regression {g['regression']['passed']}/{g['regression']['total']}",
            f"${agent.get('usd', 0):.2f}", f"{agent.get('wall_s', 0) / 60:.1f}min", "TAINTED" if hits else "")
        return True

    def unpacked(self, n):
        self.restore(n)
        return self.repo

    def fail(self, n, why):
        write_json(self.part_path(n), {"status": "error", "checkpoint": n, "why": why[-3000:], "at": now_iso()})
        say(self.name, f"cp{n} ERROR: {why[-400:]}")

    def work(self, n, sandbox):
        """The agent's side of part n: the specification committed, the arm run, its work committed on main."""
        project.add_spec(self.repo, self.problem, n)
        if self.arm.rail:
            return railarm.part(self, n, sandbox)
        return self.plain(n, sandbox)

    def binds(self):
        out = [(self.repo, "repo")]
        if self.arm.fake:
            out.append((BENCH, "/mnt/bench", "ro"))
            if self.fake_plan:
                out.append((os.path.dirname(self.fake_plan), "/mnt/plan", "ro"))
        return out

    def env(self):
        if self.arm.fake and self.fake_plan:
            return {"BENCH_FAKE_PLAN": f"/mnt/plan/{os.path.basename(self.fake_plan)}"}
        return {}

    def plain(self, n, sandbox):
        logs = self.logs(n)
        text = armsmod.prompt(self.problem.spec(n))
        write(os.path.join(logs, "prompt.txt"), text)
        stream = os.path.join(logs, "stream.jsonl")
        with open(stream, "w") as out:
            code, _ = sandbox.run(["bash", "-o", "pipefail", "-c", self.arm.command()], self.binds(),
                                  "/mnt/work/repo", env=dict(self.env(), BENCH_PART=str(n)), stdin=text, stdout=out,
                                  timeout=armsmod.PART_MINUTES * 60)
        cost = usage.plain_usage(stream)
        why = usage.not_run(stream, code)
        project.commit_agent_work(self.repo, f"Part {n}, by the agent")
        return {"exit": code, "timed_out": code is None, "not_run": why, **cost,
                "seats": {"agent": cost}}


def grader_sandbox(layout):
    """The grader's sandbox: its own home and cache, the tests run as an ordinary user."""
    return isolation.Sandbox(os.path.join(layout.grader, "sandbox"), os.path.join(layout.grader, "home"),
                             os.path.join(layout.grader, "cache"), os.path.join(layout.grader, "egress.jsonl"),
                             uid=grademod.GRADER_UID)


def run_all(layout, problems, arm_specs, runs, jobs, limit=0, limits=None, fake_plan=None):
    """Every (problem, arm, run) chain, `jobs` at a time. Returns the reason the driver stopped early, or None."""
    import concurrent.futures

    stop = threading.Event()
    grader = grader_sandbox(layout)
    todo = [(p, armsmod.Arm(a), r) for r in range(1, runs + 1) for p in problems for a in arm_specs]
    for p in {t[0].name: t[0] for t in todo}.values():
        project.start(layout.starts, p)
    stopped = []

    def one(item):
        p, arm, r = item
        try:
            return Chain(layout, p, arm, r, grader, stop, (limits or {}).get(p.name) or limit, fake_plan).go()
        except Stop as e:
            stopped.append(str(e))
        except Exception as e:  # noqa: BLE001 - one chain's failure is recorded, the others go on
            say(f"{p.name} {arm.label} run-{r}: FAILED {e!r}"[:1500])
        return None

    try:
        with concurrent.futures.ThreadPoolExecutor(jobs) as pool:
            list(pool.map(one, todo))
    finally:
        grader.close()
    return stopped[0] if stopped else ("stopped" if stop.is_set() else None)


def regrade(layout, problem, arm_label, run, n, grader):
    """Grade part n of a finished run again from its saved state, with no agent: the grader's own noise. Returns
    (the first grade, the new one)."""
    import tempfile
    folder = os.path.join(layout.runs, problem.name, arm_label, f"run-{run}")
    first = read_json(os.path.join(folder, f"part-{n}.json"))
    if not first or first.get("status") != "done":
        return None
    tmp = tempfile.mkdtemp(prefix="regrade-", dir=layout.scratch)
    try:
        with tarfile.open(os.path.join(folder, "state", f"part-{n}.tgz")) as tar:
            tar.extractall(tmp, filter="tar")
        with GRADING:
            again = grademod.grade(grader, problem, os.path.join(tmp, "repo"), first["agent"]["commit"], n,
                                   layout.scratch)
    finally:
        rmtree(tmp)
    return first["grade"], again

