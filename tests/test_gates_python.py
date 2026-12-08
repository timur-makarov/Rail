"""The Python profile's gates, with the real tools: the sensors `python-lint` (ruff) and `python-types`
(basedpyright), each with Rail's settings and none of the project's, and the fix step's safe fixes. A sensor test
plants violations on lines a change adds and runs `rail sensors`; the fix step's test ships a change. A test is
skipped where a tool is missing, and fails there under `python3 tests/run.py --languages`."""

import glob
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import ENGINE, Fixture, RailTest  # noqa: E402
from test_languages import STRICT, have, read, stand_ins  # noqa: E402

sys.path.insert(0, os.path.join(ENGINE, "sensors"))
import ruff_check  # noqa: E402

TOOLS = ("uv", "ruff", "basedpyright")  # deptry is laid over the project's environment by uv

# A project that runs on Python 3.8, with ruff settings of its own: a style Rail's fixes must keep (one import a
# line), and E501 answered by a `noqa` comment.
PYPROJECT = """[project]
name = "shapes"
version = "0.1.0"
requires-python = ">=3.8"
dependencies = []

[tool.pytest.ini_options]
pythonpath = ["src"]
testpaths = ["tests"]

[tool.ruff]
line-length = 100

[tool.ruff.lint]
select = ["E", "F", "I", "UP"]

[tool.ruff.lint.isort]
force-single-line = true
"""
LOCK = """version = 1
revision = 3
requires-python = ">=3.8"

[[package]]
name = "shapes"
version = "0.1.0"
source = { virtual = "." }
"""
AREA = '''"""Areas of shapes."""


def square(side: int) -> int:
    """The area of a square."""
    return side * side
'''
TEST_AREA = """import unittest

from shapes.area import square


class AreaTest(unittest.TestCase):
    def test_a_square_of_three_is_nine(self) -> None:
        self.assertEqual(square(3), 9)
"""
FILES = {"pyproject.toml": PYPROJECT, "uv.lock": LOCK,
         ".gitignore": ".venv/\n__pycache__/\n.ruff_cache/\n.claude/worktrees/\n",
         "src/shapes/__init__.py": '"""Shapes."""\n', "src/shapes/area.py": AREA, "tests/test_area.py": TEST_AREA}

# One rule of each family of the report set ruff runs, by code, and the line that breaks it. The first entries
# are written as a module, in this order.
LINT = '''import datetime
import importlib
import logging
import os

LOG = logging.getLogger(__name__)


class Box:
    names: list = []


def load(name, seen=[]):
    seen.append(name)
    return importlib.import_module(name)


def run(text):
    try:
        return eval(text)  # noqa: S307
    except:
        return None


def number(text):
    try:
        return int(text)
    except Exception:
        LOG.error(f"not a number: {text}")
        return 0


def stamp():
    return datetime.datetime.now()


def pairs(a, b):
    return list(zip(a, b))


def first(items):
    return list(items)[0]


def size(items):
    return len(items)  # type: ignore
'''
FAMILIES = {  # code: what it stands for
    "F401": "pyflakes: an unused import",
    "B006": "bugbear: a mutable default",
    "TID251": "tidy imports: an import whose name is computed",
    "S307": "bandit: eval, with a `noqa` that hides nothing",
    "E722": "pycodestyle: a bare except",
    "BLE001": "blind except: `except Exception`",
    "G004": "logging: an f-string",
    "TRY400": "tryceratops: error() in an except",
    "DTZ005": "datetimez: now() with no time zone",
    "RUF015": "ruff: the first item of a whole list",
    "PGH003": "pygrep hooks: a blanket `type: ignore`",
}
LINT_CLEAN = '''import logging

LOG = logging.getLogger(__name__)


def number(text: str) -> int:
    try:
        return int(text)
    except ValueError:
        LOG.exception("not a number: %s", text)
        return 0
'''

