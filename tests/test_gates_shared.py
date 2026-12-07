"""Gates that are no one language's own, with the real tools (python3 tests/run.py --languages): Semgrep with a
rule this file writes, since Semgrep's own rules are in no repository, the code a change leaves dead in a
Python and a Go project, and a TypeScript import of a package nothing declares. Each plants a mistake in a ticket's worktree and asks `rail sensors`, which runs the
sensors the ship would and records nothing."""

import json
import os
import shutil
import subprocess
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import Fixture, RailTest  # noqa: E402
from test_languages import FRAMEWORK, HERE, STRICT, edit, have, read, stand_ins  # noqa: E402

RULE = """\
rules:
  - id: no-os-system
    languages: [python]
    severity: ERROR
    message: Start a program with subprocess.run and a list, not with os.system.
    pattern: os.system(...)
"""
LABELS_PY = '"""Labels for notes."""\n\n\ndef shout(text: str) -> str:\n    return _upper(text) + "!"\n\n\n' \
            "def _upper(text: str) -> str:\n    return text.upper()\n"
LABELS_GO = ('package notes\n\nimport "strings"\n\n// Shout is the text in capitals.\n'
             'func Shout(text string) string {\n\treturn upper(text) + "!"\n}\n\n'
             "func upper(text string) string {\n\treturn strings.ToUpper(text)\n}\n")
LABELS_GO_TEST = ('package notes\n\nimport "testing"\n\nfunc TestShout(t *testing.T) {\n'
                  '\tif Shout("a") != "A!" {\n\t\tt.Fatal("not shouted")\n\t}\n}\n')


class Gate(RailTest):
    def started(self, name, needs, scope, files=None):
        """A sample project with Rail set up and one ticket claimed. Returns (the project, the worktree)."""
        missing = [tool for tool in needs if not have(tool)]
        if missing:
            said = f"this gate needs {', '.join(missing)} on this machine"
            self.fail(said) if STRICT else self.skipTest(said)
        p = Fixture(os.path.join(self.tmp, name), tree=os.path.join(HERE, "projects", name), init=False)
        for path, text in (files or {}).items():
            p.write(path, text)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "start")
        p.rail("init")
        # What these gates plant has no test: the sensors that ask for one have their own gates, by language.
        text = stand_ins(read(p.path(".rail/config.toml"))).replace("\nsensors_off = []", '\nsensors_off = ["*-untested"]', 1)
        p.write(".rail/config.toml", text)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "set up Rail")
        scopes = ", ".join(f'"{s}"' for s in scope)
        p.add(f'+++\ntitle = "Change the labels"\ntier = "AUTO"\nscope_paths = [{scopes}]\n+++\n\n## Why\n'
              "The labels are wrong.\n\n## Done Contract\n- Check: `git diff --quiet main -- README.md`\n")
        self.assertEqual(p.rail("next")["reason"]["code"], "IMPLEMENT")
        return p, p.worktree("1")


