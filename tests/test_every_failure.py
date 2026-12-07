"""One ship gives every fact it can (rail docs loop): the steps that do not depend on each other all run, the brief
holds every failure under its own step, and the ship is one attempt however many of its steps failed.

The projects are the shop of test_projects.py, whose package managers are stand-ins that need no toolchain. The
triage and consult runs are the reviewer's stand-in (fake_reviewer.py), and the question type is test_triage.py's."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG as CALC
from railtest import RailTest, ticket
from test_projects import CONFIG, ShopTest, events
from test_triage import MARKED, PLANTED, said

RULE = '\n[[rules]]\nid = "no-new-suppressions"\nforbid = ["# noqa"]\nfix = "Fix the cause instead."\n'
ONE, TWO = "test -f api/one.txt", "test -f api/two.txt"


def contract(title, scope, checks):
    scopes = ", ".join(f'"{s}"' for s in scope)
    return "\n".join(["+++", f'title = "{title}"', 'tier = "AUTO"', f"scope_paths = [{scopes}]", "+++", "",
                      "## Why", "The shop needs it.", "", "## Done Contract", *[f"- Check: `{c}`" for c in checks], ""])


def failed_steps(answer):
    return [(s["step"], s.get("detail")) for s in answer["steps"] if s.get("result") == "fail"]


def not_run(answer):
    return [s["step"] for s in answer["steps"] if s["status"] == "not_run"]


class EveryFailure(ShopTest):
    def claimed(self, config=CONFIG, scope=("api/**",), checks=(ONE, TWO)):
        p = self.shop(config=config)
        nn = p.add(contract("Answer 201", list(scope), checks))["ticket"]
        p.rail("next", "--ticket", nn)
        return p, nn

    def test_three_kinds_of_failure_are_all_in_one_brief_and_the_ship_is_one_attempt(self):
        # A broken rule, a failing part of verify and two failing Check: lines: none depends on another.
        p, nn = self.claimed(config=CONFIG + RULE + "\n[retry]\nbudget = 9\ncap = 2\n")
        p.write("api/api.py", "def handle():\n    return 201  # noqa\n# BROKEN\n", base=p.worktree(nn))
        self.calls()
        failed = p.rail("advance", nn, expect=3)
        self.assertEqual(failed_steps(failed), [
            ("rules", "1 broken: no-new-suppressions"), ("verify:api", "tests: exit 1"),
            ("checks", f"{ONE}: exit 1"), ("checks", f"{TWO}: exit 1")])
        # Each part of verify is a receipt of its own, and the parts after the one that failed ran too.
        parts = [(s.get("detail"), s["result"]) for s in failed["steps"] if s["step"] == "verify:api"]
        self.assertEqual(parts, [("format", "pass"), ("lint", "pass"), ("types", "pass"), ("tests: exit 1", "fail"),
                                 ("audit", "pass")])
        self.assertIn("whole", self.calls())  # and so did [commands] verify
        brief = failed["action"]["brief"]
        self.assertIn("Ship of ticket 1 failed, with 4 failures. Each is below, under the step that failed.", brief)
        for block in ("'rules': 1 broken: no-new-suppressions\napi/api.py", "'verify:api': tests: exit 1\n$ uv run pytest -q",
                      f"'checks': {ONE}: exit 1\n$ {ONE}", f"'checks': {TWO}: exit 1\n$ {TWO}"):
            self.assertIn(block, brief)
        # The journal holds one event for each failure, all of the same ship.
        fails = [e for e in events(p, nn, "1-answer-201", "step") if e["result"] == "fail"]
        self.assertEqual([(e["step"], e.get("part")) for e in fails],
                         [("rules", None), ("verify:api", "tests"), ("checks", None), ("checks", None)])
        self.assertEqual(len({e["ship"] for e in fails}), 1)
        # A fresh worker reads the same failures from `rail next`.
        again = p.rail("next", "--ticket", nn)
        self.assertEqual((again["owner"], again["reason"]["code"]), ("agent", "STEP_FAILED"))
        self.assertEqual([(x["step"], x.get("detail")) for x in again["action"]["facts"]["failures"]], failed_steps(failed))
        self.assertIn("The last ship of ticket 1 failed, with 4 failures.", again["action"]["brief"])
        for block in ("'rules': 1 broken: no-new-suppressions\napi/api.py", "'verify:api': tests: exit 1\n$ uv run pytest -q",
                      f"'checks': {TWO}: exit 1\n$ {TWO}"):
            self.assertIn(block, again["action"]["brief"])
        # One ship is one attempt: four failures, two of them at `checks`, and the cap of two is not reached. The
        # second ship is the second attempt, and reaches it.
        second = p.rail("advance", nn, expect=3)
        self.assertEqual(second["reason"]["code"], "DIAGNOSE")
        self.assertEqual(p.undiagnosed(nn)["reason"]["code"], "DROPPED")  # AUTO: the engine drops it, with the reason
        with open(p.path(".git", "rail", "ids", "1.dropped")) as f:
            mark = json.load(f)["dropped"]
        self.assertIn("'rules' failed 2 times since it last passed, whatever the output ([retry] cap)", mark["reason"])

    def test_a_setup_that_fails_ends_the_ship_and_what_failed_before_it_is_still_in_the_brief(self):
        # The change adds a project, which the ship sets up when verify comes to it, after the project before it.
        p, nn = self.claimed(scope=("api/**", "jobs/**"), checks=(ONE,))
        work = p.worktree(nn)
        p.write("api/api.py", "def handle():\n    return 201\n# BROKEN\n", base=work)
        p.write("jobs/pyproject.toml", '[project]\nname = "shop-jobs"\nversion = "0.1.0"\n', base=work)
        p.write("jobs/uv.lock", "version = 1\n", base=work)
        self.calls()
        failed = p.rail("advance", nn, expect=3, env_extra={"SHOP_SETUP_FAILS": "jobs"})
        self.assertEqual(failed_steps(failed), [("verify:api", "tests: exit 1"), ("setup:jobs", "exit 1")])
        # Nothing of the project is installed, so nothing after its setup runs: not its verify, not [commands]
        # verify, not the Check: line. (The shop has no ARCHITECTURE.md, so no ship lints it.)
        self.assertEqual(not_run(failed), ["doc-lint", "verify:jobs", "verify", "checks"])
        called = self.calls()
        self.assertNotIn("whole", called)
        self.assertEqual([line for line in called if line.startswith("uv jobs:")], ["uv jobs: sync --locked"])
        brief = failed["action"]["brief"]
        self.assertIn("Ship of ticket 1 failed, with 2 failures.", brief)
        self.assertIn("'verify:api': tests: exit 1", brief)
        self.assertIn("'setup:jobs': exit 1\n$ uv sync --locked", brief)
        # With nothing else wrong, the setup is the one failure, and it still ends the ship.
        p.write("api/api.py", "def handle():\n    return 201\n", base=work)
        alone = p.rail("advance", nn, expect=3, env_extra={"SHOP_SETUP_FAILS": "jobs"})
        self.assertEqual(failed_steps(alone), [("setup:jobs", "exit 1")])
        self.assertEqual(not_run(alone), ["doc-lint", "verify:jobs", "verify", "checks"])
        self.assertIn("Ship of ticket 1 failed at 'setup:jobs'.", alone["action"]["brief"])

    def test_the_same_failures_twice_are_the_same_failure_again_and_a_ship_that_lost_one_of_them_is_not(self):
        p, nn = self.claimed()  # [retry] budget is 2: the same failure twice in a row, and consult advises
        work = p.worktree(nn)
        p.write("api/api.py", "def handle():\n    return 201\n# BROKEN\n", base=work)
        first = p.rail("advance", nn, expect=3)
        self.assertEqual(failed_steps(first), [("verify:api", "tests: exit 1"), ("checks", f"{ONE}: exit 1"),
                                               ("checks", f"{TWO}: exit 1")])
        # One Check: line passes now. The tests fail exactly as before, and the ship still lost a failure: progress.
        p.write("api/two.txt", "done\n", base=work)
        fewer = p.rail("advance", nn, expect=3)
        self.assertEqual(failed_steps(fewer), [("verify:api", "tests: exit 1"), ("checks", f"{ONE}: exit 1")])
        self.assertEqual(events(p, nn, "1-answer-201", "consulted"), [])
        self.assertNotIn("consult", [s["step"] for s in fewer["steps"]])
        # The same two failures again: the same failure twice in a row.
        same = p.rail("advance", nn, expect=3)
        self.assertEqual(failed_steps(same), failed_steps(fewer))
        self.assertEqual(same["steps"][-1]["step"], "consult")
        self.assertEqual([(e["trigger"], e["step"]) for e in events(p, nn, "1-answer-201", "consulted")],
                         [("retry_cap", "verify:api")])
        self.assertIn("consult says change", same["action"]["brief"])

    def test_a_sensor_that_runs_the_tests_is_left_out_of_a_ship_whose_tests_failed(self):
        # python-untested runs the project's tests to see which changed lines they run (`runs_tests`). Tests that
        # fail measure nothing, and the brief already holds their failure.
        only = 'sensors_off = ["[!p]*", "python-[!u]*", "python-und*"]\n'  # every sensor but python-untested
        p, nn = self.claimed(config=only + CONFIG, checks=("test -f README.md",))
        work = p.worktree(nn)
        p.write("api/api.py", "def handle():\n    return 201\n# BROKEN\n", base=work)
        self.calls()
        failed = p.rail("advance", nn, expect=3)
        self.assertEqual(failed_steps(failed), [("verify:api", "tests: exit 1")])
        self.assertEqual([(s["result"], s.get("detail")) for s in failed["steps"] if s["step"] == "sensors"],
                         [("pass", "left out, since the tests failed: python-untested")])
        # The one run with coverage on is the sensor's as the `tests` part of verify (rail docs sensors), before the
        # project's own command: the sensors step ran none.
        self.assertEqual(len([c for c in self.calls() if "--with coverage==" in c]), 1)
        # With tests that pass, the sensors step runs the sensor: the stand-in for uv measures nothing, so the run
        # in verify kept no report, and the sensor's own run can't report either.
        p.write("api/api.py", "def handle():\n    return 201\n", base=work)
        shipped = p.rail("advance", nn, expect=3)
        self.assertEqual(failed_steps(shipped), [("sensors", "python-untested: exit 2, which the sensor does not declare")])
        self.assertEqual(len([c for c in self.calls() if "--with coverage==" in c]), 2)


class RedBase(RailTest):
    def test_on_a_red_base_a_check_that_fails_beside_verify_is_no_attempt_either(self):
        # Someone breaks the base branch after the claim: verify fails there too. The ticket's own Check: line
        # fails in the same ship, and may fail for the base's reason alone, so the ship spends no attempt.
        p = self.fixture(config=CALC.replace("python3 -m py_compile src/calc.py", "python3 -m compileall -q src"))
        p.add(ticket())
        p.rail("next")
        p.write("src/note.py", "NOTE = 1\n", base=p.worktree("1"))  # the work so far: the check does not pass yet
        p.write("src/broken.py", "def broken(:\n")
        p.git("add", "src/broken.py")
        p.git("commit", "--quiet", "-m", "someone breaks main")
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual([s["step"] for s in failed["steps"] if s.get("result") == "fail"], ["verify", "checks"])
        fails = [e for e in events(p, "1", "1-fix-add", "step") if e["result"] == "fail"]
        self.assertEqual([(e["step"], e["counted"]) for e in fails], [("verify", False), ("checks", False)])
        brief = failed["action"]["brief"]
        self.assertIn("'verify': red base\nverify fails on the base branch too, so this attempt doesn't count.", brief)
        self.assertIn("verify fails on the base branch too, so this may be the base's failure: it doesn't count.", brief)
        self.assertNotIn("Nothing was checked", brief)  # that is said of a command that could not start
        p.rail("next")  # opens the ticket that fixes the base
        self.assertEqual(p.rail("next", "--ticket", "1")["reason"]["code"], "RED_BASE")


class EveryAnswer(RailTest):
    def test_two_open_questions_about_one_patch_are_both_answered_before_the_change_goes_back(self):
        p = self.fixture()
        with open(p.path(".rail", "engine", "rail", "triage.py"), "a") as f:
            f.write(PLANTED)
        p.git("commit", "--quiet", "-am", "a question type of this project's own")
        p.add(ticket())
        p.rail("next")
        p.write("src/calc.py", MARKED + "\n\ndef twice(a):\n    return add(a, a)  # ASK again\n", base=p.worktree("1"))
        p.queue_reviews(said("not-asked", "The check does not read the first comment."),
                        said("not-asked", "Nor does it read the second."))
        stopped = p.rail("advance", "1", expect=3)
        self.assertEqual((stopped["state"], stopped["owner"], stopped["reason"]["code"]), ("implementing", "agent", "STEP_FAILED"))
        journal = events(p, "1", "1-fix-add")
        self.assertEqual([(e["id"], e["answer"]) for e in journal if e["event"] == "answered"],
                         [("Q1", "not-asked"), ("Q2", "not-asked")])
        self.assertEqual([(s["step"], s["detail"], s["result"]) for s in stopped["steps"] if s["step"] == "triage"],
                         [("triage", "Q1 marked: not-asked", "fail"), ("triage", "Q2 marked: not-asked", "fail")])
        self.assertEqual(len(p.briefs()), 2)  # two triage runs, and no review of a patch that is about to change
        brief = stopped["action"]["brief"]
        for line in ("Ticket 1 shipped, and 2 triage answers stopped it. Each is below.",
                     "What raised the question: src/calc.py:2 says return a + b  # ASK",
                     "Its reason: The check does not read the first comment.",
                     "What raised the question: src/calc.py:6 says return add(a, a)  # ASK again",
                     "Its reason: Nor does it read the second.",
                     "then run: rail advance 1"):
            self.assertIn(line, brief)
        self.assertEqual([x["question"] for x in stopped["action"]["facts"]["triage"]], ["Q1", "Q2"])
        self.assertEqual(p.rail("next")["action"]["brief"], brief)  # a fresh worker reads the same from the journal
        # Shipped again with nothing changed, both answers stand, with no run: the same failure twice in a row, so
        # the two runs were one attempt, and consult advises.
        same = p.rail("advance", "1", expect=3)
        self.assertEqual([(s["step"], s.get("detail")) for s in same["steps"][-3:]],
                         [("triage", "Q1 marked: not-asked"), ("triage", "Q2 marked: not-asked"), ("consult", "change")])
        self.assertEqual(len([b for b in p.briefs() if not b["consult"]]), 2)
        self.assertIn("Its reason: Nor does it read the second.", same["action"]["brief"])

    def test_an_answer_that_lets_the_change_through_after_one_that_stops_it_is_still_given(self):
        p = self.fixture()
        with open(p.path(".rail", "engine", "rail", "triage.py"), "a") as f:
            f.write(PLANTED)
        p.git("commit", "--quiet", "-am", "a question type of this project's own")
        p.add(ticket())
        p.rail("next")
        p.write("src/calc.py", MARKED + "\n\ndef twice(a):\n    return add(a, a)  # ASK again\n", base=p.worktree("1"))
        p.queue_reviews(said("not-asked", "The check does not read the comment."), said("harmless"))
        stopped = p.rail("advance", "1", expect=3)
        self.assertEqual([(s["detail"], s["result"]) for s in stopped["steps"] if s["step"] == "triage"],
                         [("Q1 marked: not-asked", "fail"), ("Q2 marked: harmless", "pass")])
        self.assertEqual((stopped["state"], stopped["reason"]["code"]), ("implementing", "STEP_FAILED"))
        self.assertIn("Ticket 1 shipped, and a triage answer stopped it (Q1 marked: not-asked).", stopped["action"]["brief"])
        self.assertEqual([x["question"] for x in stopped["action"]["facts"]["triage"]], ["Q1"])
