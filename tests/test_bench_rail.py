"""The Rail arm with the fake agent as worker and reviewer: Rail installed from a commit, each part a ticket driven
until merged, graded like a plain part, its seats' dollars read from the journal; and a ticket Rail drops, whose
seats are still counted from the journal the driver kept."""

import os
import unittest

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


class Order(unittest.TestCase):
    """The order a part's tickets are driven in, with stand-ins for Rail."""

    def drive_all(self, outcomes, opened):
        from bench import railarm
        calls, tickets = [], {1}

        def drive_one(k):
            calls.append(k)
            answer = outcomes(k, tickets)
            tickets.update(opened.get((k, calls.count(k)), ()))
            if answer.get("state") in ("merged", "dropped"):
                tickets.discard(k)
            return 1, 0, answer
        driven, _, _, last = railarm.drive_all(drive_one, 1, lambda: set(tickets))
        return driven, calls, last

    def test_a_ticket_that_waits_for_one_filed_later_is_driven_again_after_it(self):
        # Seen in a run: ticket 1 was split into 2, 3 and 4, the work on 2 filed ticket 5, and 4 waited for 5. The
        # driver went by id, stopped at 4, and the part was graded with ticket 5 never worked.
        def outcomes(k, tickets):
            if k == 4 and 5 in tickets:
                return {"state": "implementing", "reason": {"code": "WAITING_AFTER"}}
            return {"state": "dropped" if k == 1 else "merged"}
        driven, calls, last = self.drive_all(outcomes, {(1, 1): (2, 3, 4), (2, 1): (5,)})
        self.assertEqual((driven, calls, last["state"]), ([1, 2, 3, 4, 5], [1, 2, 3, 4, 5, 4], "merged"))

    def test_a_ticket_that_stops_for_any_other_reason_ends_the_part(self):
        waits = {"state": "reviewing", "owner": "person", "reason": {"code": "ANSWER_FINDINGS"}}
        driven, calls, last = self.drive_all(lambda k, tickets: {"state": "merged"} if k == 1 else waits, {(1, 1): (2, 3)})
        self.assertEqual((driven, calls, last), ([1, 2], [1, 2], waits))
        # A ticket that waits and has nothing to wait for among the part's tickets ends it too.
        stuck = {"state": "implementing", "reason": {"code": "WAITING_AFTER"}}
        self.assertEqual(self.drive_all(lambda k, tickets: stuck, {})[1], [1])


class Seats(unittest.TestCase):
    def test_a_consult_run_is_a_seat_of_its_own(self):
        from unittest import mock

        from bench import railarm
        journal = [{"event": "worked", "code": "IMPLEMENT", "cost_usd": 1.0}, {"event": "step", "step": "verify"},
                   {"event": "step", "step": "review", "cost_usd": 0.5},
                   # Its `step` is the step it was asked about: it was counted for no seat.
                   {"event": "consulted", "step": "verify", "trigger": "retry_cap", "cost_usd": 0.25}]
        with mock.patch.object(railarm, "events", lambda repo, nn, kept=None: journal):
            found = railarm.costs("/nowhere", [1], "/nowhere", 0)
        self.assertEqual(({k: (v["runs"], v["usd"]) for k, v in found["seats"].items()}, found["usd"]),
                         ({"worker": (1, 1.0), "review": (1, 0.5), "consult": (1, 0.25)}, 1.75))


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
        self.assertIn('"event":"guided"', journal)  # and the guide pages

    def test_an_arm_runs_rail_without_its_reviewer_its_sensors_and_its_guides(self):
        plan = self.plan(p1={"copy": "/mnt/plan/s1", "write": {"tests/test_calc.py": TESTS.format(mul="")}})
        self.bench("run", "--problems", "calc", "--arms", "fake-rail:no-review+sensors+guides", "--fake-plan", plan,
                   "--limit", "1", timeout=1800)
        arm = "fake-rail-no-review-no-sensors-no-guides"
        p = self.part(1, arm=arm)
        self.assertEqual((p["status"], p["agent"]["merged"]), ("done", True))
        self.assertEqual(list(p["agent"]["seats"]), ["worker"])  # no reviewer ran
        with open(os.path.join(self.chain_dir(arm), "logs", "part-1", "journal-1.jsonl")) as f:
            journal = f.read()
        self.assertNotIn('"step":"sensors"', journal)
        self.assertNotIn('"step":"review"', journal)
        self.assertNotIn('"event":"guided"', journal)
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
