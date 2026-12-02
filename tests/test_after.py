"""`after` orders tickets (rail docs tickets): an entry must name a ticket, and no order may come back round; a ticket
in flight waits when an amend or a diagnosis names one that has not merged, and moves onto the base once it has;
GitHub's issue links come in as github#N; and the contract writer is shown the other open tickets."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CHECK_ADD, CONFIG, RailTest, engine, ticket

CAPPED = CONFIG + "\n[retry]\nbudget = 9\ncap = 2\n"
STATUS = dict(title="Add a status code", scope=("api/**",), check="grep -q 201 api/handlers.py")


def journal(p, nn, branch):
    rows = [json.loads(l) for l in p.git("show", f"{branch}:.rail/journal/{nn}-events.jsonl").splitlines()]
    return rows


def front(p, branch, nn):
    return p.git("show", f"{branch}:.rail/tickets/{nn}.md")


def branch(p, nn):
    """The ticket's branch: its name holds the issue it came from, if any."""
    return p.git("for-each-ref", "--format=%(refname:short)", f"refs/heads/{nn}-*").strip()


def merge_status_code(p, nn="1"):
    """Claim the ticket that adds a status code, do its work, and merge it."""
    p.rail("next", "--ticket", nn)
    p.write("api/handlers.py", "def handle():\n    return 201\n", base=p.worktree(nn))
    p.rail("advance", nn)
    return p.rail("advance", nn)


class Checks(RailTest):
    def test_add_refuses_an_after_that_names_no_ticket_and_files_nothing(self):
        p = self.fixture()
        p.add(ticket())
        failed = p.add(ticket(title="Add more", front=('after = ["7"]',)), expect=3)
        self.assertEqual(failed["reason"]["code"], "TICKET_LINT")
        self.assertIn("after names ticket 7, and there is no ticket 7", failed["action"]["brief"])
        self.assertEqual(p.git("branch", "--list", "2-*"), "")
        bad = p.add(ticket(title="Add more", front=('after = ["ticket one"]',)), expect=3)
        self.assertIn("after names 'ticket one': write a ticket's id", bad["action"]["brief"])
        # A ticket that exists, and an issue, which GitHub vouches for, are taken.
        self.assertEqual(p.add(ticket(title="Add more", front=('after = ["1", "github#40"]',)))["ticket"], "2")

    def test_amend_refuses_an_after_that_comes_back_round_through_other_tickets(self):
        p = self.fixture()
        p.add(ticket())
        p.add(ticket(title="Add more", front=('after = ["1"]',)))
        p.add(ticket(title="Add yet more", front=('after = ["2"]',)))
        changed = os.path.join(self.tmp, "1.md")
        with open(changed, "w") as f:
            f.write(ticket(front=('after = ["3"]',)))
        failed = p.rail("amend", "1", "it needs ticket 3", "--file", changed, expect=3)
        self.assertEqual(failed["reason"]["code"], "TICKET_LINT")
        self.assertIn("after makes a circle that no merge ends: ticket 1 waits for ticket 3, ticket 3 waits for"
                      " ticket 2, ticket 2 waits for ticket 1", failed["action"]["brief"])
        self.assertNotIn("after", front(p, "1-fix-add", "1"))
        # The control: an order that ends is taken.
        with open(changed, "w") as f:
            f.write(ticket(title="Add yet more", front=('after = ["1"]',)))
        self.assertEqual(p.rail("amend", "3", "ticket 1 is enough", "--file", changed)["ticket"], "3")


class InFlight(RailTest):
    def test_an_amend_that_names_an_open_ticket_holds_the_work_until_it_merges_then_moves_it_onto_the_base(self):
        p = self.fixture()
        p.add(ticket(**STATUS))
        p.add(ticket())
        self.assertEqual(p.rail("next", "--ticket", "2")["reason"]["code"], "IMPLEMENT")
        path = os.path.join(p.worktree("2"), ".rail", "tickets", "2.md")
        with open(path) as f:
            text = f.read()
        p.write(".rail/tickets/2.md", text.replace('tier = "AUTO"', 'tier = "AUTO"\nafter = ["1"]'), base=p.worktree("2"))
        held = p.rail("amend", "2", "add uses the status code")
        self.assertEqual((held["state"], held["owner"], held["reason"]["code"]), ("implementing", "none", "WAITING_AFTER"))
        self.assertEqual(held["action"]["brief"], "Ticket 2 waits for ticket 1 to merge.")
        self.assertEqual(p.rail("advance", "2")["reason"]["code"], "WAITING_AFTER")  # nothing ships meanwhile
        self.assertEqual(merge_status_code(p)["state"], "merged")
        moved = p.rail("next", "--ticket", "2")
        self.assertEqual(moved["reason"]["code"], "IMPLEMENT")
        self.assertIn({"step": "rebase", "status": "ran", "result": "pass", "detail": "onto main: ticket 1 merged"},
                      [{k: s.get(k) for k in ("step", "status", "result", "detail")} for s in moved["steps"]])
        with open(os.path.join(p.worktree("2"), "api", "handlers.py")) as f:
            self.assertIn("201", f.read())  # the work goes on on top of what ticket 1 merged
        self.assertEqual(p.git("merge-base", "--is-ancestor", "main", "2-fix-add"), "")


