"""Gates that are no one language's own, with the real tools (python3 tests/run.py --languages): Semgrep with a
rule this file writes, since Semgrep's own rules are in no repository, and the code a change leaves dead in a
Python and a Go project. Each plants a mistake in a ticket's worktree and asks `rail sensors`, which runs the
sensors the ship would and records nothing."""

import os
import subprocess
import sys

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
        p.write(".rail/config.toml", stand_ins(read(p.path(".rail/config.toml"))))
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
        # With no rules to read, the sensor checks nothing and says nothing: a folder a person names is theirs.
        self.assertNotIn("python-semgrep", p.rail("sensors", "1", expect=None)["action"].get("brief", ""))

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
