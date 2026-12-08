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
