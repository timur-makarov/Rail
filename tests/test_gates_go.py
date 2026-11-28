"""The Go profile's gates with the real tools: the `go-lint` sensor (golangci-lint with Rail's settings) and the fix
step (six linters' fixes, then gofumpt), on a copy of tests/projects/go. A test is skipped where go or golangci-lint
is missing, and fails there under `python3 tests/run.py --languages`."""

import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import FAKE, RailTest, ticket  # noqa: E402

SAMPLE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "projects", "go")
STRICT = os.environ.get("RAIL_LANGUAGES") == "1"

# Rail's other sensors would each run their tool at every step here; this file is about go-lint and the fix
# step. Nothing calls the code it plants, which is go-dead's finding (test_gates_shared).
CONFIG = f"""sensors_off = ["duplication", "complexity", "go-dead"]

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


class GoGates(RailTest):
    def setUp(self):
        super().setUp()
        missing = [tool for tool in ("go", "golangci-lint") if shutil.which(tool) is None]
        if missing:
            said = f"the Go gates need {', '.join(missing)} on this machine"
            self.fail(said) if STRICT else self.skipTest(said)

    def claimed(self, files=None):
        """The sample with `files` added on the base branch, and ticket 1 claimed on it."""
        p = self.fixture("go", config=CONFIG, sensors=True, tree=SAMPLE, files=files or {})
        p.add(ticket("Count notes", scope=("internal/**", "cmd/**"), check="test -f go.mod"))
        p.rail("next")
        return p

    def sensors(self, p, expect):
        answer = p.rail("sensors", "1", expect=expect)
        return answer["action"]["brief"] if expect else ""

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
