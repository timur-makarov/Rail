"""The TypeScript profile's sensors and its fix step, with the real tools: oxlint with tsgolint (typescript-lint),
the project's tsc with the stricter options (typescript-types), fallow (typescript-deps), and oxlint's safe fixes
before oxfmt. Each test plants code in a small project and runs `rail sensors`, or ships it for the fix step. A test
skips where a tool is missing, and `python3 tests/run.py --languages` fails there instead."""

import json
import os
import shutil
import stat
import subprocess
import tempfile
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import ENGINE, FAKE, RailTest, ticket  # noqa: E402

STRICT = os.environ.get("RAIL_LANGUAGES") == "1"
TOOLS = ("node", "pnpm", "tsc", "oxlint", "tsgolint", "oxfmt", "fallow")
SENSORS = os.path.join(ENGINE, "sensors")

# typescript-untested runs the project's tests; it is off but in its own class, whose changes are planted for it.
CONFIG = f"""sensors_off = ["duplication", "complexity", "typescript-untested"]

[commands]
verify = ""
timeout_secs = 120

[review]
command = "python3 {FAKE}"

[consult]
command = "python3 {FAKE} --consult"
"""

TSCONFIG = {"compilerOptions": {
    "target": "ES2023", "module": "NodeNext", "moduleResolution": "NodeNext", "lib": ["ES2023"], "types": [],
    "strict": True, "noEmit": True, "allowImportingTsExtensions": True, "erasableSyntaxOnly": True,
    "verbatimModuleSyntax": True}, "include": ["src"]}

# A project with old code in it: in legacy.ts, an `==`, an index read with no check, and an export nobody imports.
# Each would fail a change that wrote it; the change does not, so none of them fails anything.
TREE = {
    ".gitignore": "node_modules/\n.claude/worktrees/\n",
    "ARCHITECTURE.md": "# Architecture\n\n## Areas\n| Area | Paths | Holds |\n|---|---|---|\n| shapes | src/** | the"
                       " shapes |\n| tests | test/** | the tests |\n",
    "package.json": json.dumps({"name": "shapes", "version": "0.1.0", "private": True, "type": "module",
                                "exports": "./src/main.ts", "scripts": {
                                    "report": "node scripts/report.ts", "test": 'node --test "test/**/*.test.ts"'},
                                "engines": {"node": ">=22.18"}}, indent=2) + "\n",
    "pnpm-lock.yaml": "lockfileVersion: '9.0'\n\nsettings:\n  autoInstallPeers: true\n  excludeLinksFromLockfile: false"
                      "\n\nimporters:\n\n  .: {}\n",
    "tsconfig.json": json.dumps(TSCONFIG, indent=2) + "\n",
    "src/shapes.ts": "export function area(width: number, height: number): number {\n  return width * height;\n}\n\n"
                     "export function perimeter(width: number, height: number): number {\n"
                     "  return 2 * (width + height);\n}\n",
    "src/legacy.ts": "export function same(a: number, b: number): boolean {\n  return a == b;\n}\n\n"
                     "export function first(xs: number[]): number {\n  return xs[0] + 1;\n}\n\n"
                     "export function forgotten(): number {\n  return 0;\n}\n",
    "src/main.ts": 'import { same } from "./legacy.ts";\nimport { area, perimeter } from "./shapes.ts";\n\n'
                   "export function describe(width: number, height: number): string {\n"
                   "  return `${area(width, height)} ${perimeter(width, height)} ${same(width, height)}`;\n}\n",
    "test/main.test.ts": 'import assert from "node:assert/strict";\nimport { test } from "node:test";\n\n'
                         'import { describe } from "../src/main.ts";\n\n'
                         'test("a square", () => {\n  assert.equal(describe(2, 2), "4 8 true");\n});\n',
}


def tool_missing():
    return [tool for tool in TOOLS if shutil.which(tool) is None]


class Planted(RailTest):
    """A project of TREE with Rail set up and a ticket claimed, and `rail sensors 1` on what a test plants in it."""

    config = CONFIG

    def setUp(self):
        super().setUp()
        missing = tool_missing()
        if missing:
            said = f"the TypeScript gates need {', '.join(missing)} on this machine"
            self.fail(said) if STRICT else self.skipTest(said)

    def claimed(self, **changed):
        """A project of TREE with `changed` files over it, set up with rail init and a claimed ticket. Returns (the
        fixture, its worktree)."""
        tree = os.path.join(self.tmp, "tree")
        for path, text in {**TREE, **changed}.items():
            if text is None:
                continue
            os.makedirs(os.path.dirname(os.path.join(tree, path)), exist_ok=True)
            with open(os.path.join(tree, path), "w") as f:
                f.write(text)
        p = self.fixture(tree=tree, config=self.config, sensors=True)
        p.add(ticket(title="Shapes", scope=("src/**", "test/**", "scripts/**", "package.json"),
                     check="node --test test/main.test.ts"))
        claimed = p.rail("next")
        self.assertEqual(claimed["reason"]["code"], "IMPLEMENT", claimed)
        return p, p.worktree("1")

    def sensors(self, p, *expected, gone=()):
        """`rail sensors 1` on the worktree as it is: it fails with each of `expected` in the brief and none of
        `gone`, or passes when nothing is expected."""
        env = {"XDG_CACHE_HOME": os.path.join(self.tmp, "cache")}
        if not expected:
            answer = p.rail("sensors", "1", env_extra=env, expect=None)
            self.assertEqual(answer["steps"][-1].get("result", "pass"), "pass", answer)
            return ""
        brief = p.rail("sensors", "1", env_extra=env, expect=3)["action"]["brief"]
        for text in expected:
            self.assertIn(text, brief)
        for text in gone:
            self.assertNotIn(text, brief)
        return brief

    def write(self, work, path, text):
        os.makedirs(os.path.dirname(os.path.join(work, path)), exist_ok=True)
        with open(os.path.join(work, path), "w") as f:
            f.write(text)

    def edit(self, work, path, old, new):
        with open(os.path.join(work, path)) as f:
            text = f.read()
        self.assertIn(old, text)
        self.write(work, path, text.replace(old, new, 1))

    def append(self, work, path, text):
        with open(os.path.join(work, path), "a") as f:
            f.write(text)

    def reset(self, work):
        subprocess.run("git checkout --quiet -- . && git clean --quiet -fd", shell=True, cwd=work, check=True)


