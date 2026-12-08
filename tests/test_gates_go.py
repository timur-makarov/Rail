"""The Go profile's gates with the real tools: the `go-lint` sensor (golangci-lint with Rail's settings), the fix
step (six linters' fixes, then gofumpt) and the `go-untested` sensor (go test with coverage), on a copy of
tests/projects/go. A test is skipped where go or golangci-lint
is missing, and fails there under `python3 tests/run.py --languages`."""

import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import FAKE, RailTest, ticket  # noqa: E402

SAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects", "go")
STRICT = os.environ.get("RAIL_LANGUAGES") == "1"

# Rail's other sensors would each run their tool at every step here; this file is about go-lint, the fix step and
# go-untested, each with the others off. Nothing calls the code it plants, which is go-dead's finding
# (test_gates_shared), and no test runs it, which is go-untested's (Untested, below).
OFF = '"duplication", "complexity", "go-dead"'
CONFIG = f"""sensors_off = [{OFF}, "go-untested"]

[commands]
verify = ""
timeout_secs = 300

[review]
command = "python3 {FAKE}"

[consult]
command = "python3 {FAKE} --consult"
"""

# One finding of each family of the set, by the linter that names it.
PLANTED = '''package notes

import (
	"crypto/md5"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
)

// Kind is a kind of note.
type Kind int

// The kinds of note.
const (
	Plain Kind = iota
	Urgent
)

// Forget removes a file.
func Forget(name string) {
	os.Remove(name)
}

// Text is the value as a string.
func Text(v any) string {
	return v.(string)
}

func spare() int { return 1 }

func prefixed(title, prefix string, times int) string {
	title = strings.TrimSpace(title)
	return strings.Repeat(prefix, 2) + title
}

// Tagged prefixes a title.
func Tagged(title string) string { return prefixed(title, "#", 1) }

// Marked prefixes a title too.
func Marked(title string) string { return prefixed(title, "!", 2) }

// Label says the count.
func Label(n int) string { return fmt.Sprintf("%d notes", "n") }

// Shout makes a title loud.
func Shout(title string) string {
	strings.ToUpper(title)
	return title
}

// Sum is a digest of the text.
func Sum(text string) string {
	digest := md5.Sum([]byte(text))
	return hex.EncodeToString(digest[:])
}

// Ended says whether reading stopped at the end.
func Ended(err error) bool { return err == io.EOF }

// Fetch reads a page.
func Fetch(url string) (int, error) {
	response, err := http.Get(url)
	if err != nil {
		return 0, err
	}
	return response.StatusCode, nil
}

// Check passes on the error it was given.
func Check(read func() error) error {
	if err := read(); err != nil {
		return nil
	}
	return errors.New("read nothing")
}

// Word names a kind.
func Word(k Kind) string {
	switch k {
	case Plain:
		return "plain"
	}
	return ""
}

// Find finds nothing.
func Find() (*Note, error) { return nil, nil }

// Count counts to n.
func Count(n int) int {
	total := 0
	for i := 0; i < n; i++ {
		total++
	}
	return int(total)
}

// Length is n.
func Length(len int) int { return len }
'''
FAMILIES = ("errcheck", "forcetypeassert", "unused", "unparam", "govet", "staticcheck", "gosec", "errorlint",
            "noctx", "bodyclose", "nilerr", "exhaustive", "nilnil", "modernize", "unconvert", "predeclared")

