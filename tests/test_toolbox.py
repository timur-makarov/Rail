"""The tools Rail's commands name get onto the machine by themselves (rail docs languages)."""

import hashlib
import io
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG, ENGINE, RailTest, engine, ticket

# The project's checks call a tool no machine has, and the list names where it comes from.
VERIFY = CONFIG.replace('verify = "python3 -m py_compile src/calc.py"',
                        'verify = "python3 -m py_compile src/calc.py && faketool check"')


def by_step(answer):
    return {s["step"]: s for s in answer["steps"]}


class Listed(RailTest):
    def listed(self, sha256=None, name="faketool"):
        """A list of one tool: a release archive on this disk, with the sha256 its publisher gives."""
        archive = os.path.join(self.tmp, "faketool-1.2.3-any.tar.gz")
        script = (f"#!/bin/sh\n[ \"$1\" = --version ] && echo 'faketool 1.2.3' && exit 0\n"
                  f"echo \"$@\" >> {self.tmp}/faketool.log\n").encode()
        with tarfile.open(archive, "w:gz") as tar:
            info = tarfile.TarInfo("faketool-1.2.3/faketool")
            info.size, info.mode = len(script), 0o755
            tar.addfile(info, io.BytesIO(script))
        with open(archive, "rb") as f:
            real = hashlib.sha256(f.read()).hexdigest()
        engine()
        from rail import toolbox
        path = os.path.join(self.tmp, "tools.toml")
        with open(path, "w") as f:
            f.write(f'[{name}]\nversion = "1.2.3"\nfile = "file://{self.tmp}/faketool-{{version}}-{{asset}}.tar.gz"\n'
                    f'member = "faketool-{{version}}/faketool"\n[{name}.assets]\n'
                    f'{toolbox.machine()} = ["any", "{sha256 or real}"]\n')
        self.where = os.path.join(self.tmp, "tools")
        return {"RAIL_TOOLS_FILE": path, "RAIL_TOOLS_DIR": self.where}

    def test_provision_installs_a_listed_tool_on_a_persons_own_machine_and_runs_no_line_of_the_project(self):
        log = os.path.join(self.tmp, "provisioned.log")
        p = self.fixture(config=VERIFY.replace("[commands]", f'[commands]\nprovision = "echo ran >> {log}"'))
        env = self.listed()
        missing = by_step(p.rail("doctor", env_extra=env, expect=None))["tools"]
        self.assertEqual(missing["result"], "fail")
        self.assertIn("not on this machine: faketool 1.2.3", missing["detail"])
        self.assertIn("rail provision does it now", missing["detail"])

        told = p.rail("provision", env_extra=env)
        self.assertEqual((told["owner"], told["reason"]["code"]), ("person", "PROVISION_LOCAL"))
        self.assertEqual(by_step(told)["tools"]["result"], "pass")
        self.assertIn("installed faketool 1.2.3 into", told["action"]["brief"])
        self.assertTrue(os.access(os.path.join(self.where, "bin", "faketool"), os.X_OK))
        self.assertFalse(os.path.exists(log))  # [commands] provision is root's, on a machine made for the work
        self.assertIn("echo ran", told["action"]["brief"])

        self.assertEqual(by_step(p.rail("doctor", env_extra=env, expect=None))["tools"]["result"], "pass")
        again = p.rail("provision", env_extra=env)
        self.assertEqual(again["steps"], [])
        self.assertIn("Every tool Rail lists", again["action"]["brief"])

    def test_doctor_names_a_tool_a_project_runs_from_its_own_dependencies_and_never_declared(self):
        manifest = '[project]\nname = "notes"\nversion = "0.1.0"\ndependencies = []\n'
        p = self.fixture(files={"pyproject.toml": manifest, "uv.lock": "version = 1\n", "notes.py": "X = 1\n"})
        # No pytest on PATH, as on a machine made for the work: the project has to bring its own.
        path = os.pathsep.join(d for d in os.environ["PATH"].split(os.pathsep)
                               if not os.path.exists(os.path.join(d, "pytest")))
        env = dict(self.listed(), PATH=path)
        told = by_step(p.rail("doctor", env_extra=env, expect=None))["project tools"]
        self.assertEqual(told["result"], "fail")
        self.assertIn("runs pytest from its own dependencies", told["detail"])
        self.assertIn("uv add --dev pytest", told["detail"])

        p.write("pyproject.toml", manifest + '\n[dependency-groups]\ndev = ["pytest>=8"]\n')
        self.assertNotIn("project tools", by_step(p.rail("doctor", env_extra=env, expect=None)))

    def test_an_archive_whose_sha256_is_not_the_lists_installs_nothing(self):
        p = self.fixture(config=VERIFY)
        env = self.listed(sha256="0" * 64)
        failed = p.rail("provision", env_extra=env, expect=3)
        self.assertEqual(failed["reason"]["code"], "PROVISION_FAILED")
        self.assertIn("the list expects " + "0" * 64, failed["action"]["brief"])
        self.assertFalse(os.path.exists(os.path.join(self.where, "bin", "faketool")))

    def test_a_claim_installs_what_the_checks_name_and_the_ship_runs_it(self):
        p = self.fixture(config=VERIFY)
        env = self.listed()
        p.add(ticket(), env_extra=env)
        claimed = p.rail("next", env_extra=env)
        self.assertEqual(claimed["reason"]["code"], "IMPLEMENT")
        self.assertIn("installed faketool 1.2.3", by_step(claimed)["tools"]["detail"])
        p.fix_calc("1")
        shipped = p.rail("advance", "1", env_extra=env)
        self.assertEqual(by_step(shipped)["verify"]["result"], "pass")
        self.assertNotIn("tools", by_step(shipped))  # nothing was missing by then
        with open(os.path.join(self.tmp, "faketool.log")) as f:
            self.assertEqual(f.read(), "check\n")  # the engine found it in the tools folder, which is not on PATH

    def own_copy(self, version):
        """A person's own faketool, in a folder of their PATH: it answers --version with `version` and logs its runs."""
        mine = os.path.join(self.tmp, "mine")
        os.makedirs(mine, exist_ok=True)
        path = os.path.join(mine, "faketool")
        with open(path, "w") as f:
            f.write(f"#!/bin/sh\n[ \"$1\" = --version ] && echo 'faketool {version}' && exit 0\n"
                    f"echo \"$@\" >> {self.tmp}/mine.log\n")
        os.chmod(path, 0o755)
        return mine

    def test_a_copy_of_another_version_on_path_is_installed_over_and_the_pinned_one_runs(self):
        p = self.fixture(config=VERIFY)
        env = self.listed()
        env["PATH"] = self.own_copy("1.2.4") + os.pathsep + os.environ["PATH"]
        p.add(ticket(), env_extra=env)
        claimed = p.rail("next", env_extra=env)
        self.assertIn("installed faketool 1.2.3", by_step(claimed)["tools"]["detail"])
        p.fix_calc("1")
        p.rail("advance", "1", env_extra=env)
        with open(os.path.join(self.tmp, "faketool.log")) as f:
            self.assertEqual(f.read(), "check\n")  # the pinned one, from the tools folder, first on PATH
        self.assertFalse(os.path.exists(os.path.join(self.tmp, "mine.log")))

    def test_a_copy_at_the_pinned_version_on_path_is_used_as_it_is(self):
        p = self.fixture(config=VERIFY)
        env = self.listed()
        env["PATH"] = self.own_copy("1.2.3") + os.pathsep + os.environ["PATH"]
        p.add(ticket(), env_extra=env)
        claimed = p.rail("next", env_extra=env)
        self.assertNotIn("tools", by_step(claimed))  # nothing to install
        self.assertFalse(os.path.exists(os.path.join(self.where, "bin", "faketool")))
        p.fix_calc("1")
        self.assertEqual(by_step(p.rail("advance", "1", env_extra=env))["verify"]["result"], "pass")
        with open(os.path.join(self.tmp, "mine.log")) as f:
            self.assertEqual(f.read(), "check\n")

    def test_a_package_manager_of_any_version_counts(self):
        env = self.listed()
        with open(env["RAIL_TOOLS_FILE"]) as f:
            text = f.read()
        with open(env["RAIL_TOOLS_FILE"], "w") as f:
            f.write(text.replace('version = "1.2.3"\n', 'version = "1.2.3"\nany_version = true\n', 1))
        mine = self.own_copy("9.9.9")
        saved = dict(os.environ)
        try:
            os.environ.update(env, PATH=mine + os.pathsep + os.environ["PATH"])
            from rail import toolbox
            toolbox.catalog.cache_clear()
            self.assertTrue(toolbox.present("faketool"))
            with open(env["RAIL_TOOLS_FILE"], "w") as f:
                f.write(text)
            toolbox.catalog.cache_clear()
            self.assertFalse(toolbox.present("faketool"))  # the same copy, once the entry pins its version
        finally:
            os.environ.clear()
            os.environ.update(saved)
            toolbox.catalog.cache_clear()

    def test_a_ship_installs_a_tool_that_is_missing_by_then(self):
        p = self.fixture(config=VERIFY)
        env = self.listed()
        p.add(ticket(), env_extra=env)
        p.rail("next", env_extra=env)
        os.remove(os.path.join(self.where, "bin", "faketool"))  # another machine takes the ticket up
        p.fix_calc("1")
        shipped = p.rail("advance", "1", env_extra=env)
        self.assertIn("installed faketool 1.2.3", by_step(shipped)["tools"]["detail"])
        self.assertEqual(by_step(shipped)["verify"]["result"], "pass")

    def test_a_runner_installs_the_tools_with_no_provision_line(self):
        p = self.fixture(config=VERIFY)
        env = {**self.listed(), "HOME": os.path.join(self.tmp, "runner-home"), "GITHUB_ACTIONS": "true",
               "RAIL_BRANCH": "a-persons-branch"}
        ci = p.rail("ci", env_extra=env)
        self.assertEqual([s["step"] for s in ci["steps"]][:2], ["tools", "verify"])
        self.assertEqual([s["result"] for s in ci["steps"]][:2], ["pass", "pass"])

    def test_a_tool_that_cannot_be_installed_shows_as_the_check_that_could_not_run(self):
        p = self.fixture(config=VERIFY)
        env = self.listed(sha256="0" * 64)
        p.add(ticket(), env_extra=env)
        claimed = p.rail("next", env_extra=env)
        self.assertEqual(by_step(claimed)["tools"]["status"], "unavailable")
        self.assertIn("the list expects", by_step(claimed)["tools"]["detail"])
        p.fix_calc("1")
        failed = p.rail("advance", "1", env_extra=env, expect=3)
        self.assertEqual(by_step(failed)["verify"]["status"], "could_not_run")
        self.assertIn("rail doctor says which tool or toolchain is missing", failed["action"]["brief"])


