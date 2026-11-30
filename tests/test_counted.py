"""The tests that ran are counted: the engine reads the test runner's summary out of verify's output. No test at all
fails the step, and fewer tests than the base branch's last count raise the triage question `fewer-tests` (rail docs
triage)."""

import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
from rail import counted
from railtest import FAKE, RailTest, ticket
from test_review import clean
from test_triage import said

# Each runner's summary as it printed it on this machine (pytest 8, Python's unittest, node 22, cargo, vitest 3,
# jest 30, mocha 11, bun 1.4), and the line Rail's own Go runner ends with.
PRINTED = {
    "3 passed, 2 skipped in 0.02s": (3, 2),
    "========================= 3 passed, 2 skipped in 0.03s =========================": (3, 2),
    "1 failed, 191 passed, 1 skipped in 0.19s": (192, 1),
    "5 deselected in 0.01s": (0, 0),
    "Ran 2 tests in 0.007s\n\nOK (skipped=1)": (1, 1),
    "Ran 12 tests in 0.1s\n\nOK": (12, 0),
    "1..3\n# tests 3\n# suites 0\n# pass 2\n# fail 0\n# cancelled 0\n# skipped 1\n# todo 0\n# duration_ms 61.0": (2, 1),
    "ℹ tests 3\nℹ suites 0\nℹ pass 3\nℹ fail 0\nℹ cancelled 0\nℹ skipped 0\nℹ todo 0": (3, 0),
    "test result: ok. 1 passed; 0 failed; 1 ignored; 0 measured; 0 filtered out; finished in 0.00s\n\n   Doc-tests c\n\n"
    "test result: ok. 0 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s": (1, 1),
    " Test Files  1 passed (1)\n      Tests  2 passed | 1 skipped (3)\n   Start at  15:46:36": (2, 1),
    "\x1b[2m      Tests \x1b[22m \x1b[1m\x1b[32m2 passed\x1b[39m\x1b[22m\x1b[90m (2)\x1b[39m": (2, 0),
    "Test Suites: 1 passed, 1 total\nTests:       1 skipped, 2 passed, 3 total\nSnapshots:   0 total": (2, 1),
    "    - three\n\n\n  2 passing (16ms)\n  1 pending\n": (2, 1),
    "bun test v1.4.4 (38afee6c8)\n\n 2 pass\n 1 skip\n 0 fail\n 1 expect() calls\nRan 3 tests across 1 file.": (2, 1),
    "Go tests: 2 passed, 0 failed, 2 skipped.": (2, 2),
    # Two packages of a workspace, each with its own summary.
    "# tests 3\n# pass 3\n# fail 0\n# skipped 0\n# tests 2\n# pass 1\n# fail 0\n# skipped 1": (4, 1),
    # A runner that found no test and was told to pass says so in words, with no summary.
    "No test files found, exiting with code 0": (0, 0),                                 # vitest --passWithNoTests
    "No tests found, exiting with code 0": (0, 0),                                      # jest --passWithNoTests
    # cargo test on a package with no test target prints its build and nothing more.
    "    Finished `test` profile [unoptimized + debuginfo] target(s) in 0.06s": (0, 0),
    "    Finished `dev` profile [unoptimized + debuginfo] target(s) in 0.06s": None,     # clippy or a build
    # Another runner on cargo's build (nextest) has a summary of its own, which is not read.
    "    Finished `test` profile [unoptimized] target(s) in 0.1s\n     Summary [ 0.004s] 3 tests run: 3 passed": None,
    "ok  \tx\t0.020s\nAll checks passed!\n 2 pass": None,
    "": None,
}

SUITE = """\
import os, sys, unittest
sys.path.insert(0, 'src')
import calc, flags

class Calc(unittest.TestCase):
    def test_add(self):
        self.assertEqual(calc.add(2, 3), 5)
    @unittest.skipUnless(flags.SLOW, 'slow tests are off')
    def test_big(self):
        self.assertEqual(calc.add(10 ** 6, 1), 10 ** 6 + 1)
    @unittest.skipUnless(flags.SLOW, 'slow tests are off')
    def test_bigger(self):
        self.assertEqual(calc.add(10 ** 9, 1), 10 ** 9 + 1)
"""
RUN = "python3 -m unittest discover -s tests"
CHECK = "python3 -c \"import sys; sys.path.insert(0, 'src'); import calc; assert calc.add(2, 3) == 5\""
ASKS = "- The slow tests are switched off: they move to the nightly run."


def config():
    return f"""\
[commands]
verify = '''{RUN}'''
timeout_secs = 60

[tests]
paths = ["tests/**"]

[map]
ignore = ["tests"]

[review]
command = "python3 {FAKE}"

[consult]
command = "python3 {FAKE} --consult"
"""


