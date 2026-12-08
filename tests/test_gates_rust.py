"""The Rust profile's gates with the real tools: the rust-lint sensor (clippy with Rail's set, and rustc's unused
code), the rust-untested sensor (the lines no test ran, from rustc's coverage counts) and the fix step (clippy's machine-applicable fixes, then cargo fmt), on a copy of tests/projects/rust, a
Cargo workspace whose crates/notes is a member. Skipped where cargo is missing, unless RAIL_LANGUAGES is set
(tests/run.py --languages), where that fails."""

import json
import os
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import ENGINE, Fixture, RailTest  # noqa: E402
from test_languages import STRICT, card, edit, have, read, stand_ins  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
LIB = "crates/notes/src/lib.rs"
TESTS = "#[cfg(test)]\n"  # the unit tests' module, at the end of lib.rs: new code goes above it

# One finding of each family of the set, each on a line of its own, with the lint that has to name it.
FAMILIES = {
    "clippy::unwrap_used": "pub fn parsed(text: &str) -> u32 {\n    text.parse().unwrap()\n}\n",
    "clippy::dbg_macro": "pub fn shown(x: u8) -> u8 {\n    dbg!(x)\n}\n",
    "clippy::cast_lossless": "pub fn widened(x: u8) -> u64 {\n    x as u64\n}\n",
    "clippy::redundant_clone": "pub fn copied(name: &str) -> String {\n    let copy = name.to_owned();\n"
                               "    copy.clone()\n}\n",
    "clippy::len_zero": "pub fn none(items: &[u8]) -> bool {\n    items.len() == 0\n}\n",
    "unsafe_code": "pub fn first(items: &[u8]) -> u8 {\n    unsafe { *items.as_ptr() }\n}\n",
    "dead_code": "fn helper() -> u8 {\n    1\n}\n",
}
# A suppression hides nothing: the unwrap under #[allow] and the dbg! under #[expect] are still reported.
SUPPRESSED = ("#[allow(clippy::unwrap_used)]\npub fn parsed_quietly(text: &str) -> u32 {\n    text.parse().unwrap()\n}\n\n"
              "#[expect(clippy::dbg_macro, reason = \"a check\")]\npub fn shown_quietly(x: u8) -> u8 {\n    dbg!(x)\n}\n")
# The lints the set records and does not block on: none of them may fire.
RECORDED = ("pub fn picked(items: &[u8], text: &str) -> u8 {\n    let n: u8 = text.parse().expect(\"a number\");\n"
            "    if n == 0 {\n        panic!(\"zero\");\n    }\n    items[usize::from(n)] + 1\n}\n")
CLEAN_CODE = "pub fn doubled(x: u32) -> Option<u32> {\n    x.checked_mul(2)\n}\n"
# Three lints of the set's `allow` that clippy warns of by default: a long list of arguments, a deep type, and a
# doc comment's list item continued without an indent. None of them may fire.
ALLOWED = ("/// Sums the parts:\n/// - the first\n/// and the rest.\n"
           "pub fn summed(a: u8, b: u8, c: u8, d: u8, e: u8, f: u8, g: u8, h: u8) -> u32 {\n"
           "    [a, b, c, d, e, f, g, h].into_iter().map(u32::from).sum()\n}\n\n"
           "pub fn nested() -> Vec<Vec<Box<dyn Fn(Option<Vec<(u8, String)>>) -> Option<Vec<u8>>>>> {\n"
           "    Vec::new()\n}\n")


def line_of(root, path, text):
    """The number of the line of `path` that holds `text`."""
    return read(os.path.join(root, path)).splitlines().index(text) + 1


