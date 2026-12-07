"""Test harness for the chain benchmark: a throwaway results folder, the fixture problem set (tests/bench_fixture: one
two-part problem, `calc`), and plans for the fake agent (bench/fake_agent.py), which copies the reference solutions in
place of a model."""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from bench import isolation  # noqa: E402

BENCH_CLI = os.path.join(ROOT, "bench", "bench")
FIXTURE = os.path.join(ROOT, "tests", "bench_fixture")


@unittest.skipUnless(isolation.available(), "the sandbox needs Linux as root with unshare, setpriv and mount")
class BenchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = os.path.realpath(tempfile.mkdtemp(prefix="bench-test-"))
        self.results = os.path.join(self.tmp, "results")
        self.problems = os.path.join(self.results, "problems")
        os.makedirs(self.results)
        shutil.copytree(FIXTURE, self.problems)
        self.plan_dir = os.path.join(self.tmp, "plan")
        for n in (1, 2):
            shutil.copytree(os.path.join(FIXTURE, "calc", "solutions", f"checkpoint_{n}"),
                            os.path.join(self.plan_dir, f"s{n}"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def plan(self, **parts):
        """A plan file: parts={"1": ACTION, ...}; parts left out copy their reference solution."""
        full = {str(n): {"copy": f"/mnt/plan/s{n}"} for n in (1, 2)}
        full.update({k.lstrip("p"): v for k, v in parts.items()})
        path = os.path.join(self.plan_dir, "plan.json")
        with open(path, "w") as f:
            json.dump({"parts": full}, f)
        return path

    def bench(self, *args, expect=0, timeout=1200):
        done = subprocess.run([BENCH_CLI, "--results", self.results, *args], capture_output=True, text=True,
                              timeout=timeout)
        if expect is not None and done.returncode != expect:
            raise AssertionError(f"bench {' '.join(args)} exited {done.returncode}\n{done.stdout}\n{done.stderr}")
        return done.stdout + done.stderr

    def chain_dir(self, arm="fake-plain", run=1):
        return os.path.join(self.results, "runs", "calc", arm, f"run-{run}")

    def part(self, n, arm="fake-plain", run=1, suffix=""):
        path = os.path.join(self.chain_dir(arm, run), f"part-{n}{suffix}.json")
        if not os.path.exists(path):
            return None
        with open(path) as f:
            return json.load(f)

    def stream(self, n, arm="fake-plain", run=1):
        with open(os.path.join(self.chain_dir(arm, run), "logs", f"part-{n}", "stream.jsonl")) as f:
            return f.read()