# One rule of each family basedpyright reports, and a value from the project's environment used wrongly.
TYPES = '''import json
from http.server import BaseHTTPRequestHandler
from typing import override

from measure import scale


def parse(text: str) -> object:
    found = json.loads(text)
    return found


def double(value):
    return value * 2


def count(text: str) -> int:
    return len(text) + "1"  # type: ignore


class Quiet(BaseHTTPRequestHandler):
    def log_message(self, format: str, *args: object) -> None:
        pass


def doubled() -> int:
    int("3")
    return scale("2")


def width(text: str) -> int:
    return len(text.split())  # pyright: ignore[reportAny]



@override
def __str__() -> str:
    return "typed"
'''
TYPE_RULES = {  # rule: what it stands for
    "reportAny": "the `any` rules: a value of type Any",
    "reportMissingParameterType": "the unknown-type rules: a parameter with no annotation",
    "reportOperatorIssue": "a plain type error, with a `type: ignore` that hides nothing",
    "reportImplicitOverride": "an override that does not say so",
    "reportArgumentType": "a function of the project's environment called wrongly",
    "pyright-comment": "a `# pyright:` comment, which basedpyright can't be told to ignore",
    "reportAttributeAccessIssue": "a name the Python the project declares lacks: override is 3.12's",
}
TYPES_CLEAN = '''from measure import scale


def doubled(value: int) -> int:
    int("3")
    return scale(value) * 2
'''
MEASURE = "def scale(value: int) -> int:\n    return value * 10\n"


def found(brief, sensor):
    """{(path, the rule's code or name)} of a sensor's lines in a brief."""
    seen = set()
    for line in brief.splitlines():
        if f". Sensor {sensor}" not in line:
            continue
        m = re.match(r"^(\S+?):\d+(?:-\d+)?: (?:([A-Z]+[0-9]+) |.*\(([\w-]+)\)\. Sensor)", line)
        if m:
            seen.add((m.group(1), m.group(2) or m.group(3)))
    return seen


class Shapes(RailTest):
    """A project with Rail set up and a ticket claimed, for a gate to plant a change in."""

    def setUp(self):
        super().setUp()
        missing = [tool for tool in TOOLS if not have(tool)]
        if missing:
            said = f"the Python gates need {', '.join(missing)} on this machine"
            self.fail(said) if STRICT else self.skipTest(said)

    def claimed(self, files=None, scope=("src/**", "tests/**"), check="uv run pytest -q",
                off=("duplication", "complexity", "python-dead", "python-untested", "python-undeclared"), entry=""):
        """The project, set up for Rail with only the Python sensors on less those of `off`, and ticket 1 claimed:
        (fixture, worktree). The changes planted for the other sensors are code no test runs. `entry` is text for
        the end of the config, such as a [[projects]] entry."""
        source = os.path.join(self.tmp, "source")
        for path, text in {**FILES, **(files or {})}.items():
            os.makedirs(os.path.dirname(os.path.join(source, path)), exist_ok=True)
            with open(os.path.join(source, path), "w") as f:
                f.write(text)
        p = Fixture(os.path.join(self.tmp, "shapes"), tree=source, init=False)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "start")
        p.rail("init")
        text = stand_ins(read(p.path(".rail/config.toml")))
        text = text.replace("\nsensors_off = []", f"\nsensors_off = [{', '.join(f'{s!r}' for s in off)}]", 1)
        p.write(".rail/config.toml", text + entry)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "set up Rail")
        listed = ", ".join(f'"{s}"' for s in scope)
        p.add(f'+++\ntitle = "Shapes"\ntier = "AUTO"\nscope_paths = [{listed}]\n+++\n\n## Why\nShapes.\n\n'
              f"## Done Contract\n- Check: `{check}`\n")
        claimed = p.rail("next")
        self.assertEqual(claimed["reason"]["code"], "IMPLEMENT", claimed)
        return p, p.worktree("1")

    def sensors(self, p, expect):
        answer = p.rail("sensors", "1", expect=expect)
        return answer["action"]["brief"] if expect else ""