class Fetched(RailTest):
    """A repository of the list: files a tool reads, fetched at one commit into the tools folder."""

    def listed(self):
        self.source = os.path.join(self.tmp, "rules")
        os.makedirs(os.path.join(self.source, "python"))
        with open(os.path.join(self.source, "python", "one.yaml"), "w") as f:
            f.write("rules: []\n")
        git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.com"]
        subprocess.run(["git", "init", "--quiet", "-b", "main"], cwd=self.source, check=True)
        subprocess.run([*git, "add", "-A"], cwd=self.source, check=True)
        subprocess.run([*git, "commit", "--quiet", "-m", "rules"], cwd=self.source, check=True)
        self.commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.source, capture_output=True,
                                     text=True).stdout.strip()
        engine()
        from rail import toolbox
        self.toolbox = toolbox
        path = os.path.join(self.tmp, "tools.toml")
        with open(path, "w") as f:
            f.write(f'[rules]\ncommit = "{self.commit}"\ngit = "file://{self.source}"\nenv = "RAIL_TEST_RULES"\n'
                    f'[gone]\ncommit = "{"0" * 40}"\ngit = "file://{self.source}"\n')
        before = dict(os.environ)
        self.addCleanup(lambda: (os.environ.clear(), os.environ.update(before), toolbox.catalog.cache_clear()))
        os.environ.update(RAIL_TOOLS_FILE=path, RAIL_TOOLS_DIR=os.path.join(self.tmp, "tools"))
        os.environ.pop("RAIL_TEST_RULES", None)
        toolbox.catalog.cache_clear()

    def test_it_is_fetched_once_at_its_commit_with_no_history_and_a_folder_a_person_names_stands_in(self):
        self.listed()
        toolbox = self.toolbox
        self.assertFalse(toolbox.present("rules"))
        folder = os.path.join(self.tmp, "tools", "share", "rail", "rules", self.commit)
        self.assertEqual(toolbox.folder("rules"), folder)  # named after the commit: a new pin is a new folder
        self.assertEqual(toolbox.install("rules"), (True, ""))
        self.assertTrue(toolbox.present("rules"))
        self.assertEqual(sorted(os.listdir(folder)), [".rail-fetched", "python"])  # the files, and no .git
        self.assertEqual(toolbox.versioned(["rules"]), f"rules {self.commit[:12]}")
        # A commit the repository does not have: nothing is left behind that would read as fetched.
        ok, output = toolbox.install("gone")
        self.assertFalse(ok)
        self.assertIn("$ git fetch", output)
        self.assertFalse(toolbox.present("gone"))
        self.assertFalse(os.path.exists(toolbox.folder("gone")))
        # A person's own copy: the variable names it, and nothing is fetched.
        shutil.rmtree(folder)
        self.assertFalse(toolbox.present("rules"))
        os.environ["RAIL_TEST_RULES"] = self.source
        self.assertTrue(toolbox.present("rules"))
        self.assertEqual(toolbox.folder("rules"), self.source)