# The same functions, written as the set asks.
CLEAN = '''package notes

import (
	"context"
	"crypto/sha256"
	"encoding/hex"
	"errors"
	"fmt"
	"io"
	"net/http"
	"os"
	"strings"
)

// Kind is a kind of note.
type Kind int

// The kinds of note.
const (
	Plain Kind = iota
	Urgent
)

// Forget removes a file.
func Forget(name string) error {
	return os.Remove(name)
}

// Text is the value as a string, if it is one.
func Text(v any) (string, bool) {
	text, ok := v.(string)
	return text, ok
}

func prefixed(title, prefix string) string {
	title = strings.TrimSpace(title)
	return strings.Repeat(prefix, 2) + title
}

// Tagged prefixes a title.
func Tagged(title string) string { return prefixed(title, "#") }

// Marked prefixes a title too.
func Marked(title string) string { return prefixed(title, "!") }

// Label says the count.
func Label(n int) string { return fmt.Sprintf("%d notes", n) }

// Shout makes a title loud.
func Shout(title string) string {
	return strings.ToUpper(title)
}

// Sum is a digest of the text.
func Sum(text string) string {
	digest := sha256.Sum256([]byte(text))
	return hex.EncodeToString(digest[:])
}

// Ended says whether reading stopped at the end.
func Ended(err error) bool { return errors.Is(err, io.EOF) }

// Fetch reads a page.
func Fetch(ctx context.Context, url string) (status int, err error) {
	request, err := http.NewRequestWithContext(ctx, http.MethodGet, url, nil)
	if err != nil {
		return 0, err
	}
	response, err := http.DefaultClient.Do(request)
	if err != nil {
		return 0, err
	}
	defer func() { err = errors.Join(err, response.Body.Close()) }()
	return response.StatusCode, nil
}

// Check passes on the error it was given.
func Check(read func() error) error {
	if err := read(); err != nil {
		return err
	}
	return errors.New("read nothing")
}

// Word names a kind.
func Word(k Kind) string {
	switch k {
	case Plain:
		return "plain"
	case Urgent:
		return "urgent"
	}
	return ""
}

// Find finds nothing.
func Find() (*Note, error) { return nil, ErrNoTitle }

// Count counts to n.
func Count(n int) int {
	total := 0
	for range n {
		total++
	}
	return total
}

// Length is n.
func Length(n int) int { return n }
'''

# What only the linters left out of the set would report: a magic number, a TODO, a global, an init, a comment with
# no full stop, an error made on the spot, a line over 120 characters, a file opened by a variable's name (gosec's
# G304), and a request to an address from the environment (G704).
LEFT_OFF = '''package notes

import (
	"errors"
	"net/http"
	"os"
)

var started = false

func init() { started = true }

// TODO: say more
func Twice(n int) int {
	x := n * 7
	return x
}

// Opened reads the named file
func Opened(name string) ([]byte, error) {
	return os.ReadFile(name)
}

// Failed is an error
func Failed() error { return errors.New("failed") }

// AVeryLongFunctionNameThatGoesOnAndOnAndOnSoThatTheLineIsLongerThanAnyLimitOfLengthWouldEverAllow says nothing much at all.
func AVeryLongFunctionNameThatGoesOnAndOnAndOnSoThatTheLineIsLongerThanAnyLimitOfLengthWouldEverAllow() bool { return started }

// Remote asks the server the environment names.
func Remote() (*http.Request, error) {
	return http.NewRequestWithContext(context.Background(), http.MethodGet, os.Getenv("NOTES_URL"), nil)
}
'''.replace('import (\n', 'import (\n\t"context"\n')

# For the fix step: a loop modernize rewrites to the module's Go (1.22: range over an int, never 1.25's
# WaitGroup.Go), a copy of a loop variable copyloopvar drops, a comparison with false staticcheck rewrites, and a
# comparison of errors whose fix is errorlint's, which the step does not apply.
FIXABLE = '''package notes

import (
	"io"
	"sync"
)

// Each runs do once for each number below n, at once, and waits for them all.
func Each(n int, do func(int)) {
	var wait sync.WaitGroup
	for i := 0; i < n; i++ {
		wait.Add(1)
		go func() {
			defer wait.Done()
			do(i)
		}()
	}
	wait.Wait()
}

// Later gives a function for each title that returns it.
func Later(titles []string) []func() string {
	var all []func() string
	for _, title := range titles {
		title := title
		all = append(all, func() string { return title })
	}
	return all
}

// Open says whether a note is still to do.
func Open(note Note) bool { return note.Done == false }

// Ended says whether reading stopped at the end.
func Ended(err error) bool { return err == io.EOF }
'''
# A command that prints the file it is given, and says what it read; and one that runs its input in a shell.
CAT = '''// Command cat prints the file it is given.
package main

import (
	"fmt"
	"log"
	"os"
	"path/filepath"
)

func main() {
	name := filepath.Clean(os.Args[1])
	data, err := os.ReadFile(name)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	log.Printf("read %q", name)
	fmt.Print(string(data))
}
'''
SHELL = '''// Command shell runs its input in a shell.
package main

import (
	"context"
	"fmt"
	"os"
	"os/exec"
)

func main() {
	out, err := exec.CommandContext(context.Background(), "sh", "-c", os.Args[1]).Output()
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(2)
	}
	fmt.Print(string(out))
}
'''
OLD_LOOP = '''package notes

// Total counts to n, the old way.
func Total(n int) int {
	total := 0
	for i := 0; i < n; i++ {
		total++
	}
	return total
}
'''