class Gates(Shapes):
    def test_lint_fails_a_rule_of_each_family_on_added_lines_and_a_noqa_hides_nothing(self):
        p, work = self.claimed()
        p.write("src/shapes/bad.py", LINT, base=work)
        # In a test file the security rules are off and the others are not.
        p.write("tests/test_bad.py", "import os\n\n\ndef test_eval() -> None:\n    assert eval('1') == 1\n", base=work)
        brief = self.sensors(p, 3)
        lint = found(brief, "python-lint")
        for code, what in FAMILIES.items():
            self.assertIn(("src/shapes/bad.py", code), lint, what)
        self.assertIn(("tests/test_bad.py", "F401"), lint)
        self.assertNotIn(("tests/test_bad.py", "S307"), lint)
        # Recorded only: a mutable class default (RUF012). For a project on 3.8, zip() has no `strict=` (B905).
        self.assertNotIn("RUF012", brief)
        self.assertNotIn("B905", brief)
        self.assertIn("Sensor python-lint: Change the code so that the rule no longer applies", brief)
        # The same change without them passes.
        os.remove(os.path.join(work, "tests/test_bad.py"))
        p.write("src/shapes/bad.py", LINT_CLEAN, base=work)
        self.sensors(p, 0)

    def test_a_file_level_noqa_hides_nothing_and_the_project_settings_loosen_nothing(self):
        p, work = self.claimed()
        p.write("pyproject.toml", PYPROJECT + '\n[tool.ruff.lint.per-file-ignores]\n"src/**" = ["S"]\n', base=work)
        p.write("ruff.toml", 'extend-exclude = ["src"]\n', base=work)
        p.write("src/shapes/calc.py", "# ruff: noqa\n\n\ndef run(text: str) -> object:\n    return eval(text)\n",
                base=work)
        self.assertIn(("src/shapes/calc.py", "S307"), found(self.sensors(p, 3), "python-lint"))

    def test_lint_runs_with_the_python_version_the_project_declares(self):
        p, work = self.claimed()
        p.write("pyproject.toml", PYPROJECT.replace(">=3.8", ">=3.10"), base=work)
        p.write("src/shapes/pairs.py", "def pairs(a: list[int], b: list[int]) -> object:\n    return list(zip(a, b))\n",
                base=work)
        self.assertIn(("src/shapes/pairs.py", "B905"), found(self.sensors(p, 3), "python-lint"))

    def test_types_fail_a_rule_of_each_family_on_added_lines_whatever_the_project_says(self):
        p, work = self.claimed()
        # The project's own settings turn the check off: they are not read.
        p.write("pyproject.toml", PYPROJECT + '\n[tool.basedpyright]\ntypeCheckingMode = "off"\nreportAny = false\n',
                base=work)
        # A package of the project's environment, which its setup made.
        [packages] = glob.glob(os.path.join(work, ".venv", "lib", "python*", "site-packages"))
        os.makedirs(os.path.join(packages, "measure"))
        with open(os.path.join(packages, "measure", "__init__.py"), "w") as f:
            f.write(MEASURE)
        p.write("src/shapes/typed.py", TYPES, base=work)
        p.write("src/shapes/loose.py", "# pyright: basic\n\n\ndef half(value):\n    return value / 2\n", base=work)
        brief = self.sensors(p, 3)
        types = found(brief, "python-types")
        for rule, what in TYPE_RULES.items():
            self.assertIn(("src/shapes/typed.py", rule), types, what)
        # The comment lowers the file to basedpyright's `basic` mode, which wants no annotation, so the comment
        # itself is the finding.
        self.assertIn(("src/shapes/loose.py", "pyright-comment"), types)
        self.assertNotIn("reportMissingImports", brief)  # the environment's package is found
        self.assertNotIn("reportUnusedCallResult", brief)  # a rule the set turns off
        self.assertIn("Sensor python-types: Make every type known", brief)
        # Nothing is written into the project: its settings go to a folder of their own.
        status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=work,
                                capture_output=True, text=True).stdout.split("\n")
        self.assertEqual(sorted(line[3:] for line in status if line),
                         ["pyproject.toml", "src/shapes/loose.py", "src/shapes/typed.py"])
        # The same change without them passes.
        os.remove(os.path.join(work, "src/shapes/loose.py"))
        p.write("src/shapes/typed.py", TYPES_CLEAN, base=work)
        self.sensors(p, 0)

    def test_an_import_of_a_package_the_project_does_not_declare_fails_in_its_code_and_not_in_a_test(self):
        others = ("duplication", "complexity", "python-dead", "python-untested", "python-lint", "python-types",
                  "python-semgrep")
        p, work = self.claimed(files={"src/shapes/old.py": '"""Old."""\n\nimport attr\n\nATTR = attr\n'}, off=others)
        p.write("src/shapes/old.py", '"""Old."""\n\nimport attr\n\nATTR = attr\nKEPT = 1\n', base=work)
        p.write("src/shapes/fetch.py", '"""Fetch."""\n\nimport json\n\nimport requests\n\nfrom shapes.area import square\n'
                                       "\nUSED = (json, requests, square)\n", base=work)
        p.write("tests/test_fetch.py", "import pytest\n\nUSED = pytest\n", base=work)
        brief = self.sensors(p, 3)
        self.assertIn("src/shapes/fetch.py:5: DEP001 'requests' imported but missing from the dependency definitions",
                      brief)
        # The old import, the project's own package, the standard library and a test file's import fail nothing.
        for text in ("'attr'", "'shapes'", "'json'", "'pytest'"):
            self.assertNotIn(text, brief)
        self.assertIn("Declare the package in the project's manifest with its package manager", brief)
        p.write("src/shapes/fetch.py", '"""Fetch."""\n\nimport json\n\nfrom shapes.area import square\n'
                                       "\nUSED = (json, square)\n", base=work)
        self.sensors(p, 0)

    def test_what_old_lines_hold_fails_nothing(self):
        p, work = self.claimed(files={"src/shapes/legacy.py": LINT, "src/shapes/old_types.py": TYPES.replace(
            "from measure import scale\n", "").replace('return scale("2")', "return 2")})
        p.write("src/shapes/legacy.py", LINT + "\n\ndef three() -> int:\n    return 3\n", base=work)
        p.write("src/shapes/area.py", AREA + '\n\ndef rectangle(width: int, height: int) -> int:\n    """The area of a'
                ' rectangle."""\n    return width * height\n', base=work)
        self.sensors(p, 0)

    def test_the_fix_step_commits_the_safe_fixes_for_the_projects_python_and_keeps_its_own_checks_passing(self):
        # The file has a `noqa` already: a change can't add one (the seed's rule no-new-suppressions).
        old = '''from typing import List
from typing import Optional

LONG = "{long}"  # noqa: E501


def first(items: List[int], default: Optional[int] = None) -> Optional[int]:
    for item in items:
        return item
    return default
'''.replace("{long}", "a" * 100)
        p, work = self.claimed(files={"src/shapes/lists.py": old})
        original = old + '''

def doubled(items: List[int]) -> List[int]:
    return list(x * 2 for x in items)


def name() -> str:
    """The name."""
    pass
    return str("shapes")
'''
        p.write("src/shapes/lists.py", original, base=work)
        p.queue_reviews({"summary": "Clean.", "findings": []})
        shipped = p.rail("advance", "1", expect=None)
        self.assertEqual(shipped["state"], "merge-ready", json.dumps(shipped, indent=1))
        [receipt] = [s for s in shipped["steps"] if s["step"] == "fix"]
        self.assertEqual(receipt["detail"], "changed and committed src/shapes/lists.py")
        fixed = p.git("show", "1-shapes:src/shapes/lists.py")
        # Safe fixes: a needless `pass` and a str() of a string are gone.
        self.assertEqual(fixed, original.replace("    pass\n", "").replace('str("shapes")', '"shapes"'))
        # Kept: the unsafe fix (a list of a generator), the project's import style, its `noqa`, and the typing
        # names a project on 3.8 needs.
        self.assertIn("list(x * 2 for x in items)", fixed)
        self.assertIn("# noqa: E501", fixed)
        self.assertIn("from typing import List\nfrom typing import Optional\n", fixed)
        verified = [s for s in shipped["steps"] if s["step"].startswith("verify")]
        self.assertTrue(verified and all(s["result"] == "pass" for s in verified), shipped["steps"])


