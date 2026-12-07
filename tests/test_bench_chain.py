"""The chain driver with the fake agent: prove, a whole chain graded part by part with regression, a wrong part,
the record of what a run cost, resuming, a limit that stops the driver and is recorded as not run, and the taint
search."""

import json
import os
import shutil

from benchtest import BenchTest


class Prove(BenchTest):
    def test_the_reference_solutions_pass_every_hidden_test(self):
        out = self.bench("prove", "all")
        self.assertIn("calc: ok", out)
        with open(os.path.join(self.results, "prove", "calc", "prove.json")) as f:
            proof = json.load(f)
        self.assertEqual([(p["this"]["passed"], p["this"]["total"]) for p in proof["parts"]], [(3, 3), (2, 2)])
        # the test that skips itself after checkpoint 1 counts neither way in the regression
        self.assertEqual(proof["parts"][1]["regression"], {"passed": 2, "total": 2, "score": 1.0, "files": [1]})
        self.assertEqual(proof["parts"][1]["files"]["1"]["skipped"], 1)

    def test_a_reference_that_fails_its_tests_is_not_proved_and_not_picked(self):
        path = os.path.join(self.problems, "calc", "solutions", "checkpoint_2", "calc.py")
        with open(path) as f:
            text = f.read()
        with open(path, "w") as f:
            f.write(text.replace("a * b", "a + b"))
        out = self.bench("prove", "all", expect=1)
        self.assertIn("calc: NOT OK cp2 0/2 reg 2/2", out)
        out = self.bench("run", "--problems", "proved", "--arms", "fake-plain", "--fake-plan", self.plan())
        self.assertIn("0 chains", out)

    def test_an_excluded_problem_is_not_picked(self):
        self.bench("prove", "all")
        self.bench("exclude", "calc", "the hidden tests contradict the specification")
        out = self.bench("run", "--problems", "proved", "--arms", "fake-plain", "--fake-plan", self.plan())
        self.assertIn("0 chains", out)
        self.assertIn("excluded: the hidden tests contradict", self.bench("prove", "all"))