class TheList(unittest.TestCase):
    def setUp(self):
        engine()
        from rail import toolbox
        self.toolbox = toolbox
        toolbox.catalog.cache_clear()
        os.environ.pop("RAIL_TOOLS_FILE", None)

    def test_every_entry_has_one_way_in_and_a_release_for_each_kind_of_machine_it_names(self):
        for name, entry in self.toolbox.catalog().items():
            ways = [k for k in self.toolbox.KINDS if k in entry]
            self.assertEqual(len(ways), 1, name)
            if ways[0] == "git":
                self.assertRegex(entry["commit"], r"^[0-9a-f]{40}$", name)  # a branch would move under a ship
                self.assertTrue(entry["git"].startswith("https://"), name)
            elif ways[0] != "rustup":
                self.assertRegex(entry["version"], r"^\d+\.\d+(\.\d+)?$", name)
            if ways[0] == "file":
                self.assertIn("linux-x86_64", entry["assets"], name)
                for asset, digest in entry["assets"].values():
                    self.assertRegex(digest, r"^[0-9a-f]{64}$", name)
                    self.assertTrue(entry["file"].startswith("https://"), name)

    def test_every_tool_a_profiles_commands_name_is_listed_a_toolchains_or_the_projects_own(self):
        import tomllib
        own = set(self.toolbox.OWN)  # a project's own dependencies, run through its package manager
        chains = set(self.toolbox.TOOLCHAIN_OF) | {"poetry", "yarn", "bun"}
        profiles = os.path.join(ENGINE, "profiles")
        for folder in sorted(os.listdir(profiles)):
            with open(os.path.join(profiles, folder, "profile.toml"), "rb") as f:
                profile = tomllib.load(f)
            parts = [profile["secrets"]] if "secrets" in profile else []
            for manager in profile.get("managers", []):
                parts += manager["verify"]
                self.assertIn(manager["name"], set(self.toolbox.catalog()) | chains, folder)
            for part in parts:
                self.assertIn(part["tool"], set(self.toolbox.catalog()) | chains | own, f"{folder}: {part['run']}")

    def test_the_install_lines(self):
        os.environ["RAIL_TOOLS_DIR"] = "/t"
        try:
            self.assertEqual(self.toolbox.line("ruff"), "UV_TOOL_DIR=/t/share/uv/tools UV_TOOL_BIN_DIR=/t/bin uv tool"
                                                        " install --force ruff==0.17.6")
            self.assertEqual(self.toolbox.line("pnpm"), "npm install -g --prefix /t pnpm@10.28.0")
            self.assertEqual(self.toolbox.line("govulncheck"),
                             "GOBIN=/t/bin go install golang.org/x/vuln/cmd/govulncheck@v1.10.0")
            self.assertEqual(self.toolbox.line("cargo-clippy"), "rustup component add clippy")
        finally:
            del os.environ["RAIL_TOOLS_DIR"]