def events(p, kind, branch, nn=None):
    nn = nn or branch.split("-")[0]
    rows = [json.loads(l) for l in p.git("show", f"{branch}:.rail/journal/{nn}-events.jsonl").splitlines()]
    return [e for e in rows if e["event"] == kind]


class Reader(unittest.TestCase):
    def test_each_runners_summary_is_read_and_an_output_with_none_is_not_counted(self):
        for text, want in PRINTED.items():
            got = counted.counts(text)
            self.assertEqual(got and (got["ran"], got["skipped"]), want, text)

    def test_only_a_passed_run_of_no_test_is_told_so(self):
        self.assertIsNone(counted.none_ran(None))
        self.assertIsNone(counted.none_ran({"ran": 1, "skipped": 5}))
        self.assertIn("ran no test (2 skipped)", counted.none_ran({"ran": 0, "skipped": 2}))


class Counted(RailTest):
    def project(self, slow="True", flags_in_scope=True):
        p = self.fixture(config=config(), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "src/flags.py": f"SLOW = {slow}\n",
            "tests/test_calc.py": SUITE})
        return p

    def first(self, p):
        """Ticket 1 mends add and merges: the base branch's journal then holds the count of its verify."""
        p.add(ticket(scope=("src/**", "tests/**"), check=CHECK))
        p.rail("next")
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=p.worktree("1"))
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")

    def second(self, p, body="", **files):
        p.add(ticket(title="Tidy", scope=("src/**", "tests/**"), check=CHECK, body=body))
        p.rail("next")
        for path, text in files.items():
            p.write(path.replace("__", "/") + ".py", text, base=p.worktree("2"))

    def test_the_count_is_on_the_step_and_fewer_tests_than_the_base_ran_raise_one_question(self):
        p = self.project()
        self.first(p)
        (step,) = [e for e in events(p, "step", "main", "1") if e["step"] == "verify" and e["result"] == "pass"][-1:]
        self.assertEqual(step["tests"], {"ran": 3, "skipped": 0})

        self.second(p, src__flags="SLOW = False\n")
        p.queue_reviews(said("lost", "flags.py switches two tests off, and the ticket asks for a tidy-up."))
        stopped = p.rail("advance", "2", expect=3)
        asked = events(p, "question", "2-tidy")
        self.assertEqual([(q["id"], q["type"], q["key"]) for q in asked], [("Q1", "fewer-tests", "verify")])
        self.assertEqual(asked[0]["fact"]["said"], "`verify` ran 1 test(s) and skipped 2; the same command on the base"
                                                   " branch's code, run on this machine, ran 3 and skipped 0.")
        (here,) = events(p, "base_counts", "2-tidy")
        self.assertEqual((here["steps"], here["journal"]), (
            {"verify": {"ran": 3, "skipped": 0}}, {"verify": {"ran": 3, "skipped": 0, "ticket": "1"}}))
        (run,) = p.briefs()[-1:]
        for text in ("# One question about ticket 2 (Q1, fewer-tests)", "- With this change: 1 ran, 2 skipped.",
                     f"- The base branch's code ({here['base']}): 3 ran, 0 skipped.",
                     "So the difference comes from the change, not from the machine.", f"$ {RUN}",
                     "## The test files the change touches\n(none)", "- src/flags.py",
                     "- `asked`: the contract asks for those tests to be removed,",
                     "- `lost`: the change stops tests from running,"):
            self.assertIn(text, run["brief"])
        self.assertEqual((stopped["state"], stopped["steps"][-1]["detail"]), ("implementing", "Q1 fewer-tests: lost"))
        self.assertIn("Make the tests run again:", stopped["action"]["brief"])

        # The worker lets them run again: the count is the base's, and nothing is asked.
        p.write("src/flags.py", "SLOW = True\nNOTE = 'kept on'\n", base=p.worktree("2"))
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "2")["state"], "merge-ready")
        self.assertEqual(len(events(p, "question", "2-tidy")), 1)
        self.assertEqual(len(events(p, "base_counts", "2-tidy")), 1)  # counted once, when the count fell

    def test_asked_with_a_line_of_the_ticket_lets_it_go_on_and_a_count_that_differs_by_machine_asks_nothing(self):
        p = self.project()
        self.first(p)
        self.second(p, body=f"{ASKS}\n", src__flags="SLOW = False\n")
        p.queue_reviews(said("asked", evidence="Slow tests are deleted."), said("asked", evidence=ASKS), clean())
        self.assertEqual(p.rail("advance", "2", expect=3)["state"], "merge-ready")
        self.assertEqual([(a["answer"], a.get("evidence_ok")) for a in events(p, "answered", "2-tidy")],
                         [("asked", False), ("asked", True)])

        # The base branch's journal holds a count from a machine that has a service this one lacks. The base's
        # tests are counted here, where they run no more than the change's do, and nothing is asked.
        q = self.fixture("machine", config=config(), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "src/flags.py": "SLOW = True\n",
            "tests/test_calc.py": SUITE.replace("@unittest.skipUnless(flags.SLOW, 'slow tests are off')\n    def test_bigger",
                                                "@unittest.skipUnless(os.environ.get('NOTES_SERVICE'), 'no service')\n"
                                                "    def test_bigger")})
        q.add(ticket(scope=("src/**", "tests/**"), check=CHECK))
        q.rail("next")
        q.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=q.worktree("1"))
        q.queue_reviews(clean())
        there = {"NOTES_SERVICE": "1"}
        self.assertEqual(q.rail("advance", "1", env_extra=there)["state"], "merge-ready")
        self.assertEqual(q.rail("advance", "1", env_extra=there)["state"], "merged")
        self.second(q, src__flags="SLOW = True\nNOTE = 'tidied'\n")
        q.queue_reviews(clean())
        self.assertEqual(q.rail("advance", "2")["state"], "merge-ready")
        (here,) = events(q, "base_counts", "2-tidy")
        self.assertEqual((here["journal"]["verify"]["ran"], here["steps"]), (3, {"verify": {"ran": 2, "skipped": 1}}))
        self.assertEqual(events(q, "question", "2-tidy"), [])

    def test_a_projects_first_ticket_is_counted_against_the_base_though_no_journal_holds_a_count(self):
        p = self.fixture(config=config(), files={
            "src/calc.py": "def add(a, b):\n    return a + b\n", "src/flags.py": "SLOW = True\n",
            "tests/test_calc.py": SUITE})
        check = CHECK.replace("calc.add(2, 3) == 5", "calc.sub(5, 3) == 2")
        p.add(ticket(scope=("src/**", "tests/**"), check=check))
        p.rail("next")
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n\n\ndef sub(a, b):\n    return a - b\n",
                base=p.worktree("1"))
        p.write("src/flags.py", "SLOW = False\n", base=p.worktree("1"))
        p.queue_reviews(said("lost", "flags.py switches two tests off, and the ticket asks for sub."))
        stopped = p.rail("advance", "1", expect=3)
        (here,) = events(p, "base_counts", "1-fix-add")
        self.assertEqual((here["steps"], here["journal"]), ({"verify": {"ran": 3, "skipped": 0}}, {}))
        self.assertEqual([(q["type"], q["key"]) for q in events(p, "question", "1-fix-add")], [("fewer-tests", "verify")])
        self.assertEqual(stopped["steps"][-1]["detail"], "Q1 fewer-tests: lost")

    def test_a_run_of_no_test_fails_verify_and_a_base_that_runs_none_is_a_red_base(self):
        p = self.project()
        self.first(p)
        self.second(p, tests__test_calc=SUITE.replace("class Calc", "@unittest.skip('later')\nclass Calc"))
        failed = p.rail("advance", "2", expect=3)
        (step,) = [x for x in failed["steps"] if x.get("result") == "fail"]
        self.assertEqual((failed["reason"]["code"], step["step"], step["detail"]), ("STEP_FAILED", "verify", "no test ran"))
        self.assertIn("its test runner ran no test (3 skipped): a suite that runs nothing checks nothing.",
                      failed["action"]["brief"])

        q = self.fixture("none", config=config(), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "src/flags.py": "SLOW = True\n",
            "tests/test_calc.py": SUITE.replace("class Calc", "@unittest.skip('later')\nclass Calc")})
        q.add(ticket(scope=("src/**",), check=CHECK))
        q.rail("next")
        q.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=q.worktree("1"))
        red = q.rail("advance", "1", expect=3)
        self.assertEqual([x["detail"] for x in red["steps"] if x.get("result") == "fail"], ["red base"])
        self.assertIn("verify fails on the base branch too", red["action"]["brief"])

    def test_a_test_deleted_with_its_code_is_asked_about_as_an_old_test_and_not_twice(self):
        p = self.project()
        self.first(p)
        fewer = SUITE.replace("    def test_add(self):\n        self.assertEqual(calc.add(2, 3), 5)\n", "") \
            .replace("calc.add(10 ** 6, 1), 10 ** 6 + 1", "calc.add(10 ** 6, 1), 10 ** 6 + 2")
        self.second(p, body="- add counts one more for large numbers.\n", tests__test_calc=fewer,
                    src__calc="def add(a, b):\n    return a + b + (1 if a == 10 ** 6 else 0)\n")
        p.queue_reviews(said("contract", evidence="- add counts one more for large numbers."), clean())
        self.assertEqual(p.rail("advance", "2")["state"], "merge-ready")
        self.assertEqual([q["type"] for q in events(p, "question", "2-tidy")], ["old-test"])
        self.assertEqual(events(p, "base_counts", "2-tidy"), [])  # no count is taken for a question that is not asked
