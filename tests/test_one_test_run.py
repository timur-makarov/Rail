"""One run of a project's tests serves its verify and its untested-line sensor (rail docs sensors).

Here the sensor and the package managers are stand-ins, so the test needs no toolchain: it is about the engine's
part and the part every language's script shares. test_gates_python.py, test_gates_go.py, test_gates_rust.py and
test_gates_typescript.py count the runs of real tests, one language each."""

import contextlib
import io
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import ENGINE
from test_every_failure import contract, failed_steps
from test_projects import CONFIG, ShopTest, events

# A stand-in for python-untested. It writes one line for each thing it does into $SHOP_LOG. With --tests it is the
# run of the tests with coverage on: it fails where $COVERED_FAILS is set or a Python file says BROKEN, and else
# prints a test runner's last line and keeps its report in $RAIL_KEPT. Without --tests it prints the kept report, or
# runs the tests itself: the command $RAIL_TESTS names where there is one, and they fail there, with the exit code
# of failed tests, where $OWN_FAILS is set. Its one finding is the second line of api.py.
SENSOR = '''import glob
import os
import sys

FINDING = "api.py:2: no test ran this line"


def say(text):
    with open(os.environ["SHOP_LOG"], "a") as f:
        f.write("sensor: " + text + "\\n")


kept = os.path.join(os.environ.get("RAIL_KEPT") or "none", "stand-in.txt")
if "--tests" in sys.argv:
    say("the tests, with coverage on, kept in " + os.path.dirname(kept))
    broken = any("BROKEN" in open(path).read() for path in glob.glob("*.py"))
    if broken or os.environ.get("COVERED_FAILS"):
        print("1 failed in 0.01s")
        sys.exit(1)
    with open(kept, "w") as f:
        f.write(FINDING + "\\n")
    print("3 passed in 0.01s")
    sys.exit(0)
if os.path.isfile(kept):
    say("the kept report")
    sys.stdout.write(open(kept).read())
else:
    own = os.environ.get("RAIL_TESTS")
    say("the tests, on its own" + (", as " + own if own else ""))
    if os.environ.get("OWN_FAILS"):
        print("They ran as: " + (own or "pytest") + "\\n1 failed in 0.01s", file=sys.stderr)
        sys.exit(3)
    print(FINDING)
sys.exit(1)
'''
ONLY = 'sensors_off = ["[!p]*", "python-[!u]*", "python-und*"]\n'  # every sensor but python-untested
TESTS = "uv api: run pytest -q"  # the project's own test command, as the stand-in for uv writes it down


class StandIn(ShopTest):
    def claimed(self, entry=""):
        """The shop with the stand-in as the Python profile's untested-line sensor, and a ticket on `api`. `entry`:
        the lines of a [[projects]] entry for `api`."""
        p = self.shop(config=ONLY + CONFIG + (f'\n[[projects]]\nname = "api"\n{entry}' if entry else ""))
        sensor = os.path.join(self.tmp, "sensor.py")
        with open(sensor, "w") as f:
            f.write(SENSOR)
        profile = p.path(".rail", "engine", "profiles", "python", "profile.toml")
        with open(profile) as f:
            text = f.read()
        real = """command = 'python3 "$RAIL_ENGINE/sensors/untested_python.py"'"""
        self.assertEqual(text.count(real), 1)
        with open(profile, "w") as f:
            f.write(text.replace(real, f"command = 'python3 {sensor}'"))
        p.git("commit", "--quiet", "-am", "a stand-in for the sensor")
        nn = p.add(contract("Answer 201", ["api/**"], ["test -f README.md"]))["ticket"]
        p.rail("next", "--ticket", nn)
        self.calls()
        return p, nn, p.worktree(nn)


