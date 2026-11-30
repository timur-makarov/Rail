"""A new dependency is looked up: when a change adds a dependency to a manifest, the step `dependencies` asks the
record of the registries whether it exists and when it was published (rail docs kinds). The record here is a
stand-in that answers as deps.dev does."""

import datetime
import http.server
import json
import os
import subprocess
import sys
import threading
import unittest
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "engine"))
from rail import newdeps
from railtest import FAKE, RailTest, ticket
from test_review import clean
from test_triage import events


def ago(days):
    day = datetime.datetime.now(datetime.timezone.utc) - datetime.timedelta(days=days)
    return day.strftime("%Y-%m-%dT%H:%M:%SZ")


# name: {version: (published days ago, licence)}
PACKAGES = {
    ("npm", "left-pad"): {"1.0.0": (4000, "WTFPL"), "1.3.0": (3000, "WTFPL")},
    ("npm", "@acme/fresh"): {"0.0.1": (2, "MIT")},
    ("pypi", "requests"): {"2.31.0": (900, "Apache-2.0"), "2.99.0": (1, "Apache-2.0")},
}


class Record(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        parts = [urllib.parse.unquote(x) for x in self.path.split("/")]
        # /v3/systems/SYSTEM/packages/NAME[/versions/VERSION]
        versions = PACKAGES.get((parts[3], parts[5])) if len(parts) > 5 else None
        if versions is None or (len(parts) > 7 and parts[7] not in versions):
            return self.answer(404, "package not found")
        if len(parts) > 7:
            days, licence = versions[parts[7]]
            return self.answer(200, {"publishedAt": ago(days), "licenses": [licence]})
        newest = sorted(versions)[-1]
        self.answer(200, {"versions": [{"versionKey": {"version": v}, "publishedAt": ago(days), "isDefault": v == newest}
                                       for v, (days, _) in versions.items()]})

    def answer(self, code, body):
        data = (json.dumps(body) if not isinstance(body, str) else body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *args):
        pass


class Readers(unittest.TestCase):
    def test_each_manifest_gives_its_registry_packages_and_leaves_out_what_is_local(self):
        self.assertEqual(newdeps._pyproject(
            '[project]\ndependencies=["requests>=2", "PyYAML==6.0.1", "local @ file:///x", "numpy[extra]; os_name==\\"nt\\""]\n'
            '[dependency-groups]\ndev=["pytest"]\n[tool.poetry.dependencies]\npython="^3.12"\nflask="^3"\n'
            'mine={path="../mine"}\n'), {"requests": None, "pyyaml": "6.0.1", "numpy": None, "pytest": None, "flask": None})
        self.assertEqual(newdeps._requirements("requests==2.32.3\n# c\n-r other.txt\nflask>=2\ngit+https://x/y\n./local\n"),
                         {"requests": "2.32.3", "flask": None})
        self.assertEqual(newdeps._package_json(
            '{"dependencies":{"left-pad":"1.3.0","a":"^1.0.0","b":"workspace:*","c":"npm:real-c@1.2.3","d":"github:x/y"},'
            '"devDependencies":{"@s/p":"~2","e":"file:../e"}}'), {"left-pad": "1.3.0", "a": None, "real-c": "1.2.3", "@s/p": None})
        self.assertEqual(newdeps._go_mod(
            "module x\n\ngo 1.24\n\nrequire github.com/a/b v1.2.3\nrequire (\n\tgithub.com/c/d v0.1.0 // indirect\n"
            "\tex.com/local v0.0.0\n)\nreplace ex.com/local => ../local\n"),
            {"github.com/a/b": "v1.2.3", "github.com/c/d": "v0.1.0"})
        self.assertEqual(newdeps._cargo(
            '[dependencies]\nserde = "1"\ntokio = { version = "=1.2.3" }\nmine = { path = "../mine" }\n'
            'ren = { package = "real", version = "1" }\n[target.\'cfg(unix)\'.dev-dependencies]\nlibc = "0.2"\n'),
            {"serde": None, "tokio": "1.2.3", "real": None, "libc": None})

    def test_each_lockfile_gives_the_version_of_a_registrys_package(self):
        self.assertEqual(newdeps._npm_lock("pnpm-lock.yaml", "importers:\n  .:\n    dependencies:\n      '@s/p':\n"
                                           "        specifier: ~2\n        version: 2.0.1(react@18)\n", "@s/p"), {"2.0.1"})
        self.assertEqual(newdeps._npm_lock("package-lock.json", '{"packages":{"node_modules/a":{"version":"1.2.3"}}}', "a"),
                         {"1.2.3"})
        self.assertEqual(newdeps._npm_lock("yarn.lock", '"a@^1.0.0":\n  version "1.2.3"\n\na@npm:^2:\n  version: 2.0.0\n', "a"),
                         {"1.2.3", "2.0.0"})
        self.assertEqual(newdeps._npm_lock("bun.lock", '"packages": {\n "a": ["a@1.2.3", "", {}, "sha512-x"],\n', "a"), {"1.2.3"})
        uv = ('[[package]]\nname = "pyyaml"\nversion = "6.0.1"\nsource = { registry = "https://pypi.org/simple" }\n'
              '[[package]]\nname = "mine"\nversion = "0.1"\nsource = { editable = "." }\n')
        self.assertEqual((newdeps._toml_lock("pypi", uv, "PyYAML"), newdeps._toml_lock("pypi", uv, "mine")), ({"6.0.1"}, set()))
        cargo = ('[[package]]\nname = "serde"\nversion = "1.0.200"\nsource = "registry+https://github.com/rust-lang/crates.io-index"\n'
                 '[[package]]\nname = "mine"\nversion = "0.1.0"\n')
        self.assertEqual((newdeps._toml_lock("cargo", cargo, "serde"), newdeps._toml_lock("cargo", cargo, "mine")),
                         ({"1.0.200"}, set()))


class NewDependencies(RailTest):
    def setUp(self):
        super().setUp()
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Record)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.shutdown)
        self.record = f"http://127.0.0.1:{self.server.server_address[1]}"

    def config(self, extra=""):
        # The manifests here are no project of a language profile: the lookup reads a manifest by its name alone.
        return (f'[init]\nother_manifests = ["package.json", "requirements.txt"]\n\n'
                f'[review]\ncommand = "python3 {FAKE}"\n\n[consult]\ncommand = "python3 {FAKE} --consult"\n\n'
                f'[dependencies]\nrecord = "{self.record}"\n{extra}')

    def project(self, manifest="package.json", text='{"name": "x", "dependencies": {}}\n', extra=""):
        p = self.fixture(config=self.config(extra), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", manifest: text})
        p.add(ticket(scope=("src/**", manifest, "*.lock", "*.yaml")))
        p.rail("next")
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=p.worktree("1"))
        return p

    def step(self, answer):
        return next((s for s in answer["steps"] if s["step"] == "dependencies"), None)

    def test_a_package_that_does_not_exist_fails_before_verify_and_a_real_one_passes_with_its_facts(self):
        p = self.project()
        p.write("package.json", '{"name": "x", "dependencies": {"left-padd": "^1.0.0"}}\n', base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual((self.step(failed)["result"], self.step(failed)["detail"]), ("fail", "1 of 1 refused"))
        self.assertIn("left-padd (package.json): the record has no package of that name on npm.", failed["action"]["brief"])
        self.assertEqual([s["status"] for s in failed["steps"] if s["step"] in ("verify", "checks")], ["not_run", "not_run"])
        # The next worker run is given the same failure, not the ticket's first brief.
        again = p.rail("next")
        self.assertEqual(again["reason"]["code"], "STEP_FAILED", again)
        self.assertIn("left-padd (package.json): the record has no package of that name on npm.", again["action"]["brief"])

        p.write("package.json", '{"name": "x", "dependencies": {"left-pad": "1.3.0"}}\n', base=p.worktree("1"))
        p.queue_reviews(clean())
        went = p.rail("advance", "1")
        self.assertEqual((self.step(went)["result"], self.step(went)["detail"]), ("pass", "1 new: left-pad 1.3.0"))
        (looked,) = [e for e in events(p, "step") if e["step"] == "dependencies" and e["result"] == "pass"][-1]["dependencies"]
        self.assertEqual((looked["name"], looked["version"], looked["licences"], looked["exists"]),
                         ("left-pad", "1.3.0", ["WTFPL"], True))
        # What passed is on the merge, under Risk, for the person who reads it.
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        risk = p.git("log", "-1", "--format=%B", "main").split("## Risk\n")[1].split("\n## ")[0]
        self.assertIn("New dependencies, as the public record of the registries has them:\n- left-pad 1.3.0 (npm;", risk)

    def test_a_version_or_a_package_younger_than_the_cooldown_fails_and_zero_days_lets_it_through(self):
        p = self.project("requirements.txt", "# none yet\n")
        p.write("requirements.txt", "requests==2.99.0\n", base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertIn("requests 2.99.0 (requirements.txt): this version was published on", failed["action"]["brief"])
        self.assertIn("less than 7 days ago. Pin an older version, or wait.", failed["action"]["brief"])
        p.write("requirements.txt", "requests==2.31.0\n", base=p.worktree("1"))
        p.queue_reviews(clean())
        self.assertEqual(self.step(p.rail("advance", "1"))["detail"], "1 new: requests 2.31.0")

        q = self.fixture("young", config=self.config(), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "package.json": '{"name": "x"}\n'})
        q.add(ticket(scope=("src/**", "package.json")))
        q.rail("next")
        q.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=q.worktree("1"))
        q.write("package.json", '{"name": "x", "devDependencies": {"@acme/fresh": "^0.0.1"}}\n', base=q.worktree("1"))
        failed = q.rail("advance", "1", expect=3)
        self.assertIn("@acme/fresh (package.json): the package was first published on", failed["action"]["brief"])

        z = self.fixture("zero", config=self.config("cooldown_days = 0\n"), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "package.json": '{"name": "x"}\n'})
        z.add(ticket(scope=("src/**", "package.json")))
        z.rail("next")
        z.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=z.worktree("1"))
        z.write("package.json", '{"name": "x", "devDependencies": {"@acme/fresh": "^0.0.1"}}\n', base=z.worktree("1"))
        z.queue_reviews(clean())
        self.assertEqual(self.step(z.rail("advance", "1"))["result"], "pass")

    def test_ci_looks_a_dependency_up_before_its_setup_installs_it_and_names_a_refused_one_once(self):
        mark = os.path.join(self.tmp, "setup-ran")
        env = {"MARK": mark}
        p = self.fixture(config=self.config() + '\n[commands]\nsetup = \'echo ran >> "${MARK:-/dev/null}"\'\n', files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "package.json": '{"name": "x", "dependencies": {}}\n'})
        p.add(ticket(scope=("src/**", "package.json")))
        p.rail("next")
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=p.worktree("1"))
        p.write("package.json", '{"name": "x", "dependencies": {"left-pad": "1.3.0", "@acme/fresh": "0.0.1"}}\n',
                base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        brief = failed["action"]["brief"]
        self.assertEqual(self.step(failed)["detail"], "1 of 2 refused")
        self.assertIsInstance(self.step(failed).get("duration_ms"), int)  # the lookup's time, as any step's
        self.assertEqual((brief.count("@acme/fresh"), brief.count("left-pad")), (1, 1), brief)  # each said once
        self.assertIn("The others:\n- left-pad 1.3.0", brief)

        p.write("package.json", '{"name": "x", "dependencies": {"left-pad": "1.3.0"}}\n', base=p.worktree("1"))
        p.queue_reviews(clean())
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")
        branch = p.git("for-each-ref", "--format=%(refname:short)", "refs/heads/1-*").strip()
        ci = os.path.join(self.tmp, "ci")
        subprocess.run(["git", "clone", "--quiet", p.root, ci], check=True)
        subprocess.run(["git", "checkout", "--quiet", "--detach", p.git("rev-parse", branch).strip()], cwd=ci, check=True)

        # The record no longer has the package (a name that was taken down): CI stops before setup, which is
        # what would install it on the runner.
        gone = PACKAGES.pop(("npm", "left-pad"))
        try:
            refused = p.rail("ci", cwd=ci, env_extra={"RAIL_BRANCH": branch, **env}, expect=None)
        finally:
            PACKAGES[("npm", "left-pad")] = gone
        self.assertEqual(refused["reason"]["code"], "CI_FAIL")
        self.assertTrue(refused["action"]["brief"].startswith("Failed at 'dependencies':"), refused["action"]["brief"])
        self.assertFalse(os.path.exists(mark))
        self.assertFalse([s for s in refused["steps"] if s["step"].startswith("setup")])

        passed = p.rail("ci", cwd=ci, env_extra={"RAIL_BRANCH": branch, **env})
        self.assertEqual(passed["reason"]["code"], "CI_PASS")
        names = [s["step"] for s in passed["steps"]]
        self.assertEqual(names.count("dependencies"), 1)
        self.assertLess(names.index("dependencies"), names.index("setup"))
        self.assertTrue(os.path.exists(mark))

    def test_a_package_the_lock_already_held_for_another_is_looked_up_at_the_version_it_holds(self):
        lock = '{"packages": {"node_modules/left-pad": {"version": "1.3.0"}}}\n'
        p = self.fixture(config=self.config(), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "package.json": '{"name": "x", "dependencies": {}}\n',
            "package-lock.json": lock})
        p.add(ticket(scope=("src/**", "package.json")))
        p.rail("next")
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=p.worktree("1"))
        # Declared with a range and no pin, and the lock is as it was: the version is the one the lock holds.
        p.write("package.json", '{"name": "x", "dependencies": {"left-pad": "^1.0.0"}}\n', base=p.worktree("1"))
        p.queue_reviews(clean())
        went = p.rail("advance", "1")
        self.assertEqual((self.step(went)["result"], self.step(went)["detail"]), ("pass", "1 new: left-pad 1.3.0"))

    def test_a_record_out_of_reach_is_could_not_run_and_costs_no_attempt(self):
        self.server.shutdown()
        self.server.server_close()
        p = self.project()
        p.write("package.json", '{"name": "x", "dependencies": {"left-pad": "1.3.0"}}\n', base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual((self.step(failed)["status"], self.step(failed)["detail"]),
                         ("could_not_run", "the record could not be reached"))
        (e,) = [e for e in events(p, "step") if e["step"] == "dependencies"]
        self.assertEqual(e.get("counted"), False)
        self.assertIn("Nothing was checked.", failed["action"]["brief"])
        # A second time in a row it is the tool that is down, and the ticket waits for a person (rail docs retries).
        self.assertEqual(p.rail("next")["reason"]["code"], "STEP_FAILED")
        self.assertEqual(p.rail("advance", "1", expect=3)["reason"]["code"], "TOOL_DOWN")
        self.assertEqual(p.rail("next")["reason"]["code"], "WAITING_PERSON")

    def test_a_member_of_the_workspace_named_by_its_package_name_is_not_looked_up(self):
        # npm, Yarn and Bun link a member that another member names with a plain version. The registry may hold a
        # stranger's package of that name, which is not what the change adds.
        p = self.fixture(config=self.config().replace('"package.json", ', ""), files={
            "package.json": '{"name": "shop", "private": true, "workspaces": ["packages/*"]}\n', "package-lock.json": "{}\n",
            "packages/core/package.json": '{"name": "left-pad", "version": "0.1.0"}\n'})
        p.git("checkout", "--quiet", "-b", "more")
        p.write("packages/report/package.json", '{"name": "shop-report", "version": "0.1.0", "dependencies":'
                                                ' {"left-pad": "0.1.0", "@acme/fresh": "0.0.1"}}\n')
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "a second member")
        from rail.project import Project
        self.assertEqual([(d["name"], d["manifest"]) for d in newdeps.added(Project(p.root), "more")],
                         [("@acme/fresh", "packages/report/package.json")])

    def test_no_new_name_a_private_name_a_local_one_and_the_switch_run_no_lookup(self):
        p = self.project(text='{"name": "x", "dependencies": {"left-pad": "1.0.0"}}\n', extra='private = ["@acme/*"]\n')
        p.write("package.json", '{"name": "x", "version": "2", "dependencies": {"left-pad": "1.3.0", "@acme/inner": "1.0.0",'
                                ' "sibling": "workspace:*"}}\n', base=p.worktree("1"))
        p.queue_reviews(clean())
        went = p.rail("advance", "1")
        self.assertEqual((went["state"], self.step(went)), ("merge-ready", None))

        off = self.fixture("off", config=self.config("lookup = false\n"), files={
            "src/calc.py": "def add(a, b):\n    return a - b\n", "package.json": '{"name": "x"}\n'})
        off.add(ticket(scope=("src/**", "package.json")))
        off.rail("next")
        off.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=off.worktree("1"))
        off.write("package.json", '{"name": "x", "dependencies": {"no-such-package-at-all": "1.0.0"}}\n', base=off.worktree("1"))
        off.queue_reviews(clean())
        went = off.rail("advance", "1")
        self.assertEqual((went["state"], self.step(went)), ("merge-ready", None))