def step(answer, name):
    return [s for s in answer["steps"] if s["step"].split(":")[0] == name][-1]


class GoGate(RailTest):
    config = CONFIG

    def setUp(self):
        super().setUp()
        missing = [tool for tool in ("go", "golangci-lint") if shutil.which(tool) is None]
        if missing:
            said = f"the Go gates need {', '.join(missing)} on this machine"
            self.fail(said) if STRICT else self.skipTest(said)

    def claimed(self, files=None):
        """The sample with `files` added on the base branch, and ticket 1 claimed on it."""
        p = self.fixture("go", config=self.config, sensors=True, tree=SAMPLE, files=files or {})
        p.add(ticket("Count notes", scope=("internal/**", "cmd/**"), check="test -f go.mod"))
        p.rail("next")
        return p

    def sensors(self, p, expect):
        answer = p.rail("sensors", "1", expect=expect)
        return answer["action"]["brief"] if expect else ""


class GoGates(GoGate):
    def test_each_family_on_an_added_line_fails_and_names_its_linter_and_the_same_code_written_right_passes(self):
        p = self.claimed()
        p.write("internal/notes/plant.go", PLANTED, base=p.worktree("1"))
        brief = self.sensors(p, 3)
        self.assertIn("Sensor go-lint", brief)
        for linter in FAMILIES:
            self.assertIn(f"internal/notes/plant.go:", brief)
            self.assertIn(f"({linter})", brief, linter)
        p.write("internal/notes/plant.go", CLEAN, base=p.worktree("1"))
        self.sensors(p, 0)

    def test_old_lines_fail_nothing_and_the_projects_own_settings_loosen_nothing(self):
        own = 'version: "2"\nlinters:\n  default: none\n  exclusions:\n    paths: [".*"]\n'
        p = self.claimed({"internal/notes/plant.go": PLANTED, ".golangci.yml": own})
        work = p.worktree("1")
        added = "\n// Again is the title twice.\nfunc Again(title string) string { return title + title }\n"
        with open(os.path.join(work, "internal/notes/plant.go"), "a") as f:
            f.write(added)
        self.sensors(p, 0)
        with open(os.path.join(work, "internal/notes/plant.go"), "a") as f:
            f.write("\n// Drop removes a file.\nfunc Drop(name string) {\n\tos.Remove(name)\n}\n")
        brief = self.sensors(p, 3)
        self.assertIn("(errcheck)", brief)
        for linter in ("nilnil", "exhaustive", "unparam", "errorlint"):  # the old code's findings
            self.assertNotIn(f"({linter})", brief)

    def test_a_suppression_hides_nothing(self):
        p = self.claimed()
        work = p.worktree("1")
        # The sensor itself reports a //nolint that names no linter or gives no reason, on the line it hides.
        p.write("internal/notes/text.go", "package notes\n\n// Text is the value as a string.\n"
                "func Text(v any) string {\n\treturn v.(string) //nolint\n}\n", base=work)
        self.assertIn("internal/notes/text.go:5:", self.sensors(p, 3))
        # golangci-lint can't be told to ignore one that does both: the profile's rule fails the ship before any
        # check runs.
        p.write("internal/notes/text.go", "package notes\n\n// Text is the value as a string.\n"
                "func Text(v any) string {\n\treturn v.(string) //nolint:forcetypeassert,errcheck // strings only\n}\n",
                base=work)
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "rules")["result"], "fail", failed["steps"])
        self.assertIn("no-new-go-suppressions", failed["action"]["brief"])

    def test_the_linters_left_out_report_nothing(self):
        p = self.claimed()
        p.write("internal/notes/off.go", LEFT_OFF, base=p.worktree("1"))
        self.sensors(p, 0)

    def test_a_command_that_opens_the_file_it_is_given_passes_and_one_that_runs_its_input_in_a_shell_fails(self):
        # gosec's taint rules G703 (the path) and G706 (a log line with it, quoted) report this program; the set
        # leaves them out, as it leaves out G304. A command run with its input is G204's, once.
        p = self.claimed()
        work = p.worktree("1")
        p.write("cmd/cat/main.go", CAT, base=work)
        self.sensors(p, 0)
        p.write("cmd/shell/main.go", SHELL, base=work)
        brief = self.sensors(p, 3)
        self.assertIn("cmd/shell/main.go:", brief)
        self.assertIn("G204", brief)
        self.assertNotIn("G702", brief)  # the same command by taint analysis: G204 has said it
        self.assertNotIn("cmd/cat/main.go", brief)

    def test_the_fix_step_applies_the_six_fixers_to_the_change_only_and_never_past_the_modules_go(self):
        p = self.claimed({"internal/notes/old.go": OLD_LOOP})
        work = p.worktree("1")
        p.write("internal/notes/fixable.go", FIXABLE, base=work)
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "fix")["detail"], "changed and committed internal/notes/fixable.go")
        self.assertEqual(step(failed, "verify")["result"], "pass", failed["steps"])  # the fixed code passes verify
        self.assertEqual(step(failed, "sensors")["result"], "fail", failed["steps"])
        brief = failed["action"]["brief"]
        self.assertIn("(errorlint)", brief)  # a fix the step does not apply: the finding is still reported
        for linter in ("modernize", "copyloopvar", "staticcheck"):
            self.assertNotIn(f"({linter})", brief)
        fixed = subprocess.run(["git", "show", "HEAD:internal/notes/fixable.go"], cwd=work, capture_output=True,
                               text=True, check=True).stdout
        self.assertIn("for i := range n {", fixed)
        self.assertNotIn("wait.Go(", fixed)        # Go 1.25's, and the module says go 1.22
        self.assertNotIn("title := title", fixed)
        self.assertIn("return !note.Done", fixed)
        self.assertIn("err == io.EOF", fixed)
        log = subprocess.run(["git", "log", "--format=%s", "--name-only", "main..HEAD"], cwd=work, capture_output=True,
                             text=True, check=True).stdout
        self.assertIn("1: formatter and safe fixes\n\ninternal/notes/fixable.go\n", log)
        with open(os.path.join(work, "internal/notes/old.go")) as f:
            self.assertEqual(f.read(), OLD_LOOP)  # in the same package, outside the change: put back