# A module of the cases coverage alone would get wrong, and a test that runs some of it, part in a subprocess. Of its
# lines only those of `never`'s body are run by no test: the `pragma` hides nothing, and a statement over three
# lines is reported on each.
CASES = '''"""What a test runs, and what it can't."""

import typing as t
from typing import TYPE_CHECKING, Protocol

if TYPE_CHECKING:
    from collections.abc import Sequence
if t.TYPE_CHECKING:
    from collections.abc import Sized as _Sized


class Sized(Protocol):
    def size(self) -> int: ...


def total(items: "Sequence[int]") -> int:
    return sum(
        items
    )


def never(items: "Sequence[int]") -> int:  # pragma: no cover
    return len(
        items
    )


def run() -> int:
    return total([1, 2])


if __name__ == "__main__":
    print(run())
'''
TEST_CASES = '''import os
import subprocess
import sys
import unittest

from shapes.cases import total


class CasesTest(unittest.TestCase):
    def test_a_total(self) -> None:
        self.assertEqual(total([1, 2]), 3)

    def test_the_hash_seed_is_the_same_each_run(self) -> None:
        self.assertEqual(os.environ.get("PYTHONHASHSEED"), "0")

    def test_run_in_a_python_of_its_own(self) -> None:
        code = "from shapes.cases import run; raise SystemExit(run())"
        src = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "src")
        done = subprocess.run([sys.executable, "-c", code], env=dict(os.environ, PYTHONPATH=src))
        self.assertEqual(done.returncode, 3)
'''
# The project's own coverage settings, which would hide every line.
OWN_COVERAGE = """
[tool.coverage.run]
omit = ["src/*"]

[tool.coverage.report]
fail_under = 100
exclude_lines = ["return"]
"""
RECTANGLE = "\n\ndef rectangle(width: int, height: int) -> int:\n    return width * height\n"
TEST_RECTANGLE = "\n    def test_a_rectangle_of_two_by_three_is_six(self) -> None:\n        self.assertEqual(rectangle(2, 3), 6)\n"


