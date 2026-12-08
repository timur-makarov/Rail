"""After the ASSUMED rows are verified and nothing is built yet, `rail advance` answers the build brief: no ship runs,
so no step fails and the model ladder stays where it is."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG, FAKE_WORKER, RailTest, ticket

WORK = CONFIG + f'\n[worker]\ncommand = "python3 {FAKE_WORKER}"\nmend_rounds = 0\n'
ROW = "\n## Assumptions\n- ASSUMED: nobody calls add with strings.\n"


def events(fx, name=None):
    found = [json.loads(line) for line in fx.git("show", "1-fix-add:.rail/journal/1-events.jsonl").splitlines()]
    return [e for e in found if e["event"] == name] if name else found


def verified(fx):
    with open(os.path.join(fx.worktree("1"), ".rail", "tickets", "1.md")) as f:
        return f.read().replace("ASSUMED: nobody", "VERIFIED: nobody; grep found no such call")


class VerifiedRows(RailTest):
    def test_after_a_worker_verified_the_rows_advance_answers_the_build_brief(self):
        p = self.fixture(config=WORK)
        p.add(ticket(body=ROW))
        told = p.rail("next")
        self.assertEqual(told["reason"]["code"], "VERIFY_ASSUMPTIONS")
        p.queue_work({"write": {".rail/tickets/1.md": verified(p)}})
        self.assertEqual(p.rail("work", "1")["action"]["command"], "rail advance 1")
        build = p.rail("advance", "1")
        self.assertEqual((build["reason"]["code"], build["state"], build["action"]["kind"]),
                         ("IMPLEMENT", "implementing", "agent_task"), build)
        self.assertEqual(build["action"]["brief"], p.rail("next")["action"]["brief"])
        self.assertEqual((build["action"]["model"], build["action"]["effort"]),
                         (told["action"]["model"], told["action"]["effort"]))  # the first rung still
        self.assertEqual([(s["step"], s["detail"]) for s in build["steps"]],
                         [("assumptions", "1 verified; nothing is built yet, so no ship ran")])
        self.assertEqual(events(p, "step"), [])  # no ship ran, so nothing failed and nothing was counted
        self.assertEqual([e["rows"] for e in events(p, "verified")], [1])
        self.assertEqual(p.git("status", "--porcelain", cwd=p.worktree("1")), "")  # the rows are committed
        # The build brief's own run builds the change, and the ship that follows is the ticket's first.
        p.queue_work({"write": {"src/calc.py": "def add(a, b):\n    return a + b\n"}})
        p.rail("work", "1")
        self.assertNotEqual(p.rail("advance", "1")["state"], "implementing")
        self.assertEqual({e["ship"] for e in events(p, "step") if e.get("ship")}, {"1"})

    def test_a_second_advance_with_nothing_built_ships_and_counts(self):
        # The build brief was given: a run that builds nothing after it is an attempt, as on any ticket.
        p = self.fixture()
        p.add(ticket(body=ROW))
        p.rail("next")
        p.write(".rail/tickets/1.md", verified(p), base=p.worktree("1"))
        self.assertEqual(p.rail("advance", "1")["reason"]["code"], "IMPLEMENT")
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(failed["reason"]["code"], "STEP_FAILED")
        self.assertEqual([e["step"] for e in events(p, "step") if e["result"] == "fail"], ["checks"])
        self.assertEqual(len(events(p, "verified")), 1)

    def test_rows_a_save_committed_before_advance_count_as_verified_too(self):
        p = self.fixture()
        p.add(ticket(body=ROW))
        p.rail("next")
        p.write(".rail/tickets/1.md", verified(p), base=p.worktree("1"))
        p.rail("save", cwd=p.worktree("1"))
        self.assertEqual(p.git("status", "--porcelain", cwd=p.worktree("1")), "")
        self.assertEqual(p.rail("advance", "1")["reason"]["code"], "IMPLEMENT")
        self.assertEqual(events(p, "step"), [])

    def test_a_ticket_whose_rows_were_never_open_ships_as_before(self):
        p = self.fixture()
        p.add(ticket(body=ROW.replace("ASSUMED:", "VERIFIED:")))
        self.assertEqual(p.rail("next")["reason"]["code"], "IMPLEMENT")
        self.assertEqual(p.rail("advance", "1", expect=3)["reason"]["code"], "STEP_FAILED")
        self.assertEqual(events(p, "verified"), [])

    def test_rows_verified_with_the_change_built_ship_at_once(self):
        p = self.fixture()
        p.add(ticket(body=ROW))
        p.rail("next")
        p.write(".rail/tickets/1.md", verified(p), base=p.worktree("1"))
        p.fix_calc("1")
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        self.assertEqual(events(p, "verified"), [])


if __name__ == "__main__":
    import unittest
    unittest.main()