# A method of the store that no test runs, with what is no code inside it: a comment, a blank line, closing braces.
OPEN = """
// Open counts the notes not done yet.
func (s *Store) Open() int {
	s.mu.Lock()
	defer s.mu.Unlock()
	open := 0
	for _, note := range s.items {
		// A note done is not counted.

		if !note.Done {
			open++
		}
	}
	return open
}
"""
OPEN_TEST = """package notes

import "testing"

func TestANoteDoneIsNotOpen(t *testing.T) {
	var store Store
	_, _ = store.Add("write the report")
	_, _ = store.Add("send it")
	store.Finish(1)
	if store.Open() != 1 {
		t.Fatalf("got %d open", store.Open())
	}
}
"""
LABELS = """// Package labels makes titles loud.
package labels

import "strings"

// Shout is the title in capitals.
func Shout(title string) string {
	return strings.ToUpper(title) + "!"
}
"""


def numbers(text, tail, *lines):
    """The numbers of the lines of `text`'s last `tail` lines that are, stripped, one of `lines`."""
    first = text.count("\n") - tail
    return [n for n, line in enumerate(text.splitlines(), 1) if n > first and line.strip() in lines]


def append(work, path, text):
    with open(os.path.join(work, path), "a") as f:
        f.write(text)
    with open(os.path.join(work, path)) as f:
        return f.read()