class OneRun(StandIn):
    def test_tests_that_pass_run_once_and_the_sensor_reports_from_that_run(self):
        p, nn, work = self.claimed()
        p.write("api/api.py", "def handle():\n    return 201\n", base=work)
        failed = p.rail("advance", nn, expect=3)
        called = [c for c in self.calls() if c.startswith("sensor: ") or c == TESTS]
        # The run with coverage on, and then its report: the project's own test command did not run.
        self.assertEqual([c.split(", kept in ")[0] for c in called],
                         ["sensor: the tests, with coverage on", "sensor: the kept report"])
        self.assertEqual(failed_steps(failed), [("sensors", "1 violations: python-untested")])
        self.assertIn("api/api.py:2: no test ran this line. Sensor python-untested", failed["action"]["brief"])
        # verify's `tests` part passed by that run, with the count the runner printed.
        (tests,) = [s for s in failed["steps"] if s["step"] == "verify:api" and s.get("detail") == "tests"]
        self.assertEqual((tests["result"], tests["tests"]), ("pass", {"ran": 3, "skipped": 0}))
        # The folder the report was kept in is one of this run of the checks, and is gone with it.
        folder = called[0].split(", kept in ")[1]
        self.assertIn("rail-kept-", folder)
        self.assertFalse(os.path.exists(folder))

    def test_tests_that_fail_are_decided_by_the_projects_own_command_and_are_not_run_a_third_time(self):
        p, nn, work = self.claimed()
        p.write("api/api.py", "def handle():\n    return 201\n# BROKEN\n", base=work)
        failed = p.rail("advance", nn, expect=3)
        called = [c.split(", kept in ")[0] for c in self.calls() if c.startswith("sensor: ") or c == TESTS]
        # With coverage on, then the project's own command. Its other run here is the base branch's, which tells a
        # red base from the change's failure; a ship ran it a third time on the change before, to tell a flake.
        self.assertEqual(called, ["sensor: the tests, with coverage on", TESTS, TESTS])
        self.assertEqual(failed_steps(failed), [("verify:api", "tests: exit 1")])
        self.assertIn("Ship of ticket 1 failed at 'verify:api'.\n$ uv run pytest -q\n", failed["action"]["brief"])
        self.assertEqual([s.get("detail") for s in failed["steps"] if s["step"] == "sensors"],
                         ["left out, since the tests failed: python-untested"])

    def test_tests_that_fail_only_with_coverage_on_pass_verify_and_the_sensor_runs_them_itself(self):
        p, nn, work = self.claimed()
        p.write("api/api.py", "def handle():\n    return 201\n", base=work)
        failed = p.rail("advance", nn, expect=3, env_extra={"COVERED_FAILS": "1"})
        called = [c.split(", kept in ")[0] for c in self.calls() if c.startswith("sensor: ") or c == TESTS]
        self.assertEqual(called, ["sensor: the tests, with coverage on", TESTS, "sensor: the tests, on its own"])
        self.assertEqual(failed_steps(failed), [("sensors", "1 violations: python-untested")])
        # The two runs were not the same command, so a failure and a pass are no flake.
        self.assertEqual(events(p, nn, "1-answer-201", "flake"), [])


UNIT = "uv api: run pytest -q unit"  # an entry's own verify, which leaves some of the project's tests out


class OwnVerify(StandIn):
    """A [[projects]] entry that replaces a project's verify: the sensor measures the tests that verify runs, which
    only the entry can name, and never the profile's own test command, which may run tests the project left out."""

    def shipped(self, entry, **env):
        p, nn, work = self.claimed(entry)
        p.write("api/api.py", "def handle():\n    return 201\n", base=work)
        answer = p.rail("advance", nn, expect=None, env_extra=env)
        return p, nn, answer, [c for c in self.calls() if c.startswith("sensor: ") or c == UNIT]

    def test_an_entry_that_names_no_tests_leaves_the_sensor_out_and_the_step_says_so(self):
        p, nn, answer, called = self.shipped('verify = "uv run pytest -q unit"\n')
        self.assertEqual(called, [UNIT])  # the entry's verify, and no run of the profile's tests by the sensor
        self.assertEqual(failed_steps(answer), [])
        self.assertEqual([(s["result"], s.get("detail")) for s in answer["steps"] if s["step"] == "sensors"],
                         [("pass", "left out, since the [[projects]] entry of api names no tests: python-untested")])
        # rail doctor says it of the project too, before any ship.
        (line,) = [s["detail"] for s in p.rail("doctor", expect=None)["steps"] if s["step"] == "project api"]
        self.assertIn("; tests: (none named, so the -untested sensor is left out: give the entry tests = the command"
                      " that runs the tests of its verify)", line)

    def test_an_entry_that_names_its_tests_has_the_sensor_run_that_command(self):
        p, nn, answer, called = self.shipped('verify = "uv run pytest -q unit"\ntests = "uv run pytest -q unit"\n')
        self.assertEqual(called, [UNIT, "sensor: the tests, on its own, as uv run pytest -q unit"])
        self.assertEqual(failed_steps(answer), [("sensors", "1 violations: python-untested")])

    def test_tests_that_fail_in_the_sensors_own_run_fail_the_step_as_an_attempt_and_the_brief_says_what_to_do(self):
        entry = 'verify = "uv run pytest -q unit"\ntests = "uv run pytest -q unit"\n'
        p, nn, answer, _ = self.shipped(entry, OWN_FAILS="1")
        self.assertEqual(failed_steps(answer), [("sensors", "python-untested: the tests failed with coverage on")])
        (step,) = [e for e in events(p, nn, "1-answer-201", "step") if e["step"] == "sensors"]
        # A failure that counts, where "could not run" spent no attempt and came back ship after ship.
        self.assertEqual((step["status"], step["result"], step.get("counted", True)), ("ran", "fail", True))
        brief = answer["action"]["brief"]
        self.assertIn("Ship of ticket 1 failed at 'sensors'.", brief)
        self.assertIn("They ran as: uv run pytest -q unit\n1 failed in 0.01s", brief)
        self.assertIn("The project's tests failed when this sensor ran them with coverage on", brief)
        self.assertIn("open a ticket for it with rail add, naming the test and what it printed", brief)
        self.assertNotIn("no attempt was counted", brief)
        # The same failure at the next ship is the second attempt of the retry budget: consult advises, and the
        # ticket does not go round again with the same brief.
        again = p.rail("advance", nn, expect=3, env_extra={"OWN_FAILS": "1"})
        self.assertEqual(again["steps"][-1]["step"], "consult", again["steps"])

    def test_tests_without_a_verify_of_the_entrys_own_are_refused(self):
        p = self.shop(config=CONFIG + '\n[[projects]]\nname = "api"\ntests = "uv run pytest -q unit"\n')
        refused = p.rail("status", expect=None)
        self.assertIn("projects[0].tests names the command that runs the tests of the entry's own verify",
                      json.dumps(refused))