class Gates(Planted):
    def test_lint_fails_new_code_in_each_family_and_nothing_old(self):
        p, work = self.claimed()
        self.sensors(p)  # the old `==` in legacy.ts fails nothing
        self.edit(work, "src/legacy.ts", "return 0;", "return 1;")
        self.sensors(p)  # nor does a change to the same file
        cases = [
            # A rule that needs types, in a file the tsconfig takes in.
            ("src/main.ts", "\nexport async function later(): Promise<number> {\n  return 1;\n}\n\n"
                            "export function start(): void {\n  later();\n}\n", "no-floating-promises"),
            ("src/main.ts", "\nexport function loose(value: any): number {\n  return value.size;\n}\n",
             "no-explicit-any"),
            ("src/main.ts", "\nexport function equal(a: number, b: number): boolean {\n  return a == b;\n}\n",
             "eqeqeq"),
            ("src/main.ts", "\nexport function parsed(text: string): unknown {\n  try {\n    return JSON.parse(text);"
                            "\n  } catch {}\n  return undefined;\n}\n", "no-empty"),
            ("src/main.ts", "\nexport function run(code: string): unknown {\n  return eval(code);\n}\n", "no-eval"),
            ("src/main.ts", '\n// @ts-ignore\nexport const wrong: number = "one";\n', "ban-ts-comment"),
        ]
        for path, code, rule in cases:
            with self.subTest(rule):
                self.append(work, path, code)
                self.sensors(p, f"({rule})]. Sensor typescript-lint")
                self.reset(work)

    def test_an_eslint_disable_comment_hides_nothing_and_a_rule_left_off_does_not_fire(self):
        p, work = self.claimed()
        self.append(work, "src/main.ts", "\nexport function equal(a: number, b: number): boolean {\n"
                                         "  // eslint-disable-next-line eqeqeq\n  return a == b;\n}\n")
        self.sensors(p, "(eqeqeq)]. Sensor typescript-lint")
        self.reset(work)
        # Off: unbound-method (its findings were meant), and the rule whose fix deletes the `export {}` a file needs
        # to be a module (a script the package runs, outside the tsconfig).
        self.append(work, "src/main.ts", "\nexport function unbound(xs: number[]): () => string {\n"
                                         "  return xs.toString;\n}\n")
        self.write(work, "scripts/report.ts", "const local = [1];\nlocal.push(2);\nexport {};\n")
        self.sensors(p)

    def test_the_rules_that_need_types_run_only_on_files_a_tsconfig_takes_in(self):
        # scripts/ is outside the tsconfig's `include`: there an import the project's settings resolve has no type,
        # so the rules that need types stay quiet, and the others still run.
        p, work = self.claimed()
        self.write(work, "scripts/report.ts", 'import { area } from "../src/shapes.ts";\n\n'
                                              "export async function later(): Promise<number> {\n  return area(1, 2);"
                                              "\n}\n\nexport function start(): void {\n  later();\n}\n")
        self.sensors(p)
        self.append(work, "scripts/report.ts", "\nexport function equal(a: number, b: number): boolean {\n"
                                               "  return a == b;\n}\n")
        self.sensors(p, "scripts/report.ts:12:", "(eqeqeq)]", gone=("no-floating-promises",))

    def test_with_no_tsconfig_the_lint_runs_its_rules_that_need_no_types_and_tsc_checks_nothing(self):
        p, work = self.claimed(**{"tsconfig.json": None})
        self.append(work, "src/main.ts", "\nexport async function later(): Promise<number> {\n  return 1;\n}\n\n"
                                         "export function start(): void {\n  later();\n}\n\n"
                                         "export function at(xs: number[]): number {\n  return xs[0] + 1;\n}\n")
        self.sensors(p)
        self.append(work, "src/main.ts", "\nexport function equal(a: number, b: number): boolean {\n"
                                         "  return a == b;\n}\n")
        self.sensors(p, "(eqeqeq)]", gone=("typescript-types", "no-floating-promises"))

    def test_types_fail_new_code_under_the_stricter_options_which_the_tsconfig_cannot_loosen(self):
        loose = dict(TSCONFIG, compilerOptions=dict(TSCONFIG["compilerOptions"], noUncheckedIndexedAccess=False,
                                                    erasableSyntaxOnly=False, noImplicitReturns=False))
        p, work = self.claimed(**{"tsconfig.json": json.dumps(loose, indent=2) + "\n"})
        self.edit(work, "src/legacy.ts", "return 0;", "return 1;")
        self.sensors(p)  # `xs[0] + 1` in legacy.ts is old
        cases = [
            ("\nexport function at(xs: number[]): number {\n  return xs[0] + 1;\n}\n", "(TS2532)"),
            ("\nexport enum Kind {\n  Square,\n}\n", "(TS1294)"),
            ("\nexport function sign(n: number) {\n  if (n > 0) {\n    return 1;\n  }\n}\n", "(TS7030)"),
            ("\nexport function sized(o: { [key: string]: number }): number {\n  return o.size ?? 0;\n}\n",
             "(TS4111)"),
        ]
        for code, said in cases:
            with self.subTest(said):
                self.append(work, "src/main.ts", code)
                self.sensors(p, said, "Sensor typescript-types")
                self.reset(work)

    def test_deps_fail_a_dead_export_a_dead_file_an_unused_dependency_and_a_cycle_the_change_makes(self):
        p, work = self.claimed()
        self.append(work, "src/legacy.ts", "\nexport function noted(a: number): number {\n  return a + 1;\n}\n")
        self.append(work, "src/main.ts", 'import { noted } from "./legacy.ts";\n\nexport const eleven = noted(10);\n')
        self.sensors(p)  # `forgotten` in legacy.ts was dead before the change
        self.reset(work)
        manifest = json.loads(TREE["package.json"])
        cases = [
            ({"src/shapes.ts": TREE["src/shapes.ts"] + "\nexport function volume(n: number): number {\n"
                                                       "  return n * n * n;\n}\n"},
             ["src/shapes.ts:9: export volume is imported nowhere (fallow unused-exports)"]),
            # The change removes the last import of `perimeter`: the export is on a line it did not touch.
            ({"src/main.ts": TREE["src/main.ts"].replace("import { area, perimeter }", "import { area }")
                                                .replace(" ${perimeter(width, height)}", "")},
             ["src/shapes.ts:5: export perimeter is imported nowhere (fallow unused-exports)"]),
            ({"src/lonely.ts": "export const lonely = 1;\n"},
             ["src/lonely.ts:1: no module imports this file, so its exports are dead (fallow unused-files)"]),
            ({"package.json": json.dumps(dict(manifest, dependencies={"left-pad": "1.3.0"}), indent=2) + "\n"},
             ["package.json:", "dependency left-pad is imported nowhere (fallow unused-dependencies)"]),
            ({"src/shapes.ts": 'import { describe } from "./main.ts";\n\n' + TREE["src/shapes.ts"]
              + "\nexport function shown(): string {\n  return describe(1, 1);\n}\n"},
             ["import cycle: src/", "(fallow circular-dependencies)"]),
        ]
        for files, said in cases:
            with self.subTest(said[-1]):
                for path, text in files.items():
                    self.write(work, path, text)
                self.sensors(p, *said, "Sensor typescript-deps")
                self.reset(work)

    def test_deps_name_a_file_of_a_member_the_workspaces_of_package_json_name_by_its_path_in_the_repository(self):
        # fallow reads a member with its whole workspace, and the engine names its findings from the workspace's
        # folder: read from the member's own folder, the file would be named src/count.ts, which is not there.
        p, work = self.claimed()
        manifest = {"name": "count", "private": True, "type": "module", "dependencies": {"shapes": "*"},
                    "scripts": {"test": 'node --test "test/**/*.test.ts"'}}
        self.write(work, "tools/count/package.json", json.dumps(manifest, indent=2) + "\n")
        self.write(work, "tools/count/src/count.ts", "export function count(xs: number[]): number {\n"
                                                     "  return xs.length;\n}\n")
        self.write(work, "tools/count/test/count.test.ts", 'import assert from "node:assert/strict";\n'
                                                           'import { test } from "node:test";\n\n'
                                                           'import { count } from "../src/count.ts";\n\n'
                                                           'test("two", () => {\n  assert.equal(count([1, 2]), 2);'
                                                           "\n});\n")
        root = json.loads(TREE["package.json"])
        root["workspaces"] = ["tools/*"]
        self.write(work, "package.json", json.dumps(root, indent=2) + "\n")
        subprocess.run("git add -A && git commit --quiet -m 'a workspace'", shell=True, cwd=work, check=True)
        self.sensors(p, "tools/count/src/count.ts:1: ", "Sensor typescript-deps", gone=("\nsrc/count.ts:",))

    def test_deps_leave_duplication_and_complexity_to_their_own_sensors_and_a_jsdoc_tag_keeps_no_export(self):
        p, work = self.claimed()
        branches = "".join(f"  if (n === {i}) {{\n    return {i};\n  }}\n" for i in range(30))
        self.append(work, "src/main.ts", f"\nexport function big(n: number): number {{\n{branches}  return -1;\n}}\n"
                                         f"\nexport function big2(n: number): number {{\n{branches}  return -1;\n}}\n")
        self.sensors(p)  # entry exports, a complex function and its copy: no finding of fallow's
        self.reset(work)
        self.append(work, "src/shapes.ts", "\n/** @public */\nexport function volume(n: number): number {\n"
                                           "  return n * n * n;\n}\n")
        self.sensors(p, "export volume is imported nowhere")

    def test_the_project_tsc_is_used_and_an_option_it_does_not_know_is_left_out(self):
        # A pnpm workspace whose member finds the tsc installed at the workspace's root. That tsc does not know
        # --erasableSyntaxOnly, as a TypeScript before 5.8 does not.
        root = os.path.join(self.tmp, "ws")
        member = os.path.join(root, "packages", "shapes")
        os.makedirs(os.path.join(member, "src"))
        subprocess.run(["git", "init", "--quiet", "-b", "main"], cwd=root, check=True)
        for path, text in (("pnpm-workspace.yaml", "packages:\n  - packages/*\n"),
                           ("packages/shapes/tsconfig.json", TREE["tsconfig.json"]),
                           ("packages/shapes/src/a.ts", "export function at(xs: number[]): number {\n"
                                                        "  return xs[0] + 1;\n}\n")):
            self.write(root, path, text)
        shim = os.path.join(root, "node_modules", ".bin", "tsc")
        self.write(root, "node_modules/.bin/tsc", f"""#!/bin/sh
case " $* " in
  *" --version "*) echo "Version 5.7.0-shim"; exit 0 ;;
  *" --erasableSyntaxOnly "*) echo "error TS5023: Unknown compiler option '--erasableSyntaxOnly'."; exit 1 ;;
esac
exec {shutil.which("tsc")} "$@"
""")
        os.chmod(shim, os.stat(shim).st_mode | stat.S_IEXEC)
        done = subprocess.run([sys.executable, os.path.join(SENSORS, "tsc.py")], cwd=member, capture_output=True,
                              text=True)
        self.assertEqual(done.returncode, 1, done.stdout + done.stderr)
        self.assertIn("Version 5.7.0-shim does not know --erasableSyntaxOnly, so it is left out", done.stdout)
        self.assertIn("src/a.ts:2: Object is possibly 'undefined'. (TS2532)", done.stdout)

    def test_the_fix_step_applies_safe_fixes_and_leaves_the_rest_and_verify_still_passes(self):
        # module: preserve lets tsc guess whether a file is a module: one whose only module syntax is `export {}`
        # shares its names with every other such file when that line goes, and the project's own tsc then fails.
        guess = dict(TSCONFIG, compilerOptions=dict(TSCONFIG["compilerOptions"], module="preserve",
                                                    moduleResolution="bundler"))
        p, work = self.claimed(**{"tsconfig.json": json.dumps(guess, indent=2) + "\n"})
        self.write(work, "src/main.ts", TREE["src/main.ts"].replace(
            'import { area, perimeter } from "./shapes.ts";',
            'import { area as area, perimeter } from "./shapes.ts";') +   # safe: the rename goes
            "\nexport function equal(a: number, b: number): boolean {\n  return a == b;\n}\n")  # unsafe: it stays
        for name, value in (("one", 1), ("two", 2)):
            self.write(work, f"src/{name}.ts", f"const local = [{value}];\nlocal.push(0);\nexport {{}};\n")
        self.append(work, "src/main.ts", 'import "./one.ts";\nimport "./two.ts";\n')
        subprocess.run("git add -A && git commit --quiet -m 'the change'", shell=True, cwd=work, check=True)
        p.queue_reviews({"summary": "Clean.", "findings": []})
        shipped = p.rail("advance", "1", expect=3,
                         env_extra={"XDG_CACHE_HOME": os.path.join(self.tmp, "cache")})
        fixed = [s for s in shipped["steps"] if s["step"] == "fix"]
        self.assertEqual(fixed[0]["detail"], "changed and committed src/main.ts", shipped["steps"])
        verified = [s["result"] for s in shipped["steps"] if s["step"].startswith("verify:")]
        self.assertEqual(set(verified), {"pass"}, shipped["steps"])  # one receipt for each part of verify
        with open(os.path.join(work, "src/main.ts")) as f:
            text = f.read()
        self.assertIn('import { area, perimeter } from "./shapes.ts";', text)
        self.assertIn("return a == b;", text)
        for name in ("one", "two"):
            with open(os.path.join(work, f"src/{name}.ts")) as f:
                self.assertIn("export {};", f.read())
        self.assertIn("1: formatter and safe fixes", subprocess.run(["git", "log", "--format=%s"], cwd=work,
                                                                    capture_output=True, text=True).stdout)
        self.assertIn("(eqeqeq)]. Sensor typescript-lint", shipped["action"]["brief"])