@unittest.skipUnless(os.environ.get("RAIL_LANGUAGES"), "installs every listed tool for real: tests/run.py --languages")
class Real(unittest.TestCase):
    def test_every_listed_tool_installs_into_an_empty_folder_and_starts(self):
        engine()
        from rail import toolbox
        toolbox.catalog.cache_clear()
        keep = [os.path.dirname(found) for found in map(shutil.which, (
            "python3", "node", "npm", "go", "cargo", "rustup", "curl", "bash", "git", "tar")) if found]
        before = dict(os.environ)
        with tempfile.TemporaryDirectory() as tmp:
            os.environ.update(RAIL_TOOLS_DIR=tmp, PATH=os.pathsep.join(dict.fromkeys(keep + ["/usr/bin", "/bin"])))
            os.environ.pop("RAIL_TOOLS_FILE", None)
            try:
                names = sorted(toolbox.catalog(), key=lambda n: (toolbox.VIA[toolbox.kind(n)] in toolbox.catalog(), n))
                for name in names:
                    ok, output = toolbox.install(name, 600)
                    self.assertTrue(ok, f"{name}: {output}")
                    if toolbox.kind(name) == "git":
                        self.assertTrue(os.listdir(toolbox.folder(name)), name)
                    elif toolbox.kind(name) != "rustup":
                        program = os.path.join(tmp, "bin", {"oxlint-tsgolint": "tsgolint"}.get(name, name))
                        flag = {"gitleaks": "version", "govulncheck": "-version", "deadcode": "-h",
                                "oxlint-tsgolint": "-h"}.get(name, "--version")
                        ran = subprocess.run([program, flag], capture_output=True, text=True)
                        self.assertEqual(ran.returncode, 0, f"{name}: {ran.stdout}{ran.stderr}")
            finally:
                os.environ.clear()
                os.environ.update(before)


if __name__ == "__main__":
    unittest.main()
