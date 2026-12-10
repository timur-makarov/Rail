"""The Rail arm with the fake agent as worker and reviewer: Rail installed from a commit, each part a ticket driven
until merged, graded like a plain part, its seats' dollars read from the journal; and a ticket Rail drops, whose
seats are still counted from the journal the driver kept."""

import os

from benchtest import BenchTest

TESTS = '''from calc import main


def test_add() -> None:
    assert main(["add", "2", "3"]) == 0
{mul}

def test_other() -> None:
    assert main(["div", "2", "3"]) == 2
'''
MUL = '''

def test_mul() -> None:
    assert main(["mul", "2", "3"]) == 0
'''


class Rail(BenchTest):
    def test_each_part_is_a_ticket_merged_by_rail_and_graded(self):
        plan = self.plan(p1={"copy": "/mnt/plan/s1", "write": {"tests/test_calc.py": TESTS.format(mul="")}},
                         p2={"copy": "/mnt/plan/s2", "write": {"tests/test_calc.py": TESTS.format(mul=MUL)}})
        self.bench("run", "--problems", "calc", "--arms", "fake-rail", "--fake-plan", plan, timeout=1800)
        for n in (1, 2):
            p = self.part(n, arm="fake-rail")
            self.assertEqual((p["status"], p["agent"]["merged"], p["grade"]["this"]["passed"]), ("done", True, (3, 2)[n - 1]))
            self.assertEqual(p["agent"]["tickets"], [n])
            self.assertEqual({k: v["usd"] for k, v in p["agent"]["seats"].items()}, {"worker": 0.5, "review": 0.02})
            self.assertEqual(p["agent"]["usd"], 0.52)
            # the journal records the worker's tokens; the fake reviewer reports none, so the part's total is read
            # from the session files (the fake agent writes none)
            self.assertEqual(p["agent"]["tokens_from"], "session files")
            self.assertEqual(p["agent"]["seats"]["review"]["runs_without_tokens"], 1)
            self.assertEqual(p["agent"]["seats"]["worker"]["tokens"],
                             {"input": 100, "output": 20, "cache_read": 1000, "cache_write": 50})
        self.assertEqual(self.part(2, arm="fake-rail")["grade"]["regression"]["passed"], 2)
        with open(os.path.join(self.chain_dir("fake-rail"), "logs", "part-1", "ticket.md")) as f:
            self.assertIn("- Check: `uv run pytest -q`", f.read())
        with open(os.path.join(self.chain_dir("fake-rail"), "logs", "part-1", "journal-1.jsonl")) as f:
            journal = f.read()
        for step in ("sensors", "review"):  # the steps an arm can run without
            self.assertIn(f'"step":"{step}"', journal)

    def test_an_arm_runs_rail_without_its_reviewer_and_without_its_sensors(self):
        plan = self.plan(p1={"copy": "/mnt/plan/s1", "write": {"tests/test_calc.py": TESTS.format(mul="")}})
        self.bench("run", "--problems", "calc", "--arms", "fake-rail:no-review+sensors", "--fake-plan", plan,
                   "--limit", "1", timeout=1800)
        arm = "fake-rail-no-review-no-sensors"
        p = self.part(1, arm=arm)
        self.assertEqual((p["status"], p["agent"]["merged"]), ("done", True))
        self.assertEqual(list(p["agent"]["seats"]), ["worker"])  # no reviewer ran
        with open(os.path.join(self.chain_dir(arm), "logs", "part-1", "journal-1.jsonl")) as f:
            journal = f.read()
        self.assertNotIn('"step":"sensors"', journal)
        self.assertNotIn('"step":"review"', journal)
        from bench.common import BenchError
        from bench.arms import Arm
        for bad in ("plain:m:low:no-review", "rail:m:low:no-triage", "rail:m:low:review"):
            self.assertRaises(BenchError, Arm, bad)

    def test_a_dropped_ticket_leaves_main_as_it_was_and_its_seats_still_count(self):
        # no test runs the code, so a sensor fails every ship until the ticket is stuck and dropped
        plan = self.plan(p1={"copy": "/mnt/plan/s1"})
        self.bench("run", "--problems", "calc:1", "--arms", "fake-rail", "--fake-plan", plan, timeout=1800)
        p = self.part(1, arm="fake-rail")
        self.assertEqual((p["agent"]["merged"], p["agent"]["state"]), (False, "dropped"))
        self.assertIsNone(p["agent"]["not_run"])
        self.assertEqual(p["grade"]["this"]["passed"], 0)
        self.assertGreaterEqual(p["agent"]["seats"]["worker"]["runs"], 3)
        self.assertGreaterEqual(p["agent"]["usd"], 1.5)