class Untested(Planted):
    """typescript-untested: the project's tests run once with coverage on, and an added line none of them ran fails.
    The other sensors are off, so each brief is this one's."""

    config = CONFIG.replace('sensors_off = ["duplication", "complexity", "typescript-untested"]',
                            'sensors_off = ["duplication", "complexity", "typescript-lint", "typescript-types",'
                            ' "typescript-deps", "*-semgrep"]')
    VOLUME = ("\nexport function volume(n: number): number {\n  if (n > 100) {\n    return 0;\n  }\n"
              "  return n * n * n;\n}\n")
    VOLUME_TEST = ('import assert from "node:assert/strict";\nimport { test } from "node:test";\n\n'
                   'import { volume } from "../src/shapes.ts";\n\n'
                   'test("a cube", () => {\n  assert.equal(volume(2), 8);\n  assert.equal(volume(101), 0);\n});\n')

    def test_an_added_line_no_test_runs_fails_and_a_test_that_runs_it_passes_and_old_lines_fail_nothing(self):
        p, work = self.claimed()
        # Lines 9-14: the header (the module ran its `export`), the if, its return, a closing brace (not code), the
        # last return, the function's closing brace.
        self.append(work, "src/shapes.ts", self.VOLUME)
        self.sensors(p, "src/shapes.ts:10: no test ran this line", "src/shapes.ts:11: no test ran this line",
                     "src/shapes.ts:13: no test ran this line",
                     "Sensor typescript-untested: Write a test that runs the line",
                     gone=("src/shapes.ts:9:", "src/shapes.ts:12:", "src/shapes.ts:14:"))
        self.write(work, "test/volume.test.ts", self.VOLUME_TEST.replace("\n  assert.equal(volume(101), 0);", ""))
        self.sensors(p, "src/shapes.ts:11: no test ran this line", gone=("src/shapes.ts:10:", "src/shapes.ts:13:"))
        self.write(work, "test/volume.test.ts", self.VOLUME_TEST)
        self.sensors(p)
        self.reset(work)
        # legacy.ts has lines no test runs (first, forgotten): a change to a line beside them that a test runs
        # fails nothing.
        self.edit(work, "src/legacy.ts", "return a == b;", "return a === b;")
        self.sensors(p)

    def test_one_run_of_the_tests_serves_verify_and_the_sensor_at_a_ship(self):
        # A test that writes one line for each run of the tests into the file RUNS names: whether Node wrote its
        # coverage, which is how the sensor measures this project.
        counted = ('import { appendFileSync } from "node:fs";\nimport { test } from "node:test";\n\n'
                   'test("a run is counted", () => {\n  const log = process.env.RUNS;\n  if (log !== undefined) {\n'
                   '    const how = process.env.NODE_V8_COVERAGE === undefined ? "plain" : "with coverage";\n'
                   "    appendFileSync(log, `${how}\\n`);\n  }\n});\n")
        p, work = self.claimed(**{"test/counted.test.ts": counted})
        runs = os.path.join(self.tmp, "runs")
        self.append(work, "src/shapes.ts", self.VOLUME)
        failed = p.rail("advance", "1", expect=3, env_extra={"RUNS": runs, "XDG_CACHE_HOME": os.path.join(self.tmp, "cache")})
        with open(runs) as f:
            self.assertEqual(f.read().splitlines(), ["with coverage"])
        self.assertEqual([(s["step"], s["detail"]) for s in failed["steps"] if s.get("result") == "fail"],
                         [("sensors", "3 violations: typescript-untested")], failed["steps"])
        tests = [s for s in failed["steps"] if s["step"] == "verify:root" and s["detail"] == "tests"]
        self.assertEqual([(s["result"], s["tests"]["ran"] > 0) for s in tests], [("pass", True)], failed["steps"])
        lines = ["src/shapes.ts:10: no test ran this line", "src/shapes.ts:11: no test ran this line",
                 "src/shapes.ts:13: no test ran this line"]
        for line in lines:
            self.assertIn(line, failed["action"]["brief"])
        self.sensors(p, *lines)  # on its own, the sensor reports the same lines

    def test_a_threshold_of_the_projects_own_and_a_script_cut_short_keep_the_projects_own_test_run(self):
        # The script asked to run as verify's tests (`--tests`), in a project whose runner is a stand-in for jest
        # that says when it ran. The sensor's flags set every coverage threshold to nothing, and it cuts a script
        # short after the runner: neither run would be the project's own, so neither is made.
        runner = 'require("node:fs").writeFileSync("ran", process.argv.slice(2).join(" "));\n'

        def served(script, config):
            folder = tempfile.mkdtemp(dir=self.tmp)
            files = {"package.json": json.dumps({"name": "shapes", "scripts": {"test": script}}), "jest": runner,
                     "jest.config.js": config, "src/shapes.ts": "export const side = 1;\n", ".gitignore": "ran\n"}
            for path, text in files.items():
                self.write(folder, path, text)
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            for command in (["git", "init", "--quiet", "-b", "main"], ["git", "add", "-A"],
                            [*git, "commit", "--quiet", "-m", "start"]):
                subprocess.run(command, cwd=folder, check=True, capture_output=True)
            self.append(folder, "src/shapes.ts", "export const other = 2;\n")
            kept = tempfile.mkdtemp(dir=self.tmp)
            done = subprocess.run([sys.executable, os.path.join(SENSORS, "untested_typescript.py"), "--tests"],
                                  cwd=folder, env=dict(os.environ, RAIL_BASE="main", RAIL_KEPT=kept),
                                  capture_output=True, text=True)
            return done.returncode, os.path.exists(os.path.join(folder, "ran")), len(os.listdir(kept))

        plain = "export default {};\n"
        # (the exit code, whether the tests ran, the reports kept)
        self.assertEqual(served("node ./jest", "export default { coverageThreshold: { global: { lines: 90 } } };\n"),
                         (3, False, 0))
        self.assertEqual(served("node ./jest && node -e 0", plain), (3, False, 0))
        # With neither, the tests run with the coverage flags, and what the sensor has to say of that run is kept.
        self.assertEqual(served("node ./jest", plain), (0, True, 1))

    def test_types_comments_and_a_types_only_file_are_never_reported(self):
        p, work = self.claimed()
        self.append(work, "src/shapes.ts", "\nexport interface Box {\n  width: number;\n  height: number;\n}\n\n"
                                           'export type Size =\n  | "small"\n  | "large";\n\n'
                                           "/**\n * The box's area.\n */\nexport function boxed(box: Box): number {\n"
                                           "  // the same as area's\n  const sized: Size = box.width > 9 ? \"large\""
                                           ' : "small";\n  return sized === "large" ? 0 : area(box.width, '
                                           "box.height);\n}\n")
        self.write(work, "src/kinds.ts", 'import type { Box } from "./shapes.ts";\n\n'
                                         "export interface Boxes {\n  all: Box[];\n}\n")
        self.edit(work, "src/main.ts", 'import { same } from "./legacy.ts";',
                  'import { same } from "./legacy.ts";\nimport type { Boxes } from "./kinds.ts";\n\n'
                  "export type Shown = Boxes;")
        # Lines 9-25 of shapes.ts: only boxed's body (23, 24) is code that a call runs, and no test calls it yet.
        self.sensors(p, "src/shapes.ts:23: no test ran this line", "src/shapes.ts:24: no test ran this line",
                     gone=[f"src/shapes.ts:{n}:" for n in (*range(9, 23), 25)] + ["src/kinds.ts", "src/main.ts"])
        self.write(work, "test/boxed.test.ts", 'import assert from "node:assert/strict";\nimport { test } from '
                                                '"node:test";\n\nimport { boxed } from "../src/shapes.ts";\n\n'
                                                'test("a box", () => {\n  assert.equal(boxed({ width: 2, height: 3 }),'
                                                " 6);\n});\n")
        self.sensors(p)

    def test_a_new_file_no_test_loads_fails(self):
        p, work = self.claimed()
        self.write(work, "src/lonely.ts", "// Nobody imports this.\nexport const lonely = 1;\n")
        self.sensors(p, "src/lonely.ts:1: no test loads this file")

    def test_a_file_of_a_workspace_member_is_left_to_the_members_tests(self):
        # tools/count is a member of the workspace and a project of its own, whose test loads its file; the root's
        # tests do not, and the root's run does not report it. With no workspace naming it, tools/count is a folder
        # of the root's project, and the root's tests load nothing of it.
        p, work = self.claimed()
        manifest = {"name": "count", "private": True, "type": "module",
                    "scripts": {"test": 'node --test "test/**/*.test.ts"'}}
        self.write(work, "tools/count/package.json", json.dumps(manifest, indent=2) + "\n")
        self.write(work, "tools/count/src/count.ts", "export function count(xs: number[]): number {\n"
                                                     "  return xs.length;\n}\n")
        self.write(work, "tools/count/test/count.test.ts", 'import assert from "node:assert/strict";\n'
                                                           'import { test } from "node:test";\n\n'
                                                           'import { count } from "../src/count.ts";\n\n'
                                                           'test("two", () => {\n  assert.equal(count([1, 2]), 2);'
                                                           "\n});\n")
        subprocess.run("git add -A && git commit --quiet -m 'a tool'", shell=True, cwd=work, check=True)
        self.sensors(p, "tools/count/src/count.ts:1: no test loads this file")
        self.write(work, "pnpm-workspace.yaml", "packages:\n  - tools/*\n")
        subprocess.run("git add -A && git commit --quiet -m 'a workspace'", shell=True, cwd=work, check=True)
        self.sensors(p)

    def test_a_file_of_a_member_the_workspaces_of_package_json_name_is_left_to_the_members_tests(self):
        # The member depends on the root's package, so the root is a project of the workspace too, and its run
        # of the sensor reads the root's files only.
        p, work = self.claimed()
        manifest = {"name": "count", "private": True, "type": "module", "dependencies": {"shapes": "*"},
                    "scripts": {"test": 'node --test "test/**/*.test.ts"'}}
        self.write(work, "tools/count/package.json", json.dumps(manifest, indent=2) + "\n")
        self.write(work, "tools/count/src/count.ts", "export function count(xs: number[]): number {\n"
                                                     "  return xs.length;\n}\n")
        self.write(work, "tools/count/test/count.test.ts", 'import assert from "node:assert/strict";\n'
                                                           'import { test } from "node:test";\n\n'
                                                           'import { count } from "../src/count.ts";\n\n'
                                                           'test("two", () => {\n  assert.equal(count([1, 2]), 2);'
                                                           "\n});\n")
        self.append(work, "src/shapes.ts", Untested.VOLUME)
        root = json.loads(TREE["package.json"])
        root["workspaces"] = ["tools/*"]
        self.write(work, "package.json", json.dumps(root, indent=2) + "\n")
        subprocess.run("git add -A && git commit --quiet -m 'a workspace'", shell=True, cwd=work, check=True)
        self.sensors(p, "src/shapes.ts:10: no test ran this line", gone=("tools/count",))

    def test_a_change_to_tests_alone_starts_nothing(self):
        # The test fails: had the sensor run the tests, it could not have run.
        p, work = self.claimed()
        self.edit(work, "test/main.test.ts", '"4 8 true"', '"wrong"')
        self.sensors(p)

    def test_tests_that_fail_under_coverage_fail_the_step_and_the_brief_says_what_to_do(self):
        p, work = self.claimed()
        self.append(work, "src/shapes.ts", self.VOLUME)
        self.edit(work, "test/main.test.ts", '"4 8 true"', '"wrong"')
        brief = self.sensors(p, '$ python3 "$RAIL_ENGINE/sensors/untested_typescript.py"\nThe tests failed with'
                                ' coverage on, so nothing was measured. They ran as: pnpm test\n',
                             "The project's tests failed when this sensor ran them with coverage on")
        self.assertNotIn("no test ran this line", brief)
        self.assertNotIn("Nothing was checked", brief)

    def test_a_project_with_a_verify_of_its_own_is_measured_by_the_tests_its_entry_names(self):
        # A test file that fails on every run stands for the end-to-end tests a project's own verify leaves out.
        far = ('import assert from "node:assert/strict";\nimport { test } from "node:test";\n\n'
               'test("the far end answers", () => {\n  assert.fail("no far end on this machine");\n});\n')
        manifest = json.loads(TREE["package.json"])
        manifest["scripts"]["test:near"] = "node --test test/main.test.ts"
        own = "node --test test/main.test.ts"
        entry = '\n[[projects]]\nname = "root"\nverify = "{0}"\ntests = "{0}"\n'
        self.config = self.config + entry.format(own)
        p, work = self.claimed(**{"test/far.test.ts": far, "package.json": json.dumps(manifest, indent=2) + "\n"})
        self.append(work, "src/shapes.ts", self.VOLUME)
        found = ("src/shapes.ts:10: no test ran this line", "src/shapes.ts:11: no test ran this line",
                 "src/shapes.ts:13: no test ran this line")
        # The command itself, read as a script's text is; then a script of package.json that the command starts.
        brief = self.sensors(p, *found)
        self.assertNotIn("the far end answers", brief)
        with open(p.path(".rail/config.toml")) as f:
            text = f.read()
        p.write(".rail/config.toml", text.replace(entry.format(own), entry.format("pnpm run test:near")))
        p.git("commit", "--quiet", "-am", "name the tests by their script")
        brief = self.sensors(p, *found)
        self.assertNotIn("the far end answers", brief)

    def test_a_file_node_transforms_is_read_through_its_source_map(self):
        # An enum is not erasable: Node runs the file transformed, and its lines move.
        manifest = json.loads(TREE["package.json"])
        manifest["scripts"]["test"] = 'node --experimental-transform-types --no-warnings --test "test/**/*.test.ts"'
        p, work = self.claimed(**{"package.json": json.dumps(manifest, indent=2) + "\n"})
        self.append(work, "src/shapes.ts", "\nexport enum Kind {\n  Flat,\n  Solid,\n}\n\n"
                                           "export function kind(depth: number): Kind {\n  if (depth > 0) {\n"
                                           "    return Kind.Solid;\n  }\n  return Kind.Flat;\n}\n")
        self.sensors(p, "src/shapes.ts:15: no test ran this line", "src/shapes.ts:16: no test ran this line",
                     "src/shapes.ts:18: no test ran this line",
                     gone=[f"src/shapes.ts:{n}:" for n in (9, 10, 11, 12, 14, 17, 19)])