class Semgrep(Gate):
    def test_a_rules_finding_on_an_added_line_fails_and_a_nosemgrep_comment_hides_nothing(self):
        rules = os.path.join(self.tmp, "rules")
        os.makedirs(os.path.join(rules, "python"))
        with open(os.path.join(rules, "python", "own.yaml"), "w") as f:
            f.write(RULE)
        env = {"RAIL_SEMGREP_RULES": rules}
        p, work = self.started("python", ("uv", "semgrep"), ("src/**",))
        self.assertEqual(p.rail("sensors", "1", env_extra=env)["steps"][-1].get("result", "pass"), "pass")
        edit(work, "src/notes/store.py", "",
             '\n\ndef show(path: str) -> int:\n    import os\n\n    return os.system("ls " + path)  # nosemgrep\n')
        found = p.rail("sensors", "1", expect=3, env_extra=env)
        brief = found["action"]["brief"]
        self.assertIn(": python.no-os-system: Start a program with subprocess.run and a list, not with os.system."
                      ". Sensor python-semgrep: Do what the rule's message asks.", brief)
        self.assertIn("src/notes/store.py:", brief)
        # The same call in a test file is no finding of this sensor: the security rules are not for tests. The
        # type checker, which reads test files, has its own word on the call.
        subprocess.run(["git", "checkout", "--quiet", "--", "."], cwd=work, check=True)
        edit(work, "tests/test_show.py", "",
             'import os\n\n\ndef test_the_folder_lists():\n    assert os.system("ls " + os.getcwd()) == 0\n')
        brief = p.rail("sensors", "1", expect=3, env_extra=env)["action"]["brief"]
        self.assertIn("tests/test_show.py:5: ", brief)
        self.assertNotIn("python-semgrep", brief)
        edit(work, "src/notes/store.py", "",
             '\n\ndef show(path: str) -> int:\n    import os\n\n    return os.system("ls " + path)  # nosemgrep\n')
        # With no rules to read, the sensor checks nothing and says nothing: a folder a person names is theirs.
        self.assertNotIn("python-semgrep", p.rail("sensors", "1", expect=None)["action"].get("brief", ""))

    def test_of_the_fetched_rules_only_those_of_a_security_folder_outside_audit_are_read(self):
        if not (have("git") and have("semgrep")):
            self.skipTest("needs git and semgrep")
        with open(os.path.join(FRAMEWORK, "engine", "tools.toml"), "rb") as f:
            commit = tomllib.load(f)["semgrep-rules"]["commit"]
        fetched = os.path.join(self.tmp, "tools", "share", "rail", "semgrep-rules", commit)
        # The same pattern under five paths: a rule's id is its path, so each finding says which file it came from.
        for path in ("python/lang/security/kept.yaml", "python/flask/security/kept-too.yaml",
                     "python/lang/security/audit/look.yaml", "python/lang/best-practice/taste.yaml",
                     "python/lang/security/use-defusedcsv.yaml", "python/lang/security/kept.test.yaml"):
            os.makedirs(os.path.dirname(os.path.join(fetched, path)), exist_ok=True)
            with open(os.path.join(fetched, path), "w") as f:
                f.write(RULE.replace("no-os-system", os.path.basename(path).split(".")[0]))
        # A rule whose own metadata calls it an audit rule is left out wherever it stands, in each of the shapes
        # the fetched rules write it in; one that names only `vuln` is kept.
        for name, subcategory in (("said", " audit"), ("bracketed", " [audit]"), ("listed", "\n      - audit"),
                                  ("second", "\n      - vuln\n      - 'audit'"), ("vuln", "\n      - vuln")):
            with open(os.path.join(fetched, "python", "lang", "security", f"{name}.yaml"), "w") as f:
                f.write(RULE.replace("no-os-system", name)
                        + f"    metadata:\n      category: security\n      subcategory:{subcategory}\n"
                        "      likelihood: LOW\n      confidence: LOW\n")
        with open(os.path.join(fetched, ".rail-fetched"), "w") as f:
            f.write("")
        folder = os.path.join(self.tmp, "repo")
        os.makedirs(folder)
        subprocess.run(["git", "init", "--quiet"], cwd=folder, check=True)
        # A sensor compares with a commit, so the folder has one: without it the scan says it can check nothing.
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", "commit", "--quiet",
                        "--allow-empty", "-m", "start"], cwd=folder, check=True)
        with open(os.path.join(folder, "run.py"), "w") as f:
            f.write('import os\n\nos.system("ls")\n')
        env = {k: v for k, v in os.environ.items() if k != "RAIL_SEMGREP_RULES"}
        env["RAIL_TOOLS_DIR"] = os.path.join(self.tmp, "tools")
        script = os.path.join(FRAMEWORK, "engine", "sensors", "semgrep_scan.py")
        done = subprocess.run([sys.executable, script, "python"], cwd=folder, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 1, done.stderr)
        self.assertEqual([line.split(": ")[1] for line in done.stdout.splitlines()],
                         ["python.flask.security.kept-too", "python.lang.security.kept", "python.lang.security.vuln"])
        # A project's own folder of rules is read whole, whatever its folders are called.
        done = subprocess.run([sys.executable, script, "python"], cwd=folder, capture_output=True, text=True,
                              env=dict(env, RAIL_SEMGREP_RULES=fetched))
        self.assertEqual(len(done.stdout.splitlines()), 10, done.stdout + done.stderr)

    def test_without_the_rules_nothing_is_checked_and_the_sensor_says_what_fetches_them(self):
        if not have("git"):
            self.skipTest("needs git")
        folder = os.path.join(self.tmp, "repo")
        os.makedirs(folder)
        subprocess.run(["git", "init", "--quiet"], cwd=folder, check=True)
        env = {k: v for k, v in os.environ.items() if k != "RAIL_SEMGREP_RULES"}
        env["RAIL_TOOLS_DIR"] = os.path.join(self.tmp, "tools")  # nothing was fetched into it
        done = subprocess.run([sys.executable, os.path.join(FRAMEWORK, "engine", "sensors", "semgrep_scan.py"), "python"],
                              cwd=folder, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 127)  # the exit of a tool that is missing: could not run
        self.assertIn("Semgrep's rules are not on this machine. `rail provision` fetches them", done.stderr)


