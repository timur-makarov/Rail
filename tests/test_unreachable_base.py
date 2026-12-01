"""A base the checks cannot reach: an unknown ref, or a shallow clone without the base branch's commits. Every check
compares the change with the base, and one handed a base it cannot read may check nothing and pass: gitleaks 8.30.1
then scans no commit and exits 0. Such a check ends with 125, which the engine reads as could not run, and `rail ci`
fetches the base before any check (rail docs retries, rail docs github)."""

import json
import os
import re
import shutil
import subprocess
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG, ENGINE, RailTest, ticket

STRICT = os.environ.get("RAIL_LANGUAGES") == "1"  # tests/run.py --languages: a missing tool fails, not skips
with open(os.path.join(ENGINE, "profiles", "common", "profile.toml"), "rb") as f:
    SECRETS = tomllib.load(f)["secrets"]["run"]
# A GitHub token as gitleaks' github-pat rule finds it: ghp_ and 36 letters and digits.
TOKEN = "ghp_" + "aZ3kQ9mW2xR7tY5uP1oL8nB4vC6dF0gH2jK4"
WITH_SECRETS = CONFIG.replace('verify = "python3 -m py_compile src/calc.py"', f"verify = {json.dumps(SECRETS)}")
NO_COMMIT = "share no commit in this clone"


def sh(command, cwd, base):
    """A command as the engine runs one: bash -o pipefail, with RAIL_BASE set. Returns (exit code, output)."""
    env = dict(os.environ, RAIL_BASE=base)
    done = subprocess.run(["bash", "-o", "pipefail", "-c", command], cwd=cwd, capture_output=True, text=True, env=env)
    return done.returncode, done.stdout + done.stderr


def git(cwd, *args):
    return subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True).stdout.strip()


def gitleaks_here(test):
    """gitleaks on this machine, or the test is skipped (failed under tests/run.py --languages)."""
    if not shutil.which("gitleaks"):
        said = "gitleaks is not on this machine"
        test.fail(said) if STRICT else test.skipTest(said)


def checkout_like_actions(origin, sha, where):
    """What actions/checkout does with fetch-depth 1 for a pull request's head: one commit, and nothing of main."""
    os.makedirs(where)
    for args in (["init", "--quiet"], ["remote", "add", "origin", "file://" + origin],
                 ["fetch", "--quiet", "--no-tags", "--depth=1", "origin", sha], ["checkout", "--quiet", "--detach", sha]):
        git(where, *args)
    return where