# Writes one line for each run of the tests into the file RUNS names: whether coverage was on in that run, the
# arguments pytest was given, and the folder it ran in (`1` is the ticket's worktree).
COUNTED = '''"""Counts the runs of the tests."""

import os
import sys


def pytest_sessionstart(session: object) -> None:
    """One line for each run."""
    log = os.environ.get("RUNS")
    if log:
        how = "with coverage" if "coverage" in sys.modules else "plain"
        with open(log, "a") as f:
            f.write(" ".join([how, *sys.argv[1:], "in", os.path.basename(os.getcwd())]) + "\\n")
'''


COVERED, PLAIN = "with coverage -q -p no:cacheprovider in 1", "plain -q in 1"


def untested(brief):
    """[(path, line)] of the sensor `python-untested`'s lines in a brief."""
    return [(m.group(1), int(m.group(2))) for m in re.finditer(r"^(\S+?):(\d+): no test (?:ran this line|loads this"
                                                                 r" file)\. Sensor python-untested", brief, re.M)]


def untested_python_own(files):
    """Whether the sensor's script finds a coverage of the project's own in a folder with these files."""
    import tempfile
    sys.path.insert(0, os.path.join(ENGINE, "sensors"))
    import untested_python
    with tempfile.TemporaryDirectory() as folder:
        for name, text in files.items():
            with open(os.path.join(folder, name), "w") as f:
                f.write(text)
        subprocess.run(["git", "init", "--quiet"], cwd=folder, check=True)
        here = os.getcwd()
        os.chdir(folder)
        try:
            return untested_python.own_coverage()
        finally:
            os.chdir(here)