# Writes one line for each run of the package's tests into the file RUNS names: the coverage mode of the run.
COUNTED = """package notes

import (
	"os"
	"testing"
)

// TestMain counts the runs of the tests.
func TestMain(m *testing.M) {
	if log := os.Getenv("RUNS"); log != "" {
		mode := testing.CoverMode()
		if mode == "" {
			mode = "plain"
		}
		if f, err := os.OpenFile(log, os.O_APPEND|os.O_CREATE|os.O_WRONLY, 0o600); err == nil {
			_, _ = f.WriteString(mode + "\\n")
			_ = f.Close()
		}
	}
	os.Exit(m.Run())
}
"""


class Untested(GoGate):
    config = CONFIG.replace(f'[{OFF}, "go-untested"]', f'[{OFF}, "go-lint", "go-semgrep"]')

    def test_one_run_of_the_tests_serves_verify_and_the_sensor_at_a_ship(self):
        p = self.claimed(files={"internal/notes/counted_test.go": COUNTED})
        work, runs = p.worktree("1"), os.path.join(self.tmp, "runs")
        text = append(work, "internal/notes/store.go", OPEN)
        failed = p.rail("advance", "1", expect=3, env_extra={"RUNS": runs})
        # One run, with the race detector as verify runs the tests and with coverage on for the sensor, which
        # reports the lines it reports when it runs the tests itself.
        with open(runs) as f:
            self.assertEqual(f.read().splitlines(), ["atomic"])
        self.assertEqual([(s["step"], s["detail"]) for s in failed["steps"] if s.get("result") == "fail"],
                         [("sensors", "8 violations: go-untested")], failed["steps"])
        tests = [s for s in failed["steps"] if s["step"] == "verify:root" and s["detail"] == "tests"]
        self.assertEqual([(s["result"], s["tests"]["ran"] > 0) for s in tests], [("pass", True)], failed["steps"])
        body = numbers(text, OPEN.count("\n"), "func (s *Store) Open() int {", "s.mu.Lock()", "defer s.mu.Unlock()",
                       "open := 0", "for _, note := range s.items {", "if !note.Done {", "open++", "return open")
        self.assertEqual(self.found(failed["action"]["brief"]), [("internal/notes/store.go", n) for n in body])
        self.assertEqual(self.found(self.sensors(p, 3)), self.found(failed["action"]["brief"]))

    def found(self, brief):
        """[(path, line)] of go-untested's findings in a brief."""
        return [(line.split(":")[0], int(line.split(":")[1])) for line in brief.splitlines()
                if ": no test ran this line. Sensor go-untested: Write a test that runs the line. Delete a line" in line
                or ": no test loads this file. Sensor go-untested: Write a test that runs the line." in line]

    def test_an_added_line_no_test_runs_fails_and_a_test_that_runs_it_passes(self):
        p = self.claimed()
        work = p.worktree("1")
        text = append(work, "internal/notes/store.go", OPEN)
        brief = self.sensors(p, 3)
        self.assertIn(": no test ran this line. Sensor go-untested", brief)
        # Every line of the method that holds code, and none of its comment, blank line or lone braces. The `func`
        # line starts the method's coverage block in an older Go, and not in Go 1.27: either is right.
        func = numbers(text, OPEN.count("\n"), "func (s *Store) Open() int {")
        body = numbers(text, OPEN.count("\n"), "s.mu.Lock()", "defer s.mu.Unlock()", "open := 0",
                       "for _, note := range s.items {", "if !note.Done {", "open++", "return open")
        self.assertIn(self.found(brief), [[("internal/notes/store.go", n) for n in lines] for lines in (func + body, body)])
        p.write("internal/notes/open_test.go", OPEN_TEST, base=work)
        self.sensors(p, 0)

    def test_a_line_only_another_packages_test_runs_counts_as_run(self):
        p = self.claimed()
        work = p.worktree("1")
        append(work, "internal/notes/store.go", OPEN)
        with open(os.path.join(work, "internal/api/api.go")) as f:
            api = f.read()
        p.write("internal/api/api.go", api.replace("\t\tanswer(w, http.StatusOK, store.All())",
                                                   '\t\tw.Header().Set("Open", strconv.Itoa(store.Open()))\n'
                                                   "\t\tanswer(w, http.StatusOK, store.All())"), base=work)
        self.sensors(p, 0)  # internal/notes has no test of Open; internal/api's tests run it

    def test_an_old_line_no_test_runs_fails_nothing(self):
        p = self.claimed({"internal/notes/open.go": "package notes\n" + OPEN})
        work = p.worktree("1")
        append(work, "internal/notes/open.go", "\n// Count is how many notes there are.\n"
               "func (s *Store) Count() int { return len(s.All()) }\n")
        p.write("internal/notes/count_test.go", "package notes\n\nimport \"testing\"\n\n"
                "func TestNoNotes(t *testing.T) {\n\tif (&Store{}).Count() != 0 {\n\t\tt.Fatal(\"not empty\")\n"
                "\t}\n}\n", base=work)
        self.sensors(p, 0)

    def test_a_new_package_no_test_loads_fails_and_what_no_test_can_run_here_fails_nothing(self):
        p = self.claimed()
        work = p.worktree("1")
        p.write("internal/labels/labels.go", LABELS + "\n// Nothing does nothing.\nfunc Nothing() {}\n", base=work)
        # A file the build leaves out on this machine, a generated one, an empty function (above), and a line of
        # func main, which no test can call.
        p.write("internal/labels/made.go", "// Code generated by hand. DO NOT EDIT.\n\n" + LABELS.replace(
            "Shout", "Made"), base=work)
        p.write("internal/labels/open_windows.go", LABELS.split("import")[0].replace("// Package labels makes titles"
                " loud.\n", "") + "// Quiet is the title as it is.\nfunc Quiet(title string) string {\n\treturn"
                " title\n}\n", base=work)
        with open(os.path.join(work, "cmd/notes/main.go")) as f:
            main = f.read()
        p.write("cmd/notes/main.go", main.replace("func main() {\n", "func main() {\n\tlog.SetFlags(0)\n")
                .replace('\t"io"\n', '\t"io"\n\t"log"\n'), base=work)
        brief = self.sensors(p, 3)
        # Line 7 is Shout's `func` line, which only an older Go counts (above).
        self.assertIn(self.found(brief), [[("internal/labels/labels.go", 7), ("internal/labels/labels.go", 8)],
                                          [("internal/labels/labels.go", 8)]])

    def test_a_line_that_only_hands_an_error_up_is_no_finding_and_one_that_wraps_it_is(self):
        p = self.claimed()
        work = p.worktree("1")
        save = ("package notes\n\nimport (\n\t\"encoding/json\"\n\t\"fmt\"\n\t\"io\"\n)\n\n"
                "// Save writes the notes as JSON.\nfunc (s *Store) Save(w io.Writer) (int, error) {\n"
                "\tdata, err := json.Marshal(s.All())\n\tif err != nil {\n\t\treturn 0, err\n\t}\n"
                "\tif _, err := w.Write(data); err != nil {\n\t\treturn 0, fmt.Errorf(\"save: %w\", err)\n\t}\n"
                "\treturn len(data), nil\n}\n")
        p.write("internal/notes/save.go", save, base=work)
        p.write("internal/notes/save_test.go", "package notes\n\nimport (\n\t\"bytes\"\n\t\"testing\"\n)\n\n"
                "func TestSave(t *testing.T) {\n\tvar out bytes.Buffer\n"
                "\tif n, err := (&Store{}).Save(&out); err != nil || n != out.Len() {\n\t\tt.Fatal(n, err)\n"
                "\t}\n}\n", base=work)
        # Neither return of an error ran. The first is `return 0, err` alone under its check, which is no
        # logic and guards a call that cannot fail here; the second builds a message, which is code.
        self.assertEqual(self.found(self.sensors(p, 3)), [("internal/notes/save.go", n) for n in numbers(
            save, save.count("\n"), 'return 0, fmt.Errorf("save: %w", err)')])

    def test_a_change_to_test_files_only_starts_nothing(self):
        p = self.claimed()
        # A test that fails: had the sensor run the tests, it could not have passed.
        p.write("internal/notes/open_test.go", "package notes\n\nimport \"testing\"\n\n"
                "func TestNothing(t *testing.T) {\n\tt.Fatal(\"fails\")\n}\n", base=p.worktree("1"))
        self.sensors(p, 0)

    def test_tests_that_fail_under_coverage_fail_the_step_and_the_brief_says_what_to_do(self):
        p = self.claimed()
        work = p.worktree("1")
        with open(os.path.join(work, "internal/notes/store.go")) as f:
            store = f.read()
        p.write("internal/notes/store.go", store.replace("Title: title}", "Title: title, Done: true}"), base=work)
        answer = p.rail("sensors", "1", expect=3)
        self.assertEqual([(s.get("status"), s.get("result"), s.get("detail")) for s in answer["steps"][-1:]],
                         [("ran", "fail", "go-untested: the tests failed with coverage on")], answer["steps"])
        self.assertIn("The tests failed with coverage on, so nothing was measured. They ran as: go test ./...",
                      answer["action"]["brief"])
        self.assertIn("The project's tests failed when this sensor ran them with coverage on", answer["action"]["brief"])

    def test_a_project_with_a_verify_of_its_own_is_measured_by_the_tests_its_entry_names(self):
        # A package whose test fails on every run stands for the end-to-end tests a project's own verify leaves out.
        far = 'package far\n\nimport "testing"\n\nfunc TestTheFarEndAnswers(t *testing.T) {\n\tt.Fatal("no far end")\n}\n'
        own = "go test -race ./internal/notes/... ./internal/api/... ./cmd/..."
        self.config = self.config + f'\n[[projects]]\nname = "root"\nverify = "{own}"\ntests = "{own}"\n'
        p = self.claimed({"internal/far/far_test.go": far})
        work = p.worktree("1")
        text = append(work, "internal/notes/store.go", OPEN)
        brief = self.sensors(p, 3)
        body = numbers(text, OPEN.count("\n"), "s.mu.Lock()", "defer s.mu.Unlock()", "open := 0",
                       "for _, note := range s.items {", "if !note.Done {", "open++", "return open")
        self.assertEqual([found for found in self.found(brief) if found[1] in body],
                         [("internal/notes/store.go", n) for n in body])
        self.assertNotIn("TestTheFarEndAnswers", brief)
        p.write("internal/notes/open_test.go", OPEN_TEST, base=work)
        self.sensors(p, 0)