class SecretScan(RailTest):
    """The secret scan rail init writes into [commands] verify, run as the engine runs it."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "--quiet", "-b", "main")
        with open(os.path.join(self.repo, "a.py"), "w") as f:
            f.write("x = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "--quiet", "-m", "start")
        git(self.repo, "checkout", "--quiet", "-b", "feature")
        with open(os.path.join(self.repo, "cfg.py"), "w") as f:
            f.write(f'token = "{TOKEN}"\n')
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "--quiet", "-m", "add the settings")

    def test_a_base_the_clone_lacks_ends_the_scan_with_125_and_never_a_pass(self):
        # gitleaks 8.30.1 scanned ~0 bytes and exited 0 in each of these, with the secret in the change's commit.
        for base in ("nosuchref", ""):
            code, output = sh(SECRETS, self.repo, base)
            self.assertEqual(code, 125, output)
            self.assertIn(NO_COMMIT, output)
        # A CI runner's shallow clone: the base's tip is there, the history that joins it to the change is not.
        shallow = os.path.join(self.tmp, "shallow")
        git(self.tmp, "clone", "--quiet", "--depth", "1", "--no-single-branch", "--branch", "feature",
            "file://" + self.repo, shallow)
        self.assertTrue(git(shallow, "rev-parse", "--verify", "refs/remotes/origin/main"))
        code, output = sh(SECRETS, shallow, "refs/remotes/origin/main")
        self.assertEqual(code, 125, output)
        # And one that fetched the pull request's head alone, as actions/checkout does.
        alone = checkout_like_actions(self.repo, git(self.repo, "rev-parse", "feature"), os.path.join(self.tmp, "ci"))
        for base in ("refs/remotes/origin/main", "refs/heads/main"):
            code, output = sh(SECRETS, alone, base)
            self.assertEqual(code, 125, output)

    def test_with_its_base_the_scan_finds_the_secret(self):
        gitleaks_here(self)
        code, output = sh(SECRETS, self.repo, "main")
        self.assertEqual(code, 1, output)
        self.assertIn("Finding:", output)
        self.assertIn("cfg.py", output)
        self.assertNotIn(TOKEN, output)  # --redact
        self.assertEqual(sh(SECRETS, self.repo, "HEAD")[0], 0)  # no commit of its own: nothing to find


class RailCi(RailTest):
    """`rail ci` in a clone it did not make: it fetches the base before any check, or checks nothing and says so."""

    def pull_request(self, config=CONFIG, secret=False):
        p = self.fixture(config=config)
        p.git("checkout", "--quiet", "-b", "feature")
        if secret:
            p.write("src/cfg.py", f'token = "{TOKEN}"\n')
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n")
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "a person's change")
        p.git("checkout", "--quiet", "main")
        return p, checkout_like_actions(p.root, p.git("rev-parse", "feature").strip(), os.path.join(self.tmp, "ci"))

    def test_a_shallow_clone_fetches_the_base_and_the_checks_read_the_change(self):
        p, ci = self.pull_request()
        done = p.rail("ci", cwd=ci, env_extra={"RAIL_BRANCH": "feature"})
        self.assertEqual(done["reason"]["code"], "CI_NO_TICKET")
        self.assertEqual([(s["step"], s["result"], s.get("detail")) for s in done["steps"]],
                         [("base", "pass", "fetched main and the history this shallow clone lacked"),
                          ("verify", "pass", "exit 0")])
        self.assertEqual(git(ci, "rev-parse", "--is-shallow-repository"), "false")
        # A clone that has the base fetches nothing and records no such step.
        full = os.path.join(self.tmp, "full")
        git(self.tmp, "clone", "--quiet", "--branch", "feature", p.root, full)
        self.assertEqual([s["step"] for s in p.rail("ci", cwd=full, env_extra={"RAIL_BRANCH": "feature"})["steps"]],
                         ["verify"])

    def test_a_shallow_clone_catches_the_secret_its_change_adds(self):
        gitleaks_here(self)
        p, ci = self.pull_request(config=WITH_SECRETS, secret=True)
        failed = p.rail("ci", cwd=ci, env_extra={"RAIL_BRANCH": "feature"}, expect=3)
        self.assertEqual([(s["step"], s["result"], s.get("detail")) for s in failed["steps"]],
                         [("base", "pass", "fetched main and the history this shallow clone lacked"),
                          ("verify", "fail", "exit 1")])
        self.assertIn("src/cfg.py", failed["action"]["brief"])
        self.assertNotIn(TOKEN, failed["action"]["brief"])

    def test_a_base_it_cannot_fetch_could_not_run_and_no_check_runs(self):
        p, ci = self.pull_request(config=WITH_SECRETS, secret=True)
        git(ci, "remote", "set-url", "origin", "file://" + os.path.join(self.tmp, "gone"))
        failed = p.rail("ci", cwd=ci, env_extra={"RAIL_BRANCH": "feature"}, expect=3)
        self.assertEqual(failed["reason"]["code"], "CI_FAIL")
        lacks = "main and the change share no commit in this clone, which is shallow, and fetching them from origin failed"
        self.assertEqual([(s["step"], s["status"], s["result"], s["detail"]) for s in failed["steps"]],
                         [("base", "could_not_run", "fail", f"could not run ({lacks})")])
        self.assertEqual(failed["action"]["brief"],
                         f"Could not run 'base':\nEvery check compares the change with main, and {lacks}. Nothing was"
                         " checked: compared with nothing the change touches no file, and a secret scan reads no"
                         " commit. Check out the whole history (fetch-depth: 0 on actions/checkout, as"
                         " .github/workflows/rail.yml has it) and let the runner fetch from the remote.")


class CannotCheck(RailTest):
    """Exit 125: a check that started, found it cannot check anything here, and said why. Nothing was checked."""

    SAYS = 'echo "the base is not in this clone"; exit 125'

    def test_a_verify_that_says_it_cannot_run_costs_no_attempt_and_is_never_a_red_base(self):
        p = self.fixture(config=CONFIG.replace("python3 -m py_compile src/calc.py", self.SAYS.replace('"', '\\"')))
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        first = p.rail("advance", "1", expect=3)
        verify = [s for s in first["steps"] if s["step"] == "verify"][0]
        self.assertEqual((verify["status"], verify["result"], verify["detail"]),
                         ("could_not_run", "fail", "could not run (exit 125: the check says it cannot run here)"))
        brief = first["action"]["brief"]
        self.assertIn("Ship of ticket 1 could not run 'verify'.", brief)
        self.assertIn("the base is not in this clone", brief)  # the check's own words
        self.assertIn("the check started and said it cannot run on this machine", brief)
        self.assertNotIn("rail doctor", brief)  # nothing is missing to install
        self.assertEqual(p.rail("next", "--ticket", "1")["reason"]["code"], "STEP_FAILED")  # not RED_BASE
        self.assertIn("said it cannot run on this machine", p.rail("next", "--ticket", "1")["action"]["brief"])
        second = p.rail("advance", "1", expect=3)
        self.assertEqual((second["owner"], second["reason"]["code"]), ("person", "TOOL_DOWN"))
        self.assertEqual(second["action"]["brief"],
                         "Ticket 1 can't get past 'verify' on this machine: its command said 2 times in a row that it"
                         " cannot run here (could not run (exit 125: the check says it cannot run here)), so nothing"
                         " was checked and no attempt was counted. A person mends what its output names on this"
                         " machine, such as a clone that lacks the base branch's commits, then continues the ticket:"
                         " rail accept 1.")

    def test_a_sensor_that_says_it_cannot_run_could_not_run_and_did_not_crash(self):
        sensor = f"\n[[sensors]]\nid = \"says\"\npaths = [\"src/**\"]\ncommand = '{self.SAYS}'\n"
        p = self.fixture(config=CONFIG + sensor)
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        failed = p.rail("advance", "1", expect=3)
        last = failed["steps"][-1]
        self.assertEqual((last["step"], last["status"], last["detail"]),
                         ("sensors", "could_not_run", "says: could not run (exit 125: the check says it cannot run here)"))
        self.assertIn("said it cannot run on this machine", failed["action"]["brief"])
        self.assertNotIn("crashed", failed["action"]["brief"])


class Sensors(RailTest):
    """Rail's own sensors find the change's files from the base: with no base in reach they would find none."""

    def setUp(self):
        super().setUp()
        self.repo = os.path.join(self.tmp, "repo")
        os.makedirs(self.repo)
        git(self.repo, "init", "--quiet", "-b", "main")
        with open(os.path.join(self.repo, "a.py"), "w") as f:
            f.write("x = 1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "--quiet", "-m", "start")
        # One function over the complexity cap: the complexity sensor's violation.
        with open(os.path.join(self.repo, "b.py"), "w") as f:
            f.write("def tangled(x):\n" + "".join(f"    if x == {i}:\n        return {i}\n" for i in range(30))
                    + "    return -1\n")
        git(self.repo, "add", "-A")
        git(self.repo, "commit", "--quiet", "-m", "change")

    def files(self, base):
        """What every sensor that reads the change's files through sensors/common.py is handed: (exit, output)."""
        script = ("import sys; sys.path.insert(0, sys.argv[1]); import common;"
                  " print(' '.join(common.changed(common.base())))")
        done = subprocess.run([sys.executable, "-c", script, os.path.join(ENGINE, "sensors")], cwd=self.repo,
                              capture_output=True, text=True, env=dict(os.environ, RAIL_BASE=base))
        return done.returncode, done.stdout.strip()

    def test_the_files_of_the_change_come_from_its_base_or_the_sensor_ends_with_125(self):
        self.assertEqual(self.files("main~1"), (0, "b.py"))
        code, output = self.files("nosuchref")  # it used to be (0, ""): no file, so every sensor passed
        self.assertEqual(code, 125)
        self.assertIn(NO_COMMIT, output)

    def test_the_complexity_sensor_with_no_base_says_it_cannot_run(self):
        if not shutil.which("lizard"):
            said = "lizard is not on this machine"
            self.fail(said) if STRICT else self.skipTest(said)
        sensor = f'python3 "{os.path.join(ENGINE, "sensors", "complexity.py")}"'
        code, output = sh(sensor, self.repo, "main~1")
        self.assertEqual(code, 1, output)
        self.assertIn("b.py:1-62: function tangled", output)
        code, output = sh(sensor, self.repo, "nosuchref")  # it used to exit 0: no file, no violation
        self.assertEqual(code, 125, output)


class Coverage(RailTest):
    """The Check of the ticket that asks about folders inside no project: no file of the project changes."""

    def test_its_check_fails_when_the_base_is_out_of_reach(self):
        p = self.fixture(config=CONFIG.replace('paths = ["**"]', 'paths = ["src/**", "api/**"]'),
                         files={"infra/main.tf": "bucket {}\n"})
        self.assertEqual(p.rail("next")["reason"]["code"], "ASK_COVERAGE")
        wt = p.worktree("1")
        with open(os.path.join(wt, ".rail", "tickets", "1.md")) as f:
            check = re.search(r"- Check: `(.*)`", f.read()).group(1)
        self.assertEqual(sh(check, wt, "main")[0], 0)
        code, output = sh(check, wt, "nosuchref")  # `test -z "$(git diff ...)"` passed here: git printed nothing
        self.assertNotEqual(code, 0, output)
        p.write("src/extra.py", "x = 1\n", base=wt)
        git(wt, "add", "-A")
        git(wt, "commit", "--quiet", "-m", "a file of the project")
        self.assertEqual(sh(check, wt, "main")[0], 1)