class Untested(Shapes):
    """`python-untested`: pytest under coverage, on the lines a change adds."""

    def claimed(self, files=None, **kw):
        return super().claimed(files, off=("duplication", "complexity", "python-dead", "python-lint", "python-types",
                                           "python-semgrep"), **kw)

    def test_an_added_line_no_test_runs_fails_and_passes_once_a_test_runs_it(self):
        p, work = self.claimed()
        p.write("src/shapes/area.py", AREA + RECTANGLE, base=work)
        brief = self.sensors(p, 3)
        # The `def` line ran when a test imported the module; the body did not.
        self.assertEqual(untested(brief), [("src/shapes/area.py", 10)])
        self.assertIn("src/shapes/area.py:10: no test ran this line. Sensor python-untested: Write a test that runs"
                      " the line. Delete a line nothing can reach; where it has to stay (a guard the compiler or the"
                      " linter asks for), keep it and say in a SENSOR comment why nothing reaches it.", brief)
        p.write("tests/test_area.py", TEST_AREA.replace("import square", "import rectangle, square") + TEST_RECTANGLE,
                base=work)
        self.sensors(p, 0)

    def test_one_run_of_the_tests_serves_verify_and_the_sensor_at_a_ship(self):
        p, work = self.claimed(files={"tests/conftest.py": COUNTED}, check="test -f src/shapes/area.py")
        runs = os.path.join(self.tmp, "runs")

        def ship(**expect):
            """(the answer, the runs of the tests in the ticket's worktree, the receipts of verify and the sensors).
            A run in another folder is the engine's look at the base branch, which is not counted here."""
            if os.path.exists(runs):
                os.unlink(runs)
            answer = p.rail("advance", "1", env_extra={"RUNS": runs}, **expect)
            return answer, [r for r in read(runs).splitlines() if r.endswith(" in 1")], {
                s.get("detail"): s for s in answer["steps"] if s["step"] in ("verify:root", "sensors")}

        # An added line no test runs: the tests ran once, with coverage on. verify's `tests` part passed by that
        # run, with its count of tests, and the sensor reports the line it reports when it runs the tests itself.
        p.write("src/shapes/area.py", AREA + RECTANGLE, base=work)
        failed, ran, steps = ship(expect=3)
        self.assertEqual(ran, [COVERED])
        self.assertEqual((steps["tests"]["result"], steps["tests"]["tests"]), ("pass", {"ran": 1, "skipped": 0}))
        self.assertEqual([(s["step"], s["detail"]) for s in failed["steps"] if s.get("result") == "fail"],
                         [("sensors", "1 violations: python-untested")])
        self.assertEqual(untested(failed["action"]["brief"]), [("src/shapes/area.py", 10)])
        self.assertEqual(untested(self.sensors(p, 3)), [("src/shapes/area.py", 10)])  # on its own: the same line

        # Tests that fail: the project's own command decides, and the brief shows what it printed. Rail does not
        # run it a third time to see whether it fails each time, and the sensor is left out.
        p.write("src/shapes/area.py", AREA.replace("side * side", "side + side") + RECTANGLE, base=work)
        failed, ran, steps = ship(expect=3)
        self.assertEqual(ran, [COVERED, PLAIN])
        self.assertEqual([(s["step"], s["detail"]) for s in failed["steps"] if s.get("result") == "fail"],
                         [("verify:root", "tests: exit 1")])
        self.assertIn("Ship of ticket 1 failed at 'verify:root'.\n$ uv run pytest -q\n", failed["action"]["brief"])
        self.assertEqual(steps["left out, since the tests failed: python-untested"]["result"], "pass")

        # A change whose lines the tests run: the ship passes on one run.
        p.write("src/shapes/area.py", AREA.replace("side * side", "side**2"), base=work)
        p.queue_reviews({"summary": "Clean.", "findings": []})
        shipped, ran, steps = ship()
        self.assertEqual((shipped["state"], ran), ("merge-ready", [COVERED]), shipped["steps"])
        self.assertEqual((steps["tests"]["result"], steps[None]["result"]), ("pass", "pass"))

    def test_a_change_the_sensor_does_not_measure_runs_the_projects_own_test_command(self):
        # A change to test files only: the sensor has nothing to measure, so verify's `tests` part is the project's
        # own command, as it is with the sensor off. (The runs after it are the ship's checks of a changed test
        # file: rail docs triage.)
        p, work = self.claimed(files={"tests/conftest.py": COUNTED}, check="test -f src/shapes/area.py")
        runs = os.path.join(self.tmp, "runs")
        p.write("tests/test_area.py", TEST_AREA + "\n    def test_a_square_of_two_is_four(self) -> None:\n"
                "        self.assertEqual(square(2), 4)\n", base=work)
        p.queue_reviews({"summary": "Clean.", "findings": []})
        shipped = p.rail("advance", "1", env_extra={"RUNS": runs})
        ran = read(runs).splitlines()
        self.assertEqual((shipped["state"], ran[0]), ("merge-ready", PLAIN), ran)
        self.assertEqual([r for r in ran if not r.startswith("plain -q in ")], [])
        (tests,) = [s for s in shipped["steps"] if s["step"] == "verify:root" and s.get("detail") == "tests"]
        self.assertEqual(tests["tests"], {"ran": 2, "skipped": 0})

    def test_a_project_whose_tests_start_a_coverage_of_their_own_keeps_its_own_test_run(self):
        # pytest-cov with a share the project asks for: the sensor switches pytest-cov off for its run, so that run
        # can't stand for the project's own command, which fails where the share is not met.
        self.assertTrue(untested_python_own({"pyproject.toml": "[tool.pytest.ini_options]\naddopts = '--cov=src'\n"}))
        self.assertTrue(untested_python_own({"pytest.ini": "[pytest]\naddopts = --cov --cov-fail-under=90\n"}))
        self.assertFalse(untested_python_own({"pyproject.toml": PYPROJECT}))

    def test_an_old_line_no_test_runs_fails_nothing(self):
        p, work = self.claimed(files={"src/shapes/area.py": AREA + RECTANGLE})
        p.write("src/shapes/area.py", AREA + RECTANGLE + "\n\ndef double(side: int) -> int:\n    return side * 2\n",
                base=work)
        p.write("tests/test_area.py", TEST_AREA.replace("import square", "import double, square")
                + "\n    def test_double(self) -> None:\n        self.assertEqual(double(2), 4)\n", base=work)
        self.sensors(p, 0)

    def test_a_new_file_no_test_imports_fails_on_each_line(self):
        p, work = self.claimed()
        p.write("src/shapes/volume.py", '"""Volumes."""\n\n\ndef cube(side: int) -> int:\n    return side**3\n',
                base=work)
        self.assertEqual(untested(self.sensors(p, 3)),
                         [("src/shapes/volume.py", 4), ("src/shapes/volume.py", 5)])

    def test_a_change_to_test_files_only_starts_nothing(self):
        p, work = self.claimed()
        # A failing test: had the sensor run the tests, it could not have run.
        p.write("tests/test_more.py", "def test_wrong() -> None:\n    assert 1 == 2\n", base=work)
        self.sensors(p, 0)

    def test_tests_that_fail_under_coverage_fail_the_step_and_the_brief_says_what_to_do(self):
        p, work = self.claimed()
        p.write("src/shapes/area.py", AREA.replace("side * side", "side + side") + RECTANGLE, base=work)
        answer = p.rail("sensors", "1", expect=3)
        [receipt] = answer["steps"]
        self.assertEqual((receipt["status"], receipt["result"], receipt["detail"]),
                         ("ran", "fail", "python-untested: the tests failed with coverage on"), answer)
        self.assertIn("The tests failed with coverage on, so nothing was measured. They ran as: uv run pytest -q\n",
                      answer["action"]["brief"])
        self.assertIn("test_a_square_of_three_is_nine", answer["action"]["brief"])
        self.assertIn("The project's tests failed when this sensor ran them with coverage on", answer["action"]["brief"])

    def test_a_project_with_a_verify_of_its_own_is_measured_by_the_tests_its_entry_names(self):
        # A test file that fails on every run stands for the end-to-end tests a project's own verify leaves out.
        far = "def test_the_far_end_answers() -> None:\n    raise AssertionError('no far end on this machine')\n"
        own = "uv run pytest -q tests/test_area.py"
        p, work = self.claimed(files={"tests/test_far.py": far},
                               entry=f'\n[[projects]]\nname = "root"\nverify = "{own}"\ntests = "{own}"\n')
        p.write("src/shapes/area.py", AREA + RECTANGLE, base=work)
        brief = self.sensors(p, 3)
        # The line no test runs is found, by a run that left the failing file out as the project's verify does.
        self.assertEqual(untested(brief), [("src/shapes/area.py", 10)])
        self.assertNotIn("test_the_far_end_answers", brief)
        p.write("tests/test_area.py", TEST_AREA.replace("import square", "import rectangle, square") + TEST_RECTANGLE,
                base=work)
        self.sensors(p, 0)
        # Coverage reached the tests through the run's environment: nothing of it stays in the project's own.
        import glob
        packages = glob.glob(os.path.join(work, ".venv", "lib", "python*", "site-packages"))
        self.assertTrue(packages)
        self.assertEqual([name for folder in packages for name in os.listdir(folder) if "cover" in name.lower()], [])

    def test_a_project_installed_as_a_copy_could_not_run_and_an_editable_one_is_measured(self):
        folder = os.path.join(self.tmp, "copied")
        files = {"pyproject.toml": '[project]\nname = "boxes"\nversion = "0.1.0"\nrequires-python = ">=3.10"\n\n'
                                   '[build-system]\nrequires = ["setuptools>=68"]\nbuild-backend = "setuptools.build_meta"\n',
                 "requirements.txt": "pytest\n", ".gitignore": ".venv/\n*.egg-info/\nbuild/\n",
                 "src/boxes/__init__.py": "", "src/boxes/area.py": AREA,
                 "tests/test_area.py": "from boxes.area import square\n\n\ndef test_square() -> None:\n"
                                       "    assert square(3) == 9\n"}
        for path, text in files.items():
            os.makedirs(os.path.dirname(os.path.join(folder, path)), exist_ok=True)
            with open(os.path.join(folder, path), "w") as f:
                f.write(text)
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
        for command in (["git", "init", "--quiet", "-b", "main"], ["git", "add", "-A"], [*git, "commit", "--quiet", "-m", "start"],
                        ["uv", "venv", "--quiet"], ["uv", "pip", "install", "--quiet", "-r", "requirements.txt", "."]):
            subprocess.run(command, cwd=folder, check=True, capture_output=True)
        with open(os.path.join(folder, "src/boxes/area.py"), "a") as f:
            f.write(RECTANGLE)
        script = os.path.join(ENGINE, "sensors", "untested_python.py")
        env = {k: v for k, v in os.environ.items() if k != "VIRTUAL_ENV"}
        env["RAIL_BASE"] = "main"
        ran = subprocess.run([sys.executable, script], cwd=folder, env=env, capture_output=True, text=True)
        self.assertEqual(ran.returncode, 2, ran.stdout + ran.stderr)
        self.assertIn("the tests import the project from a copy in its environment, not from this checkout"
                      " (src/boxes/area.py is loaded from ", ran.stderr)
        self.assertEqual(ran.stdout, "")  # where every line of the change would have been reported
        # The same project installed so that the environment points at the checkout: the one line no test runs.
        subprocess.run(["uv", "pip", "install", "--quiet", "-e", "."], cwd=folder, check=True, capture_output=True)
        ran = subprocess.run([sys.executable, script], cwd=folder, env=env, capture_output=True, text=True)
        self.assertEqual((ran.returncode, ran.stdout.splitlines()),
                         (1, ["src/boxes/area.py:10: no test ran this line"]), ran.stdout + ran.stderr)

    def test_what_coverage_alone_gets_wrong_and_the_projects_own_settings_hide_nothing(self):
        p, work = self.claimed(files={"pyproject.toml": PYPROJECT + OWN_COVERAGE})
        p.write("src/shapes/cases.py", CASES, base=work)
        p.write("tests/test_cases.py", TEST_CASES, base=work)
        # A tool's own settings, which the tool reads and no test imports.
        p.write("docs/conf.py", 'project = "shapes"\n', base=work)
        p.write("noxfile.py", "SESSIONS = ['tests']\n", base=work)
        self.assertEqual(untested(self.sensors(p, 3)), [("src/shapes/cases.py", n) for n in (23, 24, 25)])
        # Nothing is left in the project: coverage's data goes to a folder of its own.
        status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=work,
                                capture_output=True, text=True).stdout.split("\n")
        self.assertEqual(sorted(line[3:] for line in status if line),
                         ["docs/conf.py", "noxfile.py", "src/shapes/cases.py", "tests/test_cases.py"])


class Versions(unittest.TestCase):
    def test_the_lowest_python_a_project_declares(self):
        cases = {">=3.8": (3, 8), ">=3.8.1,<4": (3, 8), "^3.9": (3, 9), ">=3.10 <4.0": (3, 10), "3.11.*": (3, 11),
                 "~=3.12": (3, 12), "3.8 || 3.9": (3, 8), "<3.12": None, ">=3.9 || <3": None}
        for spec, lowest in cases.items():
            with self.subTest(spec):
                self.assertEqual(ruff_check.lowest(spec), lowest)


if __name__ == "__main__":
    unittest.main()