class Diagnosis(RailTest):
    def test_waits_for_holds_the_ticket_until_the_ticket_named_merges_then_starts_the_branch_again(self):
        p = self.fixture(config=CAPPED)
        p.add(ticket())
        p.add(ticket(**STATUS))
        p.rail("next", "--ticket", "1")
        for body in ("return a - b", "return a * b"):
            p.write("src/calc.py", f"def add(a, b):\n    {body}\n", base=p.worktree("1"))
            p.rail("advance", "1", expect=3)
        p.queue_reviews({"answer": "waits-for", "reason": "add needs the status code.", "evidence": "ticket 7"},
                        {"answer": "waits-for", "reason": "add needs the status code.", "evidence": "ticket 2"})
        held = p.rail("next", "--ticket", "1", expect=3)  # a failed step: the first answer was refused
        self.assertEqual([s["detail"] for s in held["steps"] if s["step"] == "triage"],
                         ["invalid output: there is no ticket 7", "Q1 stuck: waits-for"])
        self.assertEqual((held["state"], held["owner"], held["reason"]["code"]), ("implementing", "none", "WAITING_AFTER"))
        self.assertIn('after = ["2"]', front(p, "1-fix-add", "1"))
        amended = [e for e in journal(p, "1", "1-fix-add") if e["event"] == "amended"]
        self.assertEqual((amended[-1]["changed"], amended[-1]["by"]), (["after"], "engine"))
        self.assertEqual(merge_status_code(p, "2")["state"], "merged")
        work = p.rail("next", "--ticket", "1")
        self.assertEqual((work["reason"]["code"], work["action"]["facts"]["branch"]), ("IMPLEMENT", "1-fix-add--2"))
        with open(os.path.join(p.worktree("1"), "api", "handlers.py")) as f:
            self.assertIn("201", f.read())  # started again from a base that holds ticket 2's work
        # A fresh budget and cap: one more failure is a failed step, not the cap.
        p.write("src/calc.py", "def add(a, b):\n    return a * b\n", base=p.worktree("1"))
        self.assertEqual(p.rail("advance", "1", expect=3)["reason"]["code"], "STEP_FAILED")

    def test_waits_for_refuses_an_order_that_comes_back_round(self):
        p = self.fixture(config=CAPPED)
        p.add(ticket())
        p.add(ticket(front=('after = ["1"]',), **STATUS))
        p.rail("next", "--ticket", "1")
        for body in ("return a - b", "return a * b"):
            p.write("src/calc.py", f"def add(a, b):\n    {body}\n", base=p.worktree("1"))
            p.rail("advance", "1", expect=3)
        p.queue_reviews({"answer": "waits-for", "reason": "It needs the status code.", "evidence": "2"},
                        {"answer": "cannot-tell", "reason": "Nothing shows why."})
        dropped = p.rail("next", "--ticket", "1", expect=3)
        self.assertEqual([s["detail"] for s in dropped["steps"] if s["step"] == "triage"][0],
                         "invalid output: after makes a circle that no merge ends: ticket 1 waits for ticket 2, ticket 2"
                         " waits for ticket 1")