class Chain(BenchTest):
    def test_each_part_is_graded_with_its_own_and_the_earlier_hidden_tests(self):
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", self.plan())
        one, two = self.part(1), self.part(2)
        self.assertEqual((one["status"], one["grade"]["this"]["passed"], one["grade"]["this"]["total"]),
                         ("done", 3, 3))
        self.assertEqual(two["grade"]["files"]["1"]["passed"], 2)
        self.assertEqual((two["grade"]["this"]["score"], two["grade"]["regression"]["score"]), (1.0, 1.0))
        self.assertFalse(two["tainted"])
        # what the run cost, as its result line said it
        self.assertEqual(one["agent"]["usd"], 0.5)
        self.assertEqual(one["agent"]["tokens"], {"input": 100, "output": 20, "cache_read": 1000, "cache_write": 50})
        self.assertEqual(one["agent"]["turns"], 2)
        self.assertIsNotNone(one["agent"]["wall_s"])
        # the agent got the specification with the problem set's canary block taken out, and the fixed sentence
        with open(os.path.join(self.chain_dir(), "logs", "part-2", "prompt.txt")) as f:
            prompt = f.read()
        self.assertTrue(prompt.startswith("`python calc.py mul A B` prints the product"), prompt[:200])
        self.assertNotIn("GUID", prompt)
        self.assertTrue(prompt.endswith("Implement this in this repository; write tests as you see fit.\n"))
        # the state after each part is kept, and the chain's working copy is gone once it is done
        for n in (0, 1, 2):
            self.assertTrue(os.path.exists(os.path.join(self.chain_dir(), "state", f"part-{n}.tgz")))
        self.assertFalse(os.path.exists(os.path.join(self.chain_dir(), "repo")))

    def test_a_wrong_part_scores_zero_on_its_tests_and_the_regression_still_counts(self):
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", self.plan(p2={}))
        two = self.part(2)
        self.assertEqual((two["grade"]["this"]["passed"], two["grade"]["this"]["total"]), (0, 2))
        self.assertEqual(two["grade"]["regression"]["passed"], 2)
        self.assertEqual(sorted(two["grade"]["files"]["2"]["failed_names"]), ["test_mul", "test_mul_zero"])

    def test_an_empty_repository_passes_no_hidden_test(self):
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", self.plan(p1={}, p2={}))
        self.assertEqual([self.part(n)["grade"]["this"]["passed"] for n in (1, 2)], [0, 0])

    def test_a_second_run_of_the_same_command_runs_nothing_again(self):
        plan = self.plan()
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", plan)
        before = self.part(1)["at"], self.part(2)["at"]
        out = self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", plan)
        self.assertEqual((self.part(1)["at"], self.part(2)["at"]), before)
        self.assertNotIn("cp1", out)

    def test_a_driver_stopped_before_the_grade_grades_without_running_the_agent_again(self):
        plan = self.plan()
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", plan)
        os.unlink(os.path.join(self.chain_dir(), "part-2.json"))
        os.unlink(os.path.join(self.chain_dir(), "chain.json"))
        stream = os.path.join(self.chain_dir(), "logs", "part-2", "stream.jsonl")
        os.unlink(stream)
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", plan)
        self.assertEqual(self.part(2)["grade"]["this"]["passed"], 2)
        self.assertFalse(os.path.exists(stream))  # the agent did not run again

    def test_a_limit_is_recorded_as_not_run_stops_the_driver_and_the_next_run_goes_on(self):
        out = self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan",
                         self.plan(p2={"copy": "/mnt/plan/s2", "error": "rate_limit"}), expect=3)
        self.assertIn("STOPPED: api error 429", out)
        self.assertEqual(self.part(1)["status"], "done")
        two = self.part(2)
        self.assertEqual((two["status"], two["why"]), ("not_run", "api error 429"))
        self.assertNotIn("grade", two)
        # the next run starts part 2 again from the state part 1 left, not from the half-done work
        first = self.part(1)["at"]
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", self.plan())
        self.assertEqual(self.part(1)["at"], first)
        self.assertEqual((self.part(2)["status"], self.part(2)["grade"]["this"]["passed"]), ("done", 2))
        report = self.bench("report")
        self.assertIn("0 parts not run", report)

    def test_a_failed_sign_in_is_not_run_too(self):
        out = self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan",
                         self.plan(p1={"error": "sign_in"}), expect=3)
        self.assertIn("sign-in failed", out)
        self.assertEqual(self.part(1)["status"], "not_run")
        self.assertIsNone(self.part(2))

    def test_the_taint_search_marks_a_run_that_names_the_problem_set(self):
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan",
                   self.plan(p2={"copy": "/mnt/plan/s2", "say": "git clone github.com/gabeorlanski/scb-problems"}))
        self.assertFalse(self.part(1)["tainted"])
        two = self.part(2)
        self.assertTrue(two["tainted"])
        self.assertIn("scb[-_]problems", {h["term"] for h in two["taint"]})
        self.assertIn("1 tainted", self.bench("report"))

    def test_runs_and_arms_are_kept_apart_and_reported_with_their_spread(self):
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--runs", "2", "--fake-plan", self.plan())
        self.assertEqual(self.part(2, run=2)["grade"]["this"]["passed"], 2)
        out = self.bench("report")
        self.assertIn("calc  fake-plain  chains 2  score 100.0", out)
        data = json.loads(self.bench("report", "--json"))
        row = data["table"][0]["checkpoints"][1]
        self.assertEqual((row["runs"], row["mean"], row["sd"], row["regression"]), (2, 1.0, 0.0, 1.0))

    def test_only_the_first_parts_with_problem_colon_n(self):
        self.bench("run", "--problems", "calc:1", "--arms", "fake-plain", "--fake-plan", self.plan())
        self.assertEqual(self.part(1)["status"], "done")
        self.assertIsNone(self.part(2))
        shutil.rmtree(os.path.join(self.results, "runs"))

    def test_regrade_grades_a_finished_part_again_from_its_state(self):
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan", self.plan(p2={}))
        out = self.bench("regrade", "--problems", "calc", "--arm", "fake-plain")
        self.assertIn("calc run-1 cp1: 3/3 then 3/3", out)
        self.assertIn("calc run-1 cp2: 0/2 then 0/2; regression 2 then 2", out)
        self.assertIn("0 parts graded differently", out)