def vitest_tree(folder, manager, version, script="vitest run", **more):
    """A project whose tests vitest runs and which holds no coverage provider, installed once by `manager` from
    npm's registry so that its lockfile is real; node_modules is left out of the tree. `more`: files besides."""
    files = {**more,
        ".gitignore": "node_modules/\n.claude/worktrees/\n",
        "ARCHITECTURE.md": TREE["ARCHITECTURE.md"],
        "package.json": json.dumps({"name": "shapes", "version": "0.1.0", "private": True, "type": "module",
                                    "scripts": {"test": script}, "devDependencies": {"vitest": version}},
                                   indent=2) + "\n",
        "src/shapes.ts": TREE["src/shapes.ts"],
        "test/shapes.test.ts": 'import { expect, test } from "vitest";\n\nimport { area, perimeter } from'
                               ' "../src/shapes.ts";\n\ntest("a square", () => {\n  expect(area(2, 2)).toBe(4);\n'
                               "  expect(perimeter(2, 2)).toBe(8);\n});\n",
    }
    for path, text in files.items():
        os.makedirs(os.path.dirname(os.path.join(folder, path)), exist_ok=True)
        with open(os.path.join(folder, path), "w") as f:
            f.write(text)
    # npm 10's tree builder fails on vitest 4's optional peers unless it leaves peers to the packages that name them.
    install = {"pnpm": ["pnpm", "install", "--ignore-scripts"], "bun": ["bun", "install", "--ignore-scripts"],
               "npm": ["npm", "install", "--ignore-scripts", "--legacy-peer-deps"]}[manager]
    done = subprocess.run(install, cwd=folder, capture_output=True, text=True)
    assert done.returncode == 0, done.stdout + done.stderr
    shutil.rmtree(os.path.join(folder, "node_modules"))