class Dead(Gate):
    def test_python_code_a_change_leaves_with_nothing_referring_to_it_fails(self):
        p, work = self.started("python", ("uv", "vulture"), ("src/**",), {"src/notes/labels.py": LABELS_PY})
        # `shout` is referred to nowhere, and was not before the change either: old, so it fails nothing.
        self.assertEqual(p.rail("sensors", "1")["steps"][-1].get("result", "pass"), "pass")
        edit(work, "src/notes/labels.py", "return _upper(text)", "return text")
        edit(work, "src/notes/labels.py", "", "\n\ndef whisper(text: str) -> str:\n    return text.lower()\n")
        brief = p.rail("sensors", "1", expect=3)["action"]["brief"]
        # The last call of `_upper` went, on a line the change did not touch; `whisper` is new and nothing calls it.
        self.assertIn("src/notes/labels.py:8: nothing refers to the function '_upper'. Sensor python-dead", brief)
        self.assertIn("nothing refers to the function 'whisper'. Sensor python-dead", brief)
        self.assertNotIn("'shout'", brief)
        edit(work, "src/notes/labels.py", "\n\ndef _upper(text: str) -> str:\n    return text.upper()\n", "\n")
        edit(work, "src/notes/labels.py", "return text + ", "return whisper(text) + ")
        self.assertEqual(p.rail("sensors", "1")["steps"][-1].get("result", "pass"), "pass")

    def test_go_code_a_change_leaves_unreachable_fails(self):
        p, work = self.started("go", ("go", "deadcode"), ("internal/**",), {
            "internal/notes/labels.go": LABELS_GO, "internal/notes/labels_test.go": LABELS_GO_TEST})
        self.assertEqual(p.rail("sensors", "1")["steps"][-1].get("result", "pass"), "pass")
        edit(work, "internal/notes/labels.go", "return upper(text)", "return strings.ToUpper(text)")
        brief = p.rail("sensors", "1", expect=3)["action"]["brief"]
        self.assertIn("internal/notes/labels.go:10: unreachable func: upper. Sensor go-dead", brief)
        edit(work, "internal/notes/labels.go", "\nfunc upper(text string) string {\n\treturn strings.ToUpper(text)\n}\n", "")
        self.assertEqual(p.rail("sensors", "1")["steps"][-1].get("result", "pass"), "pass")


class Undeclared(Gate):
    def test_a_typescript_import_of_a_package_no_package_json_declares_fails_where_the_import_is(self):
        p, work = self.started("typescript", ("pnpm", "fallow"), ("src/**",))
        self.assertEqual(p.rail("sensors", "1")["steps"][-1].get("result", "pass"), "pass")
        edit(work, "src/notes.ts", "", '\nimport leftPad from "left-pad";\n\nexport const PADDED: string = leftPad("a", 3);\n')
        brief = p.rail("sensors", "1", expect=3)["action"]["brief"]
        self.assertIn(": package left-pad is imported and no package.json declares it (fallow unlisted-dependencies)."
                      " Sensor typescript-deps", brief)
        self.assertIn("src/notes.ts:", brief)


class PastCommits(RailTest):
    """tests/past_commits.py, the tool that takes a project's past commits as tickets: one run of it on a clone."""

    def test_a_commit_of_a_clone_is_judged_by_the_sensors_due_for_its_files(self):
        missing = [tool for tool in ("uv", "vulture") if not have(tool)]
        if missing:
            said = f"this run needs {', '.join(missing)} on this machine"
            self.fail(said) if STRICT else self.skipTest(said)
        clone = os.path.join(self.tmp, "clone")
        shutil.copytree(os.path.join(HERE, "projects", "python"), clone)

        def git(*args):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=clone, check=True,
                           capture_output=True)
        git("init", "--quiet", "-b", "main")
        git("add", "-A")
        git("commit", "--quiet", "-m", "start")
        edit(clone, "src/notes/store.py", "", "\n\ndef spare(text: str) -> str:\n    return text.lower()\n")
        git("commit", "--quiet", "-am", "add a function nothing calls")
        out = os.path.join(self.tmp, "report.json")
        tool = os.path.join(HERE, "past_commits.py")
        done = subprocess.run([sys.executable, tool, clone, "--commits", "2", "--only", "python-dead", "--out", out],
                              capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr[-3000:])
        with open(out) as f:
            (commit,) = json.load(f)["commits"]  # the first commit has no parent to compare with
        (found,) = commit["sensors"].values()
        self.assertEqual((found["id"], found["status"]), ("python-dead", "fail"), found)
        self.assertIn("nothing refers to the function 'spare'. Sensor python-dead", found["violations"][0])