class Issues(RailTest):
    def issue(self, github, number, labels=("rail",), blocked_by=(), state="open"):
        github.update(lambda s: s["issues"].append({"number": number, "title": f"Issue {number}", "body": "Add adds.",
                                                    "labels": list(labels), "state": state,
                                                    "blocked_by": list(blocked_by)}))

    def contract(self, a, nn, external, after=()):
        path = os.path.join(self.tmp, f"{nn}.md")
        with open(path, "w") as f:
            f.write(ticket(front=(f'external_id = "{external}"', *([f"after = {json.dumps(list(after))}"] if after else []))))
        return a.rail("amend", nn, "--file", path)

    def calls(self, github, path):
        return [c for c in github.read()["log"] if c["method"] == "GET" and c["path"] == path]

    def test_an_issue_github_links_as_blocked_comes_in_waiting_for_its_blocker_until_that_closes(self):
        a, b, github = self.github_pair()
        self.issue(github, 12, labels=())               # the blocker: open, and no ticket of the rail's
        self.issue(github, 13, blocked_by=[12])
        self.issue(github, 14, blocked_by=[11])         # its blocker is closed: nothing to wait for
        self.issue(github, 11, labels=(), state="closed")
        a.rail("next")
        self.assertIn('after = ["github#12"]', front(a, branch(a, "1"), "1"))
        self.assertNotIn("after", front(a, branch(a, "2"), "2"))
        self.contract(a, "1", "github#13", after=["github#12"])
        waiting = a.rail("next", "--ticket", "1")
        self.assertEqual((waiting["state"], waiting["reason"]["code"]), ("accepted", "WAITING_AFTER"))
        self.assertEqual(waiting["action"]["brief"], "Ticket 1 waits for issue #12 to close or its tickets to merge.")
        github.update(lambda s: next(i for i in s["issues"] if i["number"] == 12).update(state="closed"))
        self.assertEqual(a.rail("next", "--ticket", "1")["reason"]["code"], "IMPLEMENT")
        # One read of the links when the issue came in and one at the claim; none for an issue already taken in.
        self.assertEqual(len(self.calls(github, "issues/13/dependencies/blocked_by")), 2)

    def test_a_link_made_after_intake_is_read_at_the_claim_and_the_ticket_waits(self):
        a, b, github = self.github_pair()
        self.issue(github, 14)
        self.issue(github, 15, labels=())
        a.rail("next")
        self.contract(a, "1", "github#14")
        github.update(lambda s: next(i for i in s["issues"] if i["number"] == 14).update(blocked_by=[15]))
        waiting = a.rail("next", "--ticket", "1")
        self.assertEqual((waiting["state"], waiting["reason"]["code"]), ("accepted", "WAITING_AFTER"))
        self.assertIn('after = ["github#15"]', front(a, branch(a, "1"), "1"))
        amended = [e for e in journal(a, "1", branch(a, "1")) if e["event"] == "amended"]
        self.assertEqual((amended[-1]["changed"], amended[-1]["by"]), (["after"], "engine"))
        self.assertIn("issue #15 blocks issue #14", amended[-1]["reason"])

    def test_an_issue_whose_tickets_merged_ends_the_wait_while_the_issue_stays_open(self):
        a, b, github = self.github_pair()
        a.add(ticket(front=('external_id = "github#20"',), **STATUS))
        a.add(ticket(front=('after = ["github#20"]',)))
        self.assertEqual(a.rail("next", "--ticket", "2")["reason"]["code"], "WAITING_AFTER")
        a.rail("next", "--ticket", "1")
        a.write("api/handlers.py", "def handle():\n    return 201\n", base=a.worktree("1"))
        a.rail("advance", "1")
        github.ci(branch(a, "1"))
        self.assertEqual(a.rail("advance", "1")["state"], "merged")
        self.assertEqual(a.rail("next", "--ticket", "2")["reason"]["code"], "IMPLEMENT")


class Brief(RailTest):
    def test_the_contract_writer_is_shown_the_other_open_tickets(self):
        p = self.fixture()
        p.add(ticket(front=('after = ["github#40"]',), **STATUS))
        request = os.path.join(self.tmp, "request.md")
        with open(request, "w") as f:
            f.write("add should take a status code into account.\n")
        p.rail("intake", "--external-id", "PROJ-7", "--title", "Fix add", "--brief", request)
        task = p.rail("next", "--ticket", "2")
        self.assertEqual(task["reason"]["code"], "TICKET_LINT")
        self.assertEqual(task["action"]["facts"]["open_tickets"],
                         [{"ticket": "1", "title": "Add a status code", "state": "accepted", "scope_paths": ["api/**"],
                           "after": ["github#40"]}])
        self.assertIn("Name in `after` each one whose change this ticket needs merged before its work can start",
                      task["action"]["brief"])
        self.assertIn("- 1 (accepted): Add a status code; paths api/**; after github#40", task["action"]["brief"])

    def test_the_list_is_cut_and_says_how_many_more(self):
        engine()
        from rail import table
        rows = [{"ticket": str(n), "title": f"T{n}", "state": "new", "scope_paths": ["a/**"], "after": []}
                for n in range(1, 4)]
        said = table._open_list({"open_tickets": rows, "open_more": 12})
        self.assertIn("- 3 (new): T3; paths a/**\n- and 12 more: rail status lists them", said)