class Sample(RailTest):
    """What the gates share: the sample with Rail set up, and `rail sensors 1`."""

    OFF = ("duplication", "complexity", "rust-untested")  # the sensors a class's tests are not about

    def setUp(self):
        super().setUp()
        if not shutil.which("cargo"):
            self.fail("cargo is not on this machine") if STRICT else self.skipTest("cargo is not on this machine")

    def claimed(self, base=None, entry=""):
        """The sample, set up with Rail, the sensors of OFF off, and ticket 1 claimed. `base` adds files or text to
        files on the base branch first: {path: text}, added at the end of a file it holds or as a new file. `entry`
        is text for the end of the config, such as a [[projects]] entry."""
        p = Fixture(os.path.join(self.tmp, "rust"), tree=os.path.join(HERE, "projects", "rust"), init=False)
        for path, text in (base or {}).items():
            edit(p.root, path, TESTS if path == LIB else "", text + TESTS if path == LIB else text)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "start")
        p.rail("init")
        text = stand_ins(read(p.path(".rail/config.toml")))
        self.assertIn("\nsensors_off = []", text)
        p.write(".rail/config.toml", text.replace("\nsensors_off = []", f"\nsensors_off = {json.dumps(list(self.OFF))}", 1)
                + entry)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "set up Rail")
        p.add(card("Add helpers", ("crates/**",), "cargo test --locked -p notes", "The notes need a few helpers."))
        claimed = p.rail("next")
        self.assertEqual(claimed["ticket"], "1", claimed)
        return p, p.worktree("1")

    def sensed(self, p, expect):
        """`rail sensors 1`: the brief's text when it fails, "" when it passes."""
        found = p.rail("sensors", "1", expect=expect)
        return found["action"]["brief"] if expect else ""