class UntestedReader(unittest.TestCase):
    """What a Go older than 1.22 writes: no block at all for a package with no test file."""

    def test_a_package_the_profile_names_no_block_of_has_each_code_line_of_its_functions_reported(self):
        if shutil.which("go") is None:
            self.fail("go is missing") if STRICT else self.skipTest("go is missing")
        sys.path.insert(0, os.path.join(os.path.dirname(SAMPLE), "..", "..", "engine", "sensors"))
        import untested_go
        with tempfile.TemporaryDirectory() as folder:
            shutil.copytree(SAMPLE, folder, dirs_exist_ok=True)
            os.makedirs(os.path.join(folder, "internal", "labels"))
            with open(os.path.join(folder, "internal", "labels", "labels.go"), "w") as f:
                f.write(LABELS.replace("+ \"!\"", "+\n\t\t\"!\" // a comment\n\n\t// and another")
                        + "\n// Nothing does nothing.\nfunc Nothing() {}\n")
            here = os.getcwd()
            os.chdir(folder)
            try:
                found = untested_go.hits(["internal/labels/labels.go", "internal/notes/store.go"],
                                         {"internal/notes/store.go": {30: True, 31: False}})
            finally:
                os.chdir(here)
        self.assertEqual(found, {"internal/labels/labels.go": {7: 0, 8: 0, 9: 0},
                                 "internal/notes/store.go": {30: 1, 31: 0}})