def node_modules(folder):
    """What a node_modules holds, two levels down, with what each link names: vitest's own cache left out."""
    found = []
    for at, names, files in os.walk(os.path.join(folder, "node_modules")):
        depth = os.path.relpath(at, folder).count(os.sep)
        names[:] = [n for n in names if depth < 2 and n != ".vite"]
        for name in sorted(names + files):
            path = os.path.join(at, name)
            found.append((os.path.relpath(path, folder), os.readlink(path) if os.path.islink(path) else None))
    return sorted(found)


class Vitest(Planted):
    """typescript-untested on a project whose tests vitest runs and which holds no coverage provider: the sensor
    fetches @vitest/coverage-v8 at the version of the project's vitest into Rail's tools folder once, puts it where
    vitest finds it for the run, and leaves the project as it was. It installs from npm's registry, so it skips
    where that can't be reached (and fails under `python3 tests/run.py --languages`)."""

    config = Untested.config

    def setUp(self):
        super().setUp()
        from test_languages import registry_reachable
        if not registry_reachable():
            said = "the vitest projects install vitest from npm's registry, which this machine can't reach"
            self.fail(said) if STRICT else self.skipTest(said)

    def measured(self, manager, version):
        if shutil.which(manager) is None:
            self.fail(f"no {manager}") if STRICT else self.skipTest(f"no {manager}")
        tree = os.path.join(self.tmp, "tree")
        vitest_tree(tree, manager, version)
        p = self.fixture(tree=tree, config=self.config, sensors=True)
        p.add(ticket(title="Volume", scope=("src/**", "test/**"), check="test -f test/volume.test.ts"))
        claimed = p.rail("next")
        self.assertEqual(claimed["reason"]["code"], "IMPLEMENT", claimed)
        work = p.worktree("1")
        installed = node_modules(work)
        self.assertIn(os.path.join("node_modules", "vitest"), [path for path, _ in installed])
        self.assertFalse([path for path, _ in installed if "coverage-v8" in path])
        # Lines 9-14 as in Untested: the if and its return and the last return are code no test runs.
        self.append(work, "src/shapes.ts", Untested.VOLUME)
        self.write(work, "test/volume.test.ts", 'import { expect, test } from "vitest";\n\nimport { volume } from'
                                                ' "../src/shapes.ts";\n\ntest("a cube", () => {\n'
                                                "  expect(volume(2)).toBe(8);\n});\n")
        self.sensors(p, "src/shapes.ts:11: no test ran this line", "Sensor typescript-untested",
                     gone=[f"src/shapes.ts:{n}:" for n in (9, 10, 12, 13, 14)])
        # The project is as it was: the change alone in git, and node_modules as the setup left it.
        status = subprocess.run(["git", "status", "--porcelain", "--untracked-files=all"], cwd=work,
                                capture_output=True, text=True, check=True).stdout.split("\n")
        self.assertEqual(sorted(line for line in status if line), [" M src/shapes.ts", "?? test/volume.test.ts"])
        self.assertEqual(node_modules(work), installed)
        cached = os.path.join(self.tmp, "machine", "tools", "share", "rail", "vitest-coverage-v8")
        with open(os.path.join(work, "node_modules", "vitest", "package.json")) as f:
            exact = json.load(f)["version"]
        self.assertEqual(os.listdir(cached), [exact])
        self.assertFalse(os.path.exists(os.path.join(cached, exact, "node_modules", "vitest")))  # no second vitest
        # With a test that runs the line, nothing is left; the provider is taken from the cache this time.
        self.write(work, "test/volume.test.ts", 'import { expect, test } from "vitest";\n\nimport { volume } from'
                                                ' "../src/shapes.ts";\n\ntest("a cube", () => {\n'
                                                "  expect(volume(2)).toBe(8);\n  expect(volume(101)).toBe(0);\n});\n")
        self.sensors(p)
        self.assertEqual(node_modules(work), installed)

    def test_a_projects_coverage_settings_and_a_command_after_vitest_hide_nothing(self):
        # The project's own coverage settings leave src/ out, and the script runs a command after vitest, which
        # the flags would reach in vitest's place. The command line wins over both.
        config = ('import { defineConfig } from "vitest/config";\n\nexport default defineConfig({\n  test: {\n'
                  '    coverage: { include: ["lib/**"], exclude: ["src/**"] },\n  },\n});\n')
        tree = os.path.join(self.tmp, "tree")
        vitest_tree(tree, "pnpm", "4.1.12", script="vitest run && echo checked", **{"vitest.config.ts": config})
        p = self.fixture(tree=tree, config=self.config, sensors=True)
        p.add(ticket(title="Volume", scope=("src/**", "test/**"), check="test -f test/volume.test.ts"))
        p.rail("next")
        work = p.worktree("1")
        self.append(work, "src/shapes.ts", Untested.VOLUME)
        self.write(work, "src/lonely.ts", "export function lonely(): number {\n  return 1;\n}\n")
        self.write(work, "test/volume.test.ts", 'import { expect, test } from "vitest";\n\nimport { volume } from'
                                                ' "../src/shapes.ts";\n\ntest("a cube", () => {\n'
                                                "  expect(volume(2)).toBe(8);\n});\n")
        self.sensors(p, "src/shapes.ts:11: no test ran this line", "src/lonely.ts:2: no test ran this line",
                     gone=[f"src/shapes.ts:{n}:" for n in (9, 10, 12, 13, 14)])

    def test_a_project_with_a_verify_of_its_own_is_measured_by_the_vitest_command_its_entry_names(self):
        # A test file that fails on every run stands for the end-to-end tests a project's own verify leaves out.
        far = 'import { expect, test } from "vitest";\n\ntest("the far end answers", () => {\n  expect(1).toBe(2);\n});\n'
        own = "pnpm exec vitest run test/shapes.test.ts test/volume.test.ts"
        tree = os.path.join(self.tmp, "tree")
        vitest_tree(tree, "pnpm", "4.1.12", **{"test/far.test.ts": far})
        p = self.fixture(tree=tree, sensors=True,
                         config=self.config + f'\n[[projects]]\nname = "root"\nverify = "{own}"\ntests = "{own}"\n')
        p.add(ticket(title="Volume", scope=("src/**", "test/**"), check="test -f test/volume.test.ts"))
        p.rail("next")
        work = p.worktree("1")
        self.append(work, "src/shapes.ts", Untested.VOLUME)
        self.write(work, "test/volume.test.ts", 'import { expect, test } from "vitest";\n\nimport { volume } from'
                                                ' "../src/shapes.ts";\n\ntest("a cube", () => {\n'
                                                "  expect(volume(2)).toBe(8);\n});\n")
        # The command is vitest's own, so it takes the coverage flags as it is; the failing file is not run.
        self.sensors(p, "src/shapes.ts:11: no test ran this line", "Sensor typescript-untested",
                     gone=[f"src/shapes.ts:{n}:" for n in (9, 10, 12, 13, 14)] + ["the far end answers"])

    def test_pnpm_and_vitest_4(self):
        self.measured("pnpm", "4.1.12")

    def test_pnpm_and_vitest_3(self):
        self.measured("pnpm", "3.2.7")

    def test_npm_and_vitest_4(self):
        self.measured("npm", "4.1.12")

    def test_bun_and_vitest_3(self):
        self.measured("bun", "3.2.7")