class RustGates(Sample):
    def test_each_family_on_an_added_line_fails_and_names_its_lint_and_a_suppression_hides_nothing(self):
        p, work = self.claimed()
        edit(work, LIB, TESTS, "\n".join(FAMILIES.values()) + "\n" + SUPPRESSED + "\n" + RECORDED + "\n" + TESTS)
        brief = self.sensed(p, 3)
        for lint in FAMILIES:
            self.assertIn(f"({lint}). Sensor rust-lint", brief)
        quiet = line_of(work, LIB, "pub fn parsed_quietly(text: &str) -> u32 {") + 1
        self.assertIn(f"{LIB}:{quiet}: used `unwrap()` on a `Result` value (clippy::unwrap_used)", brief)
        self.assertIn(f"{LIB}:{quiet - 2}: #[allow] attribute found (clippy::allow_attributes)", brief)
        quiet = line_of(work, LIB, "pub fn shown_quietly(x: u8) -> u8 {") + 1
        self.assertIn(f"{LIB}:{quiet}: the `dbg!` macro is intended as a debugging tool (clippy::dbg_macro)", brief)
        for lint in ("expect_used", "clippy::panic)", "indexing_slicing", "arithmetic_side_effects",
                     "as_conversions"):
            self.assertNotIn(lint, brief)

        # The same change with clean code in its place passes.
        subprocess.run(["git", "checkout", "--quiet", "--", "."], cwd=work, check=True)
        edit(work, LIB, TESTS, CLEAN_CODE + "\n" + TESTS)
        self.assertEqual(self.sensed(p, 0), "")

    def test_the_lints_the_set_allows_report_nothing_though_clippy_warns_of_them_by_default(self):
        p, work = self.claimed()
        edit(work, LIB, TESTS, ALLOWED + "\n" + TESTS)
        self.assertEqual(self.sensed(p, 0), "")

    def test_old_code_and_tests_fail_nothing_and_code_that_does_not_build_is_no_clean_result(self):
        p, work = self.claimed(base={LIB: FAMILIES["clippy::unwrap_used"] + "\n"})
        edit(work, LIB, TESTS, CLEAN_CODE + "\n" + TESTS)
        # A unit test and an integration test may unwrap, print and panic.
        edit(work, LIB, "    #[test]\n    fn finishing_marks_one_note() {\n",
             "    #[test]\n    fn a_number_parses() {\n        assert_eq!(\"7\".parse::<u8>().unwrap(), 7);\n"
             "        println!(\"seven\");\n    }\n\n    #[test]\n    fn finishing_marks_one_note() {\n")
        edit(work, "crates/notes/tests/numbers.rs", "",
             "#[test]\nfn a_number_parses() {\n    assert_eq!(\"7\".parse::<u8>().unwrap(), 7);\n}\n")
        self.assertEqual(self.sensed(p, 0), "")

        edit(work, LIB, CLEAN_CODE, CLEAN_CODE.replace("x.checked_mul(2)", "x.checked_mul(\"2\")"))
        found = p.rail("sensors", "1", expect=None)
        shown = found["action"]["brief"]
        self.assertIn("cargo clippy did not build the package, so nothing was checked", shown)
        self.assertIn("mismatched types", shown)
        self.assertIn("Nothing was checked: the sensor's command ended with an exit code", shown)

    def test_the_fix_step_commits_the_safe_fixes_and_leaves_the_others(self):
        p, work = self.claimed()
        # `return` and the cast have machine-applicable fixes; `&mut` that is never written through has none.
        edit(work, LIB, TESTS, "pub fn widened(x: u8) -> u64 {\n    return x as u64;\n}\n\n"
                               "fn size(items: &mut [u8]) -> usize {\n    items.len()\n}\n\n"
                               "pub fn total(mut items: Vec<u8>) -> usize {\n    size(&mut items)\n}\n\n" + TESTS)
        shipped = p.rail("advance", "1", expect=3)
        fixed = [s for s in shipped["steps"] if s["step"] == "fix"]
        self.assertEqual(fixed[-1]["detail"], f"changed and committed {LIB}", shipped["steps"])
        self.assertEqual([s["step"].split(":")[0] for s in shipped["steps"] if s.get("result") == "fail"],
                         ["sensors"], shipped["steps"])
        text = p.git("show", "HEAD:" + LIB, cwd=work)
        self.assertIn("pub fn widened(x: u8) -> u64 {\n    u64::from(x)\n}\n", text)
        self.assertIn("fn size(items: &mut [u8]) -> usize {", text)
        self.assertIn("1: formatter and safe fixes", p.git("log", "--format=%s", "main..HEAD", cwd=work))
        self.assertIn("(clippy::needless_pass_by_ref_mut). Sensor rust-lint", shipped["action"]["brief"])

    def test_a_fix_whose_result_fails_the_projects_lint_is_undone(self):
        # The project's own clippy.toml forbids what the fix would write: `sort` on numbers becomes `sort_unstable`.
        p, work = self.claimed(base={"clippy.toml": 'disallowed-methods = ["slice::sort_unstable"]\n'})
        edit(work, LIB, TESTS, "pub fn sorted(mut items: Vec<u8>) -> Vec<u8> {\n    items.sort();\n    items\n}\n\n"
                               "pub fn widened(x: u8) -> u64 {\n    return x as u64;\n}\n\n" + TESTS)
        p.git("add", "-A", cwd=work)
        p.git("commit", "--quiet", "-m", "helpers", cwd=work)
        shipped = p.rail("advance", "1", expect=3)
        fixed = [s for s in shipped["steps"] if s["step"] == "fix"]
        self.assertIn("cargo clippy --fix was undone", fixed[-1]["detail"], shipped["steps"])
        self.assertIn("sort_unstable", fixed[-1]["detail"])
        text = read(os.path.join(work, LIB))
        self.assertIn("    items.sort();\n", text)
        self.assertIn("    return x as u64;\n", text)
        # verify fails for the `return` the change wrote, which clippy's lint part reports
        self.assertEqual([(s["step"], s["detail"]) for s in shipped["steps"] if s.get("result") == "fail"][0],
                         ("verify:crates/notes", "lint: exit 101"))