class Shared(unittest.TestCase):
    """`untested.serve`, which each language's script ends with."""

    def setUp(self):
        sys.path.insert(0, os.path.join(ENGINE, "sensors"))
        import untested
        self.untested = untested
        self.kept = tempfile.mkdtemp(prefix="rail-kept-")
        self.calls = 0
        self.addCleanup(os.environ.pop, "RAIL_KEPT", None)
        os.environ["RAIL_KEPT"] = self.kept

    def serve(self, main, *argv):
        self.untested.SERVED.update(on=False, ran=None)
        out, err, old = io.StringIO(), io.StringIO(), sys.argv
        sys.argv = ["untested_x.py", *argv]
        try:
            with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
                code = self.untested.serve("x-untested", main)
        finally:
            sys.argv = old
        return code, out.getvalue(), err.getvalue()

    def measured(self, tests=0, code=1):
        def main():
            self.calls += 1
            self.untested.ran(tests, "2 passed\n" if tests == 0 else "1 failed\n")
            print("src/a.py:3: no test ran this line")
            print("a warning", file=sys.stderr)
            return code
        return main

    def test_with_tests_that_pass_it_prints_the_runners_output_and_keeps_the_report_for_the_sensors_own_run(self):
        self.assertEqual(self.serve(self.measured(), "--tests"), (0, "2 passed\n", ""))
        self.assertEqual(len(os.listdir(self.kept)), 1)
        # The sensor's own run prints what was kept, exits as the sensor would have, and runs nothing.
        self.assertEqual(self.serve(self.measured()), (1, "src/a.py:3: no test ran this line\n", "a warning\n"))
        self.assertEqual(self.calls, 1)

    def test_tests_that_fail_keep_nothing_and_the_sensor_measures_in_a_run_of_its_own(self):
        code, out, _ = self.serve(self.measured(tests=1, code=2), "--tests")
        self.assertEqual((code, out, os.listdir(self.kept)), (1, "1 failed\n", []))
        self.assertEqual(self.serve(self.measured())[0], 1)
        self.assertEqual(self.calls, 2)

    def test_a_script_that_ran_no_test_does_not_stand_for_the_projects_own_command(self):
        for main in (lambda: 0, lambda: None, lambda: sys.exit(127)):  # nothing to measure, not served, no tool
            code, out, _ = self.serve(main, "--tests")
            self.assertEqual((code == 0, out, os.listdir(self.kept)), (False, "", []))

    def test_a_report_is_kept_for_the_folder_the_script_ran_in(self):
        self.assertEqual(self.serve(self.measured(), "--tests")[0], 0)
        here = os.getcwd()
        os.chdir(self.kept)
        try:
            self.assertEqual(self.serve(self.measured())[0], 1)
        finally:
            os.chdir(here)
        self.assertEqual(self.calls, 2)  # another project's folder: its sensor ran its own tests


if __name__ == "__main__":
    unittest.main()