class Members(RailTest):
    """The pnpm profile's member lines, with the real pnpm, in a workspace of a named member and one whose
    package.json has no name. Rail names that one by its folder, and pnpm matches no package by a folder's name."""

    def setUp(self):
        super().setUp()
        if shutil.which("pnpm") is None:
            said = "the pnpm member lines need pnpm on this machine"
            self.fail(said) if STRICT else self.skipTest(said)

    def test_a_member_filter_that_matches_no_package_fails_where_it_ran_nothing_and_passed(self):
        import tomllib
        with open(os.path.join(ENGINE, "profiles", "typescript", "profile.toml"), "rb") as f:
            pnpm = next(m for m in tomllib.load(f)["managers"] if m["name"] == "pnpm")
        lines = [pnpm["member_setup"]] + [part["member"] for part in pnpm["verify"] if part["part"] == "tests"]
        root = os.path.join(self.tmp, "ws")
        for path, text in (("pnpm-workspace.yaml", "packages:\n  - packages/*\n"),
                           ("package.json", json.dumps({"name": "root", "private": True})),
                           ("packages/named/package.json", json.dumps({"name": "named", "scripts": {"test": "echo ran-named"}})),
                           ("packages/blank/package.json", json.dumps({"scripts": {"test": "echo ran-blank"}}))):
            os.makedirs(os.path.dirname(os.path.join(root, path)), exist_ok=True)
            with open(os.path.join(root, path), "w") as f:
                f.write(text)
        subprocess.run(["pnpm", "install", "--silent"], cwd=root, check=True, capture_output=True)

        def run(line, folder):
            return subprocess.run(line.replace("{name}", folder), shell=True, cwd=os.path.join(root, "packages", folder),
                                  capture_output=True, text=True)

        named = run(lines[1], "named")
        self.assertEqual(named.returncode, 0, named.stdout + named.stderr)
        self.assertIn("ran-named", named.stdout)
        self.assertEqual(run(lines[0], "named").returncode, 0)
        for line in lines:
            blank = run(line, "blank")
            self.assertNotEqual(blank.returncode, 0, line)
            self.assertIn("No projects matched the filters", blank.stdout + blank.stderr)
        # The same line without the flag is the silent pass the flag ends: nothing ran, and pnpm exited 0.
        before = run(lines[1].replace(" --fail-if-no-match", ""), "blank")
        self.assertEqual(before.returncode, 0)
        self.assertNotIn("ran-blank", before.stdout)


if __name__ == "__main__":
    import unittest
    unittest.main()