CLI = "crates/notes-cli/src/main.rs"
UNIT = "    #[test]\n    fn finishing_marks_one_note() {\n"  # the first unit test: new ones go above it
HALVED = "pub fn halved(x: u32) -> u32 {\n    if x % 2 == 1 {\n        return x / 2 + 1;\n    }\n    x / 2\n}\n"
HALVED_TEST = "    #[test]\n    fn an_even_number_halves() {\n        assert_eq!(halved(4), 2);\n    }\n\n"


class Untested(Sample):
    """rust-untested alone: the tests run with coverage on, in each package's folder the change touches."""

    OFF = ("duplication", "complexity", "rust-lint", "rust-semgrep")

    def setUp(self):
        super().setUp()
        if not have("llvm-tools"):
            said = "rust-untested needs the toolchain's llvm-tools on this machine"
            self.fail(said) if STRICT else self.skipTest(said)

    def test_an_added_line_no_test_runs_fails_and_one_a_test_runs_passes(self):
        p, work = self.claimed()
        edit(work, LIB, TESTS, HALVED + "\n" + TESTS)
        edit(work, LIB, UNIT, HALVED_TEST + UNIT)
        brief = self.sensed(p, 3)
        odd = line_of(work, LIB, "        return x / 2 + 1;")
        self.assertIn(f"{LIB}:{odd}: no test ran this line. Sensor rust-untested: Write a test", brief)
        self.assertEqual(brief.count("Sensor rust-untested"), 1, brief)  # the rest of halved ran

        # A test of the odd case runs the line. A test module's own lines are tests: a helper no test calls, and
        # the line after a panic a test expects, fail nothing.
        edit(work, LIB, HALVED_TEST, HALVED_TEST
             + "    #[test]\n    fn an_odd_number_halves_up() {\n        assert_eq!(halved(odd()), 2);\n    }\n\n"
             + "    fn odd() -> u32 {\n        3\n    }\n\n    fn never_called() -> u32 {\n        5\n    }\n\n"
             + "    #[test]\n    #[should_panic(expected = \"no note\")]\n    fn a_missing_note_panics() {\n"
             + "        Notes::default().finish(1).expect(\"no note\");\n        assert_eq!(never_called(), 5);\n    }\n\n")
        # A file a crate takes in only for its tests is a test file.
        edit(work, LIB, TESTS, "#[cfg(test)]\nmod checks;\n\n" + TESTS)
        edit(work, "crates/notes/src/checks.rs", "", "fn spare() -> u32 {\n    1\n}\n\n#[test]\n"
             "fn halving_two_gives_one() {\n    assert_eq!(crate::halved(2), 1);\n}\n")
        self.assertEqual(self.sensed(p, 0), "")

    def test_one_run_of_the_tests_serves_verify_and_the_sensor_at_a_ship(self):
        # A test that writes one line for each run of the tests into the file RUNS names: whether coverage was on.
        counted = ("use std::io::Write;\n\n#[test]\nfn a_run_is_counted() {\n"
                   "    if let Ok(log) = std::env::var(\"RUNS\") {\n"
                   "        let covered = std::env::var(\"LLVM_PROFILE_FILE\").is_ok();\n"
                   "        let how = if covered { \"with coverage\" } else { \"plain\" };\n"
                   "        let mut options = std::fs::OpenOptions::new();\n"
                   "        let mut file = options.create(true).append(true).open(log).unwrap();\n"
                   "        writeln!(file, \"{how}\").unwrap();\n    }\n}\n")
        p, work = self.claimed(base={"crates/notes/tests/counted.rs": counted})
        runs = os.path.join(self.tmp, "runs")
        edit(work, LIB, TESTS, HALVED + "\n" + TESTS)
        edit(work, LIB, UNIT, HALVED_TEST + UNIT)
        failed = p.rail("advance", "1", expect=3, env_extra={"RUNS": runs})
        # verify's tests ran once, with coverage on; the second run is the ticket's own Check: line.
        self.assertEqual(read(runs).splitlines(), ["with coverage", "plain"])
        self.assertEqual([(s["step"], s["detail"]) for s in failed["steps"] if s.get("result") == "fail"],
                         [("sensors", "1 violations: rust-untested")], failed["steps"])
        tests = [s for s in failed["steps"] if s["step"] == "verify:crates/notes" and s["detail"] == "tests"]
        self.assertEqual([(s["result"], s["tests"]["ran"] > 0) for s in tests], [("pass", True)], failed["steps"])
        odd = line_of(work, LIB, "        return x / 2 + 1;")
        self.assertIn(f"{LIB}:{odd}: no test ran this line. Sensor rust-untested: Write a test", failed["action"]["brief"])
        self.assertIn(f"{LIB}:{odd}: no test ran this line. Sensor rust-untested: Write a test", self.sensed(p, 3))

    def test_a_package_at_a_workspaces_root_keeps_its_own_test_run_where_cargo_tests_more_than_it_there(self):
        # `cargo test` at the root of a workspace with a package of its own tests that package alone, unless the
        # workspace names more default members. The sensor measures one package, so it stands for that run alone.
        script = os.path.join(ENGINE, "sensors", "untested_rust.py")

        def served(default_members):
            folder = tempfile.mkdtemp(dir=self.tmp)
            files = {"Cargo.toml": '[package]\nname = "top"\nversion = "0.1.0"\nedition = "2021"\n\n[workspace]\n'
                                   f'members = ["below"]\n{default_members}',
                     "src/lib.rs": "pub fn one() -> u32 {\n    1\n}\n\n#[test]\nfn one_is_one() {\n    assert_eq!(one(), 1);\n}\n",
                     "below/Cargo.toml": '[package]\nname = "below"\nversion = "0.1.0"\nedition = "2021"\n',
                     "below/src/lib.rs": "", ".gitignore": "target/\n"}
            for path, text in files.items():
                edit(folder, path, "", text)
            subprocess.run(["cargo", "generate-lockfile", "--offline"], cwd=folder, check=True, capture_output=True)
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid"]
            for command in (["git", "init", "--quiet", "-b", "main"], ["git", "add", "-A"],
                            [*git, "commit", "--quiet", "-m", "start"]):
                subprocess.run(command, cwd=folder, check=True, capture_output=True)
            edit(folder, "src/lib.rs", "", "\npub fn two() -> u32 {\n    2\n}\n")
            kept = tempfile.mkdtemp(dir=self.tmp)
            done = subprocess.run([sys.executable, script, "--tests"], cwd=folder, capture_output=True, text=True,
                                  env=dict(os.environ, RAIL_BASE="main", RAIL_KEPT=kept))
            return done.returncode, len(os.listdir(kept)), "test result: ok. 1 passed" in done.stdout

        # (the exit code, the reports kept, whether the tests ran)
        self.assertEqual(served('default-members = [".", "below"]\n'), (3, 0, False))
        self.assertEqual(served(""), (0, 1, True))

    def test_a_line_that_is_only_a_closing_brace_is_no_code(self):
        p, work = self.claimed()
        # No test passes the `if` and goes round the loop again, so rustc counts the two closing braces after the
        # return as code that never ran. Each line that holds code ran.
        edit(work, LIB, TESTS, "pub fn first_over(items: &[u32], most: u32) -> Option<u32> {\n    for &x in items {\n"
             "        if x > most {\n            return Some(x);\n        }\n    }\n    None\n}\n\n" + TESTS)
        edit(work, LIB, UNIT, "    #[test]\n    fn the_first_number_over_the_limit_is_found() {\n"
             "        assert_eq!(first_over(&[11], 10), Some(11));\n        assert_eq!(first_over(&[], 10), None);\n"
             "    }\n\n" + UNIT)
        self.assertEqual(self.sensed(p, 0), "")

    def test_a_line_that_is_only_a_string_of_a_table_is_code(self):
        p, work = self.claimed()
        # No test calls the function. A line that holds one string of its table is code no test ran, though it is
        # all commas and brackets once its strings are blanked; the lines that close the table and the function
        # are not.
        edit(work, LIB, TESTS, "pub fn examples() -> [&'static str; 2] {\n    [\n        \"sd before after\",\n"
             "        \"sd -F '((([])))' ''\",\n    ]\n}\n\n" + TESTS)
        brief = self.sensed(p, 3)
        first = line_of(work, LIB, '        "sd before after",')
        for n in (first - 2, first, first + 1):
            self.assertIn(f"{LIB}:{n}: no test ran this line", brief)
        for n in (first + 2, first + 3):
            self.assertNotIn(f"{LIB}:{n}:", brief)

    def test_an_old_line_fails_nothing_and_a_change_to_tests_alone_starts_nothing(self):
        p, work = self.claimed(base={LIB: HALVED + "\n"})
        edit(work, "crates/notes/tests/numbers.rs", "",
             "#[test]\nfn a_number_parses() {\n    assert_eq!(\"7\".parse::<u8>().ok(), Some(7));\n}\n")
        self.assertEqual(self.sensed(p, 0), "")
        build = p.path(".git/rail/cache/rust-untested/@")  # one for the clone's worktrees, outside each of them
        self.assertFalse(os.path.exists(build))

        # The odd case of halved stays untested, and a change that tests the even case only fails nothing.
        edit(work, LIB, UNIT, HALVED_TEST + UNIT)
        self.assertEqual(self.sensed(p, 0), "")
        self.assertTrue(os.path.isdir(os.path.join(build, "debug")))
        self.assertFalse(os.path.exists(os.path.join(work, "target", "rail-untested")))

    def test_two_checkouts_share_one_build_and_each_is_measured_on_its_own_code(self):
        p, one = self.claimed()
        edit(one, LIB, TESTS, HALVED + "\n" + TESTS)
        edit(one, LIB, UNIT, HALVED_TEST + UNIT)
        odd = line_of(one, LIB, "        return x / 2 + 1;")
        self.assertIn(f"{LIB}:{odd}: no test ran this line", self.sensed(p, 3))

        # Another checkout of the clone, as another ticket's worktree is, tests both cases. Its files are older
        # than the build the first one left, which is all cargo looks at before it reuses a build: without the
        # clean it would be measured on the first checkout's code and fail.
        two = os.path.join(self.tmp, "two")
        p.git("worktree", "add", "--quiet", "--detach", two, "main")
        edit(two, LIB, TESTS, HALVED + "\n" + TESTS)
        edit(two, LIB, UNIT, HALVED_TEST
             + "    #[test]\n    fn an_odd_number_halves_up() {\n        assert_eq!(halved(3), 2);\n    }\n\n" + UNIT)
        for folder, _, names in os.walk(os.path.join(two, "crates")):
            for name in names:
                os.utime(os.path.join(folder, name), (1_500_000_000, 1_500_000_000))
        env = dict(os.environ, RAIL_BASE="main", RAIL_ENGINE=ENGINE)
        sensor = [sys.executable, os.path.join(ENGINE, "sensors", "untested_rust.py")]
        done = subprocess.run(sensor, cwd=os.path.join(two, "crates", "notes"), env=env, capture_output=True, text=True)
        self.assertEqual((done.returncode, done.stdout), (0, ""), done.stderr)
        build = p.path(".git/rail/cache/rust-untested/@")
        self.assertEqual(read(os.path.join(build, "rail-checkout")).strip(), os.path.realpath(two))

        # And the first, whose files are older than the second's build, is still measured on its own.
        self.assertIn(f"{LIB}:{odd}: no test ran this line", self.sensed(p, 3))
        self.assertEqual(read(os.path.join(build, "rail-checkout")).strip(), os.path.realpath(one))
        for work in (one, two):
            self.assertFalse(os.path.exists(os.path.join(work, "target", "rail-untested")))

    def test_a_file_no_crate_takes_in_fails_and_a_binary_the_tests_run_counts(self):
        p, work = self.claimed()
        edit(work, "crates/notes/src/lost.rs", "", "pub fn lost() -> u8 {\n    1\n}\n")
        # A file of types only is taken in and holds no line of code.
        edit(work, "crates/notes/src/kinds.rs", "", "pub struct Kind {\n    pub name: String,\n}\n")
        edit(work, LIB, "use std::path::Path;\n", "use std::path::Path;\n\npub mod kinds;\n")
        # The command's new word is run by the integration test, through the binary it starts. A match arm's
        # pattern runs when an earlier word is tried, so the untested arm's body is on lines of its own.
        edit(work, CLI, '        ["list"] => Ok(notes.render()),\n',
             '        ["list"] => Ok(notes.render()),\n        ["count"] => Ok(format!("{}\\n", notes.all().len())),\n'
             '        ["clear"] => {\n            notes.save(path)?;\n            Ok(String::new())\n        }\n')
        edit(work, "crates/notes-cli/tests/cli.rs", "", "\n#[test]\nfn the_notes_are_counted() {\n"
             '    assert_eq!(run(&file("count"), &["count"]).stdout, b"0\\n");\n}\n')
        brief = self.sensed(p, 3)
        self.assertIn("crates/notes/src/lost.rs:1: no test loads this file. Sensor rust-untested", brief)
        clear = line_of(work, CLI, '        ["clear"] => {')
        for n in (clear + 1, clear + 2):
            self.assertIn(f"{CLI}:{n}: no test ran this line. Sensor rust-untested", brief)
        self.assertEqual(brief.count("Sensor rust-untested"), 3, brief)

    def test_tests_that_fail_under_coverage_fail_the_step_and_the_brief_says_what_to_do(self):
        p, work = self.claimed()
        edit(work, LIB, TESTS, HALVED + "\n" + TESTS)
        edit(work, LIB, UNIT, HALVED_TEST.replace("halved(4), 2", "halved(4), 3") + UNIT)
        found = p.rail("sensors", "1", expect=3)
        self.assertEqual([(s.get("result"), s.get("detail")) for s in found["steps"]],
                         [("fail", "rust-untested: the tests failed with coverage on")])
        shown = found["action"]["brief"]
        self.assertIn("The tests failed with coverage on, so nothing was measured. They ran as: cargo test --locked"
                      " -p notes@", shown)
        self.assertIn("an_even_number_halves", shown)
        self.assertIn("The project's tests failed when this sensor ran them with coverage on", shown)

    def test_a_project_with_a_verify_of_its_own_is_measured_by_the_tests_its_entry_names(self):
        # A test target that fails on every run stands for the end-to-end tests a project's own verify leaves out.
        far = "#[test]\nfn the_far_end_answers() {\n    panic!(\"no far end on this machine\");\n}\n"
        own = "cargo test --locked -p notes --lib --test file"
        p, work = self.claimed(base={"crates/notes/tests/far.rs": far},
                               entry=f'\n[[projects]]\nname = "crates/notes"\nverify = "{own}"\ntests = "{own}"\n')
        edit(work, LIB, TESTS, HALVED + "\n" + TESTS)
        edit(work, LIB, UNIT, HALVED_TEST + UNIT)
        brief = self.sensed(p, 3)
        # The line no test runs is found, by a run that left the failing target out as the project's verify does.
        odd = line_of(work, LIB, "        return x / 2 + 1;")
        self.assertIn(f"{LIB}:{odd}: no test ran this line. Sensor rust-untested: Write a test", brief)
        self.assertEqual(brief.count("Sensor rust-untested"), 1, brief)
        self.assertNotIn("the_far_end_answers", brief)
