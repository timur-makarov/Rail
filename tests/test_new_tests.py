"""New tests run against the old code: at ship the checks run once more with the change's tests and the base's
version of every other file the change touches, and when every command then passes, the triage question `new-test`
is raised (rail docs triage)."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CHECK_ADD, RailTest, ticket
from test_old_tests import CALC, OLD, config, events
from test_review import clean
from test_triage import said

LOADS = "python3 -c \"import sys; sys.path.insert(0, 'src'); import calc\""  # a Check: line the base passes too
HEAD = "import sys\nsys.path.insert(0, 'src')\nimport calc\n\n"
WEAK = HEAD + "assert calc.add(0, 0) == 0\n"    # true of the base's add, which subtracts
STRONG = HEAD + "assert calc.add(2, 3) == 5\n"  # false of it
ASKS = "- The tests of add are split into a file of their own; what add returns is not part of this ticket."


class NewTests(RailTest):
    def project(self, body="", check=LOADS, name=None, **kw):
        self.log = os.path.join(self.tmp, f"{name or 'verify'}.log")
        p = self.fixture(*([name] if name else []), config=config(self.log, **kw), files={
            "src/calc.py": CALC.format(op="-", negated="-a"), "tests/test_calc.py": OLD})
        p.add(ticket(scope=("src/**", "tests/**", "docs/**"), check=check, body=body))
        p.rail("next")
        return p

    def change(self, p, code=True, **files):
        """The work: add is mended unless `code` is False, and the files are as given."""
        wt = p.worktree("1")
        if code:
            p.write("src/calc.py", CALC.format(op="+", negated="-a"), base=wt)
        for path, text in files.items():
            p.write(path.replace("__", "/") + ".py", text, base=wt)

    def verifies(self):
        with open(self.log) as f:
            return len(f.read().split())

    def test_tests_that_pass_without_the_change_raise_one_question_and_unproven_sends_the_worker_back(self):
        p = self.project()
        self.change(p, tests__test_add=WEAK)
        p.queue_reviews(said("unproven", "The ticket asks for add to add, and test_add.py holds on the old add too."))
        stopped = p.rail("advance", "1", expect=3)
        ran = events(p, "new_tests")
        self.assertEqual(len(ran), 1)
        self.assertEqual((ran[0]["tests"], ran[0]["put_back"], ran[0]["patch_id"]),
                         (["tests/test_add.py"], ["src/calc.py"], events(p, "shipped")[-1]["patch_id"]))
        self.assertEqual([(c["step"], c["result"]) for c in ran[0]["commands"]], [("checks", "green"), ("verify", "green")])
        asked = events(p, "question")
        self.assertEqual([(q["id"], q["type"], q["key"]) for q in asked], [("Q1", "new-test", "tests/test_add.py")])
        self.assertIn("no test of the change fails without the change.", asked[0]["fact"]["said"])
        self.assertEqual(self.verifies(), 2)  # the ship's own run, and the one on the base's code

        # The run saw the tests' diff, the names of the files put back, the commands and the contract; of the rest
        # of the change, nothing.
        (run,) = p.briefs()
        for text in ("# One question about ticket 1 (Q1, new-test)", "+assert calc.add(0, 0) == 0",
                     "## The other files the change touches", "- src/calc.py",
                     f"`git diff {ran[0]['base']} -- PATH`", "## The commands that passed without the change",
                     f"$ {LOADS}", "## The ticket's Why\nadd subtracts instead of adding.",
                     "- `kept`: the contract asks for nothing a test could tell from the base branch:",
                     "- `unproven`: the contract asks for behaviour the base branch does not have, and no test fails"):
            self.assertIn(text, run["brief"])
        self.assertNotIn("return a + b", run["brief"])

        self.assertEqual((stopped["state"], stopped["reason"]["code"], stopped["steps"][-1]["detail"]),
                         ("implementing", "STEP_FAILED", "Q1 new-test: unproven"))
        brief = stopped["action"]["brief"]
        for text in ("no test of the change fails without the change.", "Its answer: `unproven`,",
                     "so that it fails on the base branch's code and passes with yours,"):
            self.assertIn(text, brief)
        # The worktree is the change again, with nothing left behind.
        with open(os.path.join(p.worktree("1"), "src", "calc.py")) as f:
            self.assertIn("return a + b", f.read())
        self.assertEqual(p.git("status", "--porcelain", cwd=p.worktree("1")), "")

        # The worker's test now fails on the old add: the run ends at verify, red, and nothing is asked.
        self.change(p, tests__test_add=STRONG)
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        last = events(p, "new_tests")[-1]
        self.assertEqual([(c["step"], c["result"]) for c in last["commands"]], [("checks", "green"), ("verify", "red")])
        self.assertIn("AssertionError", last["commands"][1]["output"])
        self.assertEqual(len(events(p, "question")), 1)

    def test_kept_with_a_line_of_the_ticket_lets_it_go_on_and_the_reviewer_is_told(self):
        p = self.project(body=f"{ASKS}\n")
        self.change(p, tests__test_add=WEAK)
        p.queue_reviews(said("kept", evidence="No behaviour changes."),  # not in the ticket: the run is repeated
                        said("kept", evidence=ASKS), clean())
        went = p.rail("advance", "1", expect=3)  # 3: the first run failed on the way
        self.assertEqual(went["state"], "merge-ready")
        self.assertEqual([(a["answer"], a["evidence_ok"]) for a in events(p, "answered")], [("kept", False), ("kept", True)])
        section = p.briefs()[-1]["brief"].split("## Changes to what checks this change\n")[1].split("\n## ")[0]
        self.assertIn("- tests/test_add.py: a test file, new in this change", section)
        self.assertIn("- With the change's tests (tests/test_add.py) and the base branch's version of the 1 other"
                      f" file(s) the change touches: `{LOADS}` green,", section)
        self.assertIn(f"- A triage run was asked about that (Q1) and answered `kept`: Read the ticket. It named: {ASKS}",
                      section)
        # What the ship found and asked between its steps and `shipped` hides no step from the merge's Evidence.
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        body = p.git("log", "-1", "--format=%B", "main")
        evidence = body.split("## Evidence\n")[1].split("\n## ")[0]
        for row in ("| verify | ran, pass |", f"| check: {LOADS} | ran, pass |"):
            self.assertIn(row, evidence)

    def test_a_check_line_that_fails_on_the_old_code_ends_the_run_before_verify(self):
        p = self.project(check=CHECK_ADD)
        self.change(p, tests__test_add=WEAK)
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        (ran,) = events(p, "new_tests")
        self.assertEqual([(c["step"], c["result"]) for c in ran["commands"]], [("checks", "red")])
        self.assertEqual((events(p, "question"), self.verifies()), ([], 1))

    def test_a_file_the_change_adds_is_taken_away_for_the_run_and_an_edited_test_of_the_base_counts(self):
        p = self.project()
        self.change(p, code=False, src__twice="def twice(a):\n    return a * 2\n",
                    tests__test_calc=OLD + "sys.path.insert(0, 'src')\nimport twice\nassert twice.twice(2) == 4\n")
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        (ran,) = events(p, "new_tests")
        self.assertEqual((ran["tests"], ran["put_back"]), (["tests/test_calc.py"], ["src/twice.py"]))
        self.assertEqual([(c["step"], c["result"]) for c in ran["commands"]], [("checks", "green"), ("verify", "red")])
        self.assertIn("No module named 'twice'", ran["commands"][1]["output"])
        self.assertTrue(os.path.exists(os.path.join(p.worktree("1"), "src", "twice.py")))
        self.assertEqual(p.git("status", "--porcelain", cwd=p.worktree("1")), "")

    def test_a_change_of_tests_alone_or_of_no_test_runs_nothing_and_an_empty_tests_paths_switches_it_off(self):
        p = self.project(body=f"{ASKS}\n")
        self.change(p, code=False, tests__test_add=WEAK)
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        self.assertEqual((events(p, "new_tests"), events(p, "question"), self.verifies()), ([], [], 1))

        q = self.project(name="code")
        self.change(q)
        q.queue_reviews(clean())
        self.assertEqual(q.rail("advance", "1")["state"], "merge-ready")
        self.assertEqual((events(q, "new_tests"), self.verifies()), ([], 1))

        off = self.project(name="off", paths="[]")
        self.change(off, tests__test_add=WEAK)
        off.queue_reviews(clean())
        self.assertEqual(off.rail("advance", "1")["state"], "merge-ready")
        self.assertEqual((events(off, "new_tests"), events(off, "question"), self.verifies()), ([], [], 1))

    def test_a_clean_rebase_does_not_run_it_again(self):
        p = self.project(body=f"{ASKS}\n")
        self.change(p, tests__test_add=WEAK)
        p.queue_reviews(said("kept", evidence=ASKS), clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        self.assertEqual(self.verifies(), 2)
        p.write("api/handlers.py", "def handle():\n    return 204\n")
        p.git("commit", "--quiet", "-am", "a change on the base that touches nothing of the ticket's")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        self.assertEqual((len(events(p, "new_tests", "main")), len(events(p, "question", "main"))), (1, 1))
        self.assertEqual(self.verifies(), 3)  # the ship after the rebase ran verify once, and not on the old code
