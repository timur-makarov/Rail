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


    def test_a_ticket_that_waits_for_a_green_main_is_driven_again_after_the_fix_rail_files(self):
        # Seen in runs: `rail work` answered RED_BASE, nobody asked Rail for the fix ticket, and the part ended there.
        from bench import railarm
        calls, tickets, asked = [], {1}, []
        red = {"state": "implementing", "owner": "none", "reason": {"code": "RED_BASE"}}

        def drive_one(k):
            calls.append(k)
            if k == 1 and not asked:
                return 1, 0, red
            tickets.discard(k)
            return 1, 0, {"state": "merged"}

        def fix_base():  # `rail next` on a red main files the ticket that fixes it
            asked.append("next")
            tickets.add(2)
        driven, _, person, last = railarm.drive_all(drive_one, 1, lambda: set(tickets), fix_base=fix_base)
        self.assertEqual((driven, calls, asked, person, last["state"]), ([1, 2], [1, 2, 1], ["next"], 0, "merged"))
        # Once in a part: a main that is red again after the fix ends it.
        calls.clear(), asked.clear()
        _, _, _, last = railarm.drive_all(lambda k: (calls.append(k), (1, 0, red))[1], 1, lambda: {1},
                                          fix_base=lambda: asked.append("next"))
        self.assertEqual((calls, asked, last), ([1, 1], ["next"], red))


class StandIns(unittest.TestCase):
    """The acts of a person the driver does itself."""

    def drive(self, answers):
        from bench import railarm
        calls, left = [], list(answers)

        def rail(*args):
            calls.append(args[0])
            return left.pop(0) if args[0] == "advance" else {}
        rounds, person, last = railarm.drive(rail, "1")
        return calls, person, last

    def test_a_review_with_no_verdict_is_continued_once(self):
        stuck = {"state": "reviewing", "owner": "person", "reason": {"code": "STUCK_REVIEW"}}
        calls, person, last = self.drive([stuck, {"state": "merged"}])
        self.assertEqual((calls, person, last["state"]), (["work", "advance", "accept", "advance"], 1, "merged"))
        calls, person, last = self.drive([stuck, stuck])
        self.assertEqual((calls, person, last), (["work", "advance", "accept", "advance"], 1, stuck))

    def test_a_ticket_that_waits_for_a_green_main_is_not_worked_again_and_again(self):
        red = {"state": "implementing", "owner": "none", "reason": {"code": "RED_BASE"}}
        self.assertEqual(self.drive([red])[0], ["work", "advance"])


class Owed(unittest.TestCase):
    def test_the_next_ticket_asks_for_the_parts_whose_tickets_did_not_merge(self):
        import tempfile
        import types

        from bench import railarm
        from bench.common import write_json
        with tempfile.TemporaryDirectory() as tmp:
            chain = types.SimpleNamespace(part_path=lambda n, suffix="": os.path.join(tmp, f"part-{n}{suffix}.json"))
            for n, merged in ((1, True), (2, False), (3, True), (4, False), (5, False)):
                write_json(chain.part_path(n, ".agent"), {"merged": merged})
            # Part 3 merged and carried part 2, so part 4 owes nothing; part 6 owes the two before it.
            self.assertEqual([railarm.owed(chain, n) for n in (1, 2, 3, 4, 5, 6)], [[], [], [2], [], [4], [4, 5]])
        problem = types.SimpleNamespace(entry="calc")
        plain = railarm.ticket_text(problem, 3)
        self.assertNotIn("did not merge", plain)
        self.assertIn("behaves as `specs/checkpoint_3.md` specifies, and as the earlier parts specify where this part"
                      " does not change them. The tests under `tests/` cover the behaviour this part specifies.", plain)
        late = railarm.ticket_text(problem, 3, [2])
        self.assertIn("The ticket for `specs/checkpoint_2.md` did not merge, so `calc.py` does not do what it says yet:"
                      " this ticket builds that too.", late)
        self.assertIn("behaves as `specs/checkpoint_3.md` specifies, as `specs/checkpoint_2.md` specifies, and as the"
                      " earlier parts specify where these do not change them.", late)
        self.assertIn("as `specs/checkpoint_4.md`, `specs/checkpoint_5.md` specify,",
                      railarm.ticket_text(problem, 6, [4, 5]))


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

    def test_the_part_after_one_given_up_asks_for_both(self):
        # Part 1 is given up as above; part 2's ticket then asks for part 1's specification too, and merges.
        plan = self.plan(p1={"copy": "/mnt/plan/s1"},
                         p2={"copy": "/mnt/plan/s2", "write": {"tests/test_calc.py": TESTS.format(mul=MUL)}})
        self.bench("run", "--problems", "calc", "--arms", "fake-rail", "--fake-plan", plan, timeout=1800)
        first, second = self.part(1, arm="fake-rail"), self.part(2, arm="fake-rail")
        self.assertEqual((first["agent"]["merged"], first["agent"]["owed"]), (False, []))
        self.assertEqual((second["agent"]["merged"], second["agent"]["owed"]), (True, [1]))
        with open(os.path.join(self.chain_dir("fake-rail"), "logs", "part-2", "ticket.md")) as f:
            self.assertIn("The ticket for `specs/checkpoint_1.md` did not merge", f.read())
