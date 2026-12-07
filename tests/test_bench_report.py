"""The report's arithmetic on made-up part results: means and spread per checkpoint, chain and later scores, and the
paired difference of two arms with its standard errors. No sandbox, no model."""

import json
import math
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from bench import report  # noqa: E402


def part(problem, arm, run, n, passed, total, usd=1.0, status="done", tainted=False):
    return {"status": status, "problem": problem, "arm": arm, "run": run, "checkpoint": n, "tainted": tainted,
            "agent": {"usd": usd, "wall_s": 60, "tokens": {"input": 10, "output": 5, "cache_read": 100,
                                                           "cache_write": 1}},
            "grade": {"this": {"passed": passed, "total": total, "score": passed / total},
                      "regression": {"passed": 1, "total": 1, "score": 1.0}}}


class Report(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bench-report-")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def put(self, p):
        folder = os.path.join(self.tmp, p["problem"], p["arm"], f"run-{p['run']}")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, f"part-{p['checkpoint']}.json"), "w") as f:
            json.dump(p, f)

    def test_means_spread_and_the_paired_difference(self):
        # arm a: later scores 0.5 and 0.7; arm b: 0.8 and 0.8, on problem x. Problem y: a 0.4, 0.4; b 0.5, 0.7.
        for run, (a2, b2) in enumerate([(5, 8), (7, 8)], 1):
            for arm, s2 in (("a", a2), ("b", b2)):
                self.put(part("x", arm, run, 1, 10, 10))
                self.put(part("x", arm, run, 2, s2, 10))
        for run, (a2, b2) in enumerate([(4, 5), (4, 7)], 1):
            for arm, s2 in (("a", a2), ("b", b2)):
                self.put(part("y", arm, run, 1, 10, 10))
                self.put(part("y", arm, run, 2, s2, 10))
        self.put(part("y", "b", 3, 1, 0, 10, status="not_run"))
        self.put(part("y", "b", 4, 1, 10, 10, tainted=True))
        results, left = report.load(self.tmp)
        self.assertEqual(left, {"not_run": 1, "error": 0, "tainted": 1})
        table = report.summarize(results)
        xa = table[("x", "a")]
        self.assertAlmostEqual(xa["checkpoints"][1]["mean"], 0.6)
        self.assertAlmostEqual(xa["checkpoints"][1]["sd"], math.sqrt(0.02))
        self.assertEqual((xa["checkpoints"][1]["low"], xa["checkpoints"][1]["high"]), (0.5, 0.7))
        self.assertAlmostEqual(xa["later"], 0.6)
        self.assertAlmostEqual(xa["score"], 0.8)
        self.assertEqual(xa["checkpoints"][0]["tokens"]["cache_read"], 100)
        pairs = report.paired(table, "a", "b")
        x = pairs["problems"][0]
        self.assertAlmostEqual(x["later"]["diff"], 0.2)
        self.assertAlmostEqual(x["later"]["se"], math.sqrt(0.02 / 2 + 0 / 2))
        y = pairs["problems"][1]
        self.assertAlmostEqual(y["later"]["diff"], 0.2)
        overall = pairs["overall"]["later"]
        self.assertAlmostEqual(overall["diff"], 0.2)
        self.assertAlmostEqual(overall["se"], 0.0)
        text = report.render(table, left, pairs)
        self.assertIn("x: score +10.0 (SE 5.0); later +20.0 (SE 10.0)", text)
        self.assertIn("over 2 problems, later: +20.0", text)

    def test_a_chain_missing_a_part_has_no_chain_score(self):
        self.put(part("x", "a", 1, 1, 10, 10))
        self.put(part("x", "a", 1, 2, 5, 10))
        self.put(part("x", "a", 2, 1, 10, 10))
        table = report.summarize(report.load(self.tmp)[0])
        self.assertEqual(table[("x", "a")]["chains"], 1)
        self.assertEqual(table[("x", "a")]["checkpoints"][0]["runs"], 2)


if __name__ == "__main__":
    unittest.main()
