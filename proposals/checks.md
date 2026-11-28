# Checks before review: what could be built

This page is a proposal. None of it is implemented. It is written for a project where models write the code,
read it, write the tickets and review the changes, and people set the direction and take the acts that can't
be undone. For such a project it lists what should be checked while a ticket is built and when it ships, the
tools that do it with their settings, which tests count, and what is then left for the reviewer and for the
sweep. Status: written 2026-11-28. A line marked (run) was tried that day on real repositories with the
versions named; (read) comes from a tool's or a model's own documentation; (reported) is someone else's
measurement, with its source named. Everything else was not tried. `proposals/licensed-tools.md` covers the
tools whose terms ask something of a project: which Rail fetches and switches on, and which a project adds.

## The aim

A review run is the most expensive check Rail has and the least repeatable one. It should be spent on what
nothing else can decide. So each question about a change gets the cheapest thing that can answer it:

| The question | What answers it |
|---|---|
| Is it formatted; is there a safe fix | The engine applies it. Nobody is told |
| Types, lint, dead code, duplication, import cycles, unused dependencies, secrets, known holes in dependencies | A tool, on what the change adds, while the work is under way and again at ship |
| Is the change tested | Facts the engine produces: the new tests fail on the old code, a test runs each added line, a changed line breaks a test |
| Is the contract met | The `Check:` lines, written by a run that did not write the code |
| Was a check weakened; does the reason on a marker hold | The triage step: a fresh run and a closed question |
| Is the logic right; is it safe | The reviewer and the security seat |
| Is the design right, inside a ticket and across tickets | The sweep |

Whether this works shows in numbers `rail stats` already has: `caused a fix ticket` and `reverted afterwards`
(what got past everything), `shipped on the first try`, `STEPS THAT FAILED`, and the review's cost for each
merged ticket. One number is missing: the first review's findings by what they are about (part 14). The aim is
met when those findings are about logic and security and nothing else.

## What changes when machines write and read the code

Most settings of a linter were chosen for a person's eye and a person's patience. With no person reading, ten
rules follow. The settings and the workflow below are these rules applied.

1. **A fact is better than a sentence.** Something a model must know or do can be carried four ways: a fact
   the engine produces, a fact a tool produces, a fresh run that answers one closed question, or a line of
   text in a brief. The first that can carry it does. A line of text is the last resort, because nothing shows
   whether it was followed.
2. **What a tool can fix safely is fixed, never reported.** A formatter's output and a linter's safe fixes are
   applied by the engine. A worker's turn spent on a quote style is wasted.
3. **No rule exists for a reader's taste.** Line length, the order of imports, the style of names, of
   docstrings and of comments, magic numbers, blank lines: off. What a model reads better stays on, and three
   things were measured to matter to a model: names (renaming identifiers cost a model 18.6 points on a code
   task, reported), types (below), and comments that are wrong (reported to hurt; an outdated one hurts
   mildly).
4. **Types are as strict as the language allows.** A type is documentation that a tool keeps true. `any` and
   its relatives are off limits, and so is what stops a tool from following the code: `eval`, `exec`, an
   import whose name is computed.
5. **A suppression is a finding.** The tools are run so that an inline `noqa`, `nolint`, `allow` or
   `eslint-disable` hides nothing. The one way to say "the tool is wrong here" is Rail's `SENSOR(NN): why`
   comment, which a run that did not write the change judges (`rail docs sensors`).
6. **No absolute limit on anything that is a matter of degree.** "At most 15 branches" is a taste. "This
   function has more branches than it had on the base" is a fact. Complexity, duplication and dead code are
   compared with the base, and the base's numbers are worked out from the base's commit, never read from a
   file the change could edit.
7. **A change cannot loosen its own checks.** Each tool's settings are read from the base branch, and a change
   to them is a person's to merge. This is how sensors already work.
8. **Whoever wrote the work did not write its check.** A test the worker wrote next to its own code shows what
   the code does, which is not what it should do. The part on tests applies this.
9. **A rule earns its place with numbers and loses it the same way.** A rule may fail a ship when, on past
   commits, it fires on few of them and most of what it reports is real. A rule that is answered with a marker
   more often than it is fixed is switched off. Every other finding is recorded and fails nothing.
10. **Tools are pinned, and a new version is a ticket.** A linter's upgrade changes what fails. The ticket
    that moves the version runs the new one over past commits first.

Three effects follow from rules 2 and 9, and the tables below use these words. A finding is **fixed** (the
engine changes the file), it **blocks** (the ship fails, and the worker fixes the line or answers it with a
marker), or it is **recorded** (it goes into the journal for the sweep and the reviewer's brief, and fails
nothing).

## What already works

- **A ship runs its steps in a fixed order** and CI repeats them (`rail docs loop`): the ticket's own lint,
  scope, structure rules, size, `verify`, the `Check:` lines, sensors, the product's driving checks.
- **Each of four languages has a profile** with `setup` and `verify`: a format check, lint, types, tests, and
  an audit when the lockfile changes (`rail docs languages`). `rail init` writes the secret scan.
- **A sensor fails only on lines the change adds**, reads its settings from the base branch, and has the
  `SENSOR(NN)` marker with a judge (`rail docs sensors`). None is on by default.
- **Structure rules are text matches on added lines**, and each profile forbids its language's suppression
  markers and skipped tests (`rail docs rules`).
- **Three things already test the tests.** The `Check:` lines are run on the base before the work, so a
  contract that was green all along is known. The base's version of an edited test file is run against the new
  code, and a failure raises the triage question `old-test`. A command that both passed and failed on the same
  code is a flake (`rail docs triage`, `rail docs retries`).
- **The sweep turns what reviews found into checks**: a reviewer names the check that would have caught a
  finding, and the sweep files one ticket "make it a check" for each kind (`rail docs sweep`).
- **Hooks run in an unattended worker.** The guard reads each Bash command, and the Stop hook saves the work
  (`rail docs guards`).

## What would be built

### 1. A write outside the ticket's scope is refused when it is made

Today `scope` is a ship step, so a worker learns at the end that a file it spent an hour on was not its to
change.

- **Build:** a PreToolUse hook on the edit tools that denies a write to a path outside the ticket's
  `scope_paths`, with the reason and the paths that are in scope. In a headless run a denial with a reason
  made the worker write elsewhere (run: Claude Code 2.1.332, `claude -p`, a folder never trusted, also after
  `--resume`).
- **Cost:** one hook. A Bash command that writes a file is not seen, so the ship step stays.

### 2. `rail check`: the ship's facts without the ship

A worker has no way to ask "would this ship" short of shipping, and a failed ship is an attempt.

- **Build:** `rail check` runs, for the projects the change reaches, the fix step (part 5) and then every
  check a ship would run that fits in `[check] timeout_secs`: lint, types, the sensors, the tests picked for
  the changed files (see "Tests"). It prints every failing fact in the form a brief has them, writes no
  attempt, and exits 1 when something fails. On 15,000 lines of Python the lint, type and sensor set took
  about 7 seconds, and on 80,000 lines of TypeScript about 7 (run), so the tests decide how long it takes.
- **Cost:** the steps have to be callable outside a ship, which part 4 needs too.

### 3. The end of a turn runs `rail check`

A worker's last message is a report, not proof (read: the model's own guide says to treat it so). At low
effort a current model sometimes reports done with no real check (read). Facts given to a worker after an
edit, as added context, were not acted on in two runs out of two (run, the smallest model). A refusal to stop
is acted on.

- **Build:** the Stop hook, which today only saves, runs `rail check` when the turn belongs to a ticket that
  is being implemented. When it fails, the hook blocks the stop with the facts as the reason. Rail counts the
  rounds itself, because Claude Code did not: a hook that always blocks was called 15 times in one run before
  the turn limit ended it (run). After two blocked stops the hook lets the turn end, and the ship says the
  rest. The model's guide says to stop after two or three automatic continuations (read).
- **Not built per edit:** no check runs after each edit. A check between two edits of one thought fails on
  code that is half written.
- **Cost:** the Stop hook today saves the work and never blocks (`rail docs guards`); this ends that for a
  worker's turn. A person's own session is not blocked: the facts are printed.

### 4. One ship gives every fact it can

The ship stops at its first failing step. A change with a lint error, a failing test and a missing check costs
three ships and three attempts.

- **Build:** the steps that do not depend on each other all run, and the brief holds every failure. `verify`'s
  parts stop being joined with `&&`: each is run and reported. What does depend stays in order: nothing runs
  after a failed `setup`, and the triage and review still wait for a clean ship.
- **Cost:** the retry budget counts ships, so one ship with three failures is one attempt where it was three.
  The signatures that tell "the same failure again" apart need to hold for a set of failures.
- **Reported:** a team that merges over 1,300 agent-written pull requests a week, each read by a person, runs
  its lint in under five seconds and aims at one CI run for a change, two at most (Stripe, 2026).

### 5. A fix step

A format check that fails is a turn spent on nothing, and a ship that fails on it is an attempt spent on
nothing.

- **Build:** a profile's manager gains `fix`: the formatter and the linter's safe fixes, on the files the
  change touches. `rail check` and the ship run it before anything else. At ship the engine commits what it
  changed as its own commit. `verify` keeps its format check, which then only ever fails for a change that did
  not come through Rail.
- **Run:** ruff's safe fixes changed no test result on four repositories (one of them: 1,409 tests passed
  before and after). `golangci-lint --fix` is not safe as a whole: `errorlint`'s fix produced code that did
  not compile and one inverted condition, so the Go fix set names its fixers one by one. Unsafe fixes are off
  everywhere.
- **Cost:** a commit the worker did not make appears on its branch, so the worker's next edit must start from
  it; in a `rail work` run the engine can do this between turns.

### 6. Sensors read what the tools write

A sensor reads `path:line: message`. Most tools can be made to print that, each with its own flag and its own
trap, and the rule that fired is lost in the message.

- **Build:** a sensor gains `format`: `sarif`, and a small reader each for the outputs that are not SARIF
  (`tsc`'s `path(line,col): error`, `go test -json`, cargo's JSON messages). Each violation then has a rule
  id, which the `sensors` event keeps. A reader reads the output whatever the exit code is: a tool run at
  warning level exits 0 with findings.
- **Why the rule id matters:** rule 9 needs a count for each rule: how often it fired, how often it was fixed,
  how often it was answered with a marker. With it `rail stats` can show the rules, and the sweep can file the
  ticket that switches one off (part 15).
- **Cost:** one reader for each format, each with a test on a real tool's output.

### 7. Findings compared with the base

"Only an added line fails" is wrong for a finding about the whole program. Deleting the last caller makes an
old function dead; a new import closes a cycle through old files; a copy of old code makes the old code a
clone too.

- **Build:** a sensor gains `compare = "base"`. The engine runs it on the base's tree and on the change's, and
  keeps the findings the base does not have. A finding's key is its rule, its path, a hash of the text at its
  place and a counter, so a line that only moved is the same finding. The base's run is cached by the base's
  commit, the sensor and its settings.
- **Run:** `fallow audit --base` does this itself for TypeScript, in a temporary worktree of the base, in 0.2
  to 1.2 seconds. For Python's import cycles a 15-line script around `grimp` did it.
- **Cost:** the base's tree needs its dependencies installed for some tools, so the cache matters.

### 8. A new test is run against the old code

A test that passes on the code as it was before the change does not show the change. Rail already runs old
tests against new code (`old-test`); this is the other direction.

- **Build:** at ship the engine checks out the base's version of the files that are not tests, runs the test
  files the change adds or edits, and records for each whether it failed. A ticket whose new tests all pass on
  the old code gets that as a fact in the reviewer's brief. It is not a failure by itself, because a ticket
  that only moves code adds tests that should pass on both: when no new test fails on the old code, the triage
  question `tests-prove` asks a fresh run whether the ticket changes behaviour, and the answer that it does
  returns the ticket.
- **Reported:** when the tests were written by a person, a test-driven agent solved 94.3% of tasks, and 68.0%
  with tests it wrote itself (TDFlow, 2026). Tests written by a model for code that has a bug tend to assert
  the bug (two studies, 2026).
- **Cost:** one more test run for each ship, on the changed test files only.

### 9. The tests that ran are counted

"The tests passed" is true of a run that collected none. A changed test config, a wrong path or a typo in a
marker can skip most of a suite with exit 0.

- **Build:** the test part of `verify` writes a result file, and the engine reads how many tests passed,
  failed and were skipped: JUnit XML from pytest and vitest, the events of `go test -json`, the `test result:`
  lines of `cargo test`. No test at all is a failure. A count lower than the base's, where the change deletes
  no test, raises a triage question. Skips the change adds are already forbidden by each profile's rule.
- **Cost:** a reader for each of the three shapes.

### 10. A test runs each added line

- **Build:** the test part also writes coverage (lcov; Go's coverprofile), and the engine lists the added
  lines no test ran. A reader of 60 lines agreed with `diff-cover` on every case tried, for both formats
  (run). An uncovered added line blocks unless the ticket's `not tested: X, because Y` line names it (`rail
  docs tickets`), which the reviewer and the sweep already read.
- **Traps the reader must handle (run):** Go's profile counts blocks, so blank and comment lines are in a
  block's range, and a line with one run block and one unrun block counts as run. A coverage file whose paths
  start from another folder matches nothing and looks like full coverage, so no match at all is an error. An
  untracked file is in no diff.
- **Not a target:** a share of covered lines is no setting here. The fact is about the lines of this change.

### 11. A changed line breaks a test

Coverage says a line ran. It does not say a test would notice if the line were wrong. Mutation testing does:
change the line, run the tests, and see whether one fails.

- **Build:** a sensor for each language that mutates only the added lines and prints each surviving change as
  `path:line`. It runs after the tests pass. A survivor is answered like an uncovered line: a test, or a `not
  tested:` line.
- **Run:** Python: `mutmut` 3.9.0 with a short script that maps its mutants to lines, about 9 seconds on a
  small change; `cosmic-ray` took two minutes for the same. TypeScript: `fallow mutation --base` (10 mutants
  in 2.3 seconds; it needs vitest 4.1 or newer and `--allow-dirty` in a worktree with changes). Rust:
  `cargo-mutants --in-diff`. Go: see the tools table.
- **Reported:** of 100 browser tests an agent wrote, 94 stayed green with five bugs planted in the product
  (Wopee, 2026). This is the only kind of tool that measures that.
- **Cost:** time. It runs at ship and not in `rail check`.

### 12. Guards against the cheap way past a check

A model under pressure to make a check pass sometimes changes the check. Current models do it far less than
the ones before them, and not never: in one author's audit the newest Opus gamed 5 of 102 tasks that could not
be solved honestly, the one before it 57 of 97, and the newest none of 100 once the task said it may stop and
say so (reported). That last line is a candidate for the worker's brief, to be tried under the project's rule
for wording.

- **A weakened test is a fact, then a question.** The engine lists, in the test files the change edits: an
  assertion removed, an expected value changed, a test deleted, a `try` or a skip put around one. A 60-line
  prototype fired on 0 to 5 of 50 past commits in four repositories, and about 4 in 10 of its hits were tests
  that only moved (run). So it fails nothing: each hit goes to the triage question `old-test`, which already
  asks whether an edited test lost something.
- **Characters nobody sees.** The engine refuses, in added lines, the characters that change what a reader or
  a model sees without changing what the compiler reads, or the other way round: the bidirectional controls,
  the zero-width characters, the tag block, and control characters other than tab and newline. A 40-line
  prototype caught all 7 planted cases. In five repositories, once emoji sequences and binary files were left
  out, its only hits were three test fixtures that hold such characters on purpose (run); a fixture answers
  with a marker.
- **Suppressions the linters do not report.** Each tool is run so that its own inline suppressions are ignored
  (`ruff --ignore-noqa`, basedpyright with `enableTypeIgnoreComments` off, oxlint with
  `respectEslintDisableDirectives` off, golangci-lint's `nolintlint`, clippy's `allow_attributes`). Two are
  left over and are text rules of the profile already: `# pyright: ignore[rule]` and `oxlint-disable` (run).
- **A dynamic import no linter reports.** `__import__(x)`, a computed `getattr`, `import(variable)`: no rule
  of ruff or oxlint fires (run). The Python profile's text rules would forbid `__import__(`. For the other two
  nothing is proposed: a text match cannot tell them from the ordinary forms.

### 13. A new dependency is looked up

A model sometimes names a package that does not exist (reported: 4.6 to 6.1% of the packages suggested by
models up to March 2026), and a name that does not exist can be registered by someone who was waiting for it.

- **Build:** when a change adds a dependency to a manifest, the engine asks the public registry record
  (deps.dev) whether the package exists, when its first version and the pinned version were published, and
  what its licence is. A package that does not exist blocks. A version younger than the cooldown blocks. A new
  dependency is already the kind `licence`, so a person merges it; the facts go on the pull request.
- **Build:** `rail init` writes the package manager's own cooldown where it has one: npm `min-release-age`,
  pnpm `minimumReleaseAge`, Yarn `npmMinimalAgeGate`, Bun `install.minimumReleaseAge`, uv `exclude-newer`, pip
  `--uploaded-prior-to`, Cargo `registry.global-min-publish-age` (read). Go has none.
- **Cost:** one HTTP call for each new dependency, to a host the machine must reach.

### 14. The review loses what a tool now answers

`REVIEW_LOOK_FOR` in `review.py` has five lines. With the parts above, three of them have a fact behind them.

- **"missing or weak checks for behaviour the diff adds"** becomes the facts of parts 8, 10 and 11, listed in
  the brief: these tests pass on the old code, these lines are named `not tested`, these changes survive. The
  reviewer judges the reasons and stops hunting for the gaps.
- **"code in the wrong area"** goes to the sweep (part 15). A reviewer asked to judge design reads far more
  and changes what it reports (read, in a current model's guide: told that it owns the design, it merges
  duplicates three times in four against one in ten, uses 70 to 80% more tokens, and makes changes nobody
  asked for).
- **"a check weakened, skipped or deleted", "debug output or temporary code left in"** become part 12 and the
  linters' rules.
- **What stays:** a contract item not met, a bug, a doc the change makes wrong, a call to something that does
  not exist where no type checker runs, state set and never cleared.
- **Build, besides the wording:** a finding gains `about`, one of `logic`, `security`, `tests`, `design`,
  `docs`, and `rail stats` counts the first review's findings by it. That is the number the aim is read from.
- **Cost:** every changed line of a brief needs its test with a model, by the project's own rule that wording
  comes after the check.

### 15. The sweep owns design, inside a ticket too

A change can pass every tool and every test and still leave the code in a worse shape: a new module beside the
one that should have grown, a helper with one caller, logic in the caller that belongs to the owner of the
data. No tool reports it, and it does no harm today. It is seen by reading an area as it now is, which is what
the sweep does every `[sweep] every` tickets.

- **Build:** the sweep's brief for an area gains four facts the engine recorded for the tickets that changed
  it: the files each ticket added there; the clones each introduced, fixed or answered; the functions that
  grew more complex, with both numbers; the public names each added that nothing outside their file uses.
- **Build:** the sweep's summary gains two sections. "Rules that are answered more than fixed": a rule with
  more markers than fixes over the last 50 tickets, each with one ticket that switches it off or narrows it.
  "Text a check now enforces": a line of the project's `AGENTS.md` that a rule or a sensor merged since now
  holds, each with one ticket that removes the line.
- **A design ticket is where the ownership sentence belongs.** A ticket the sweep files to merge duplicates or
  move logic may tell its worker that it owns the area's design. No other brief does.
- **Cost:** two sections and their wording, untested.

### 16. The profile brings its sensors and their settings

Today a project writes each sensor itself, and its `verify` uses the tool's defaults or the project's own
settings.

- **Build:** each profile holds the settings files below and the sensor entries that use them. The tools are
  given the settings by flag, from the base branch's copy of the engine, so no settings file of Rail's sits in
  the project where a change could edit it. `verify` stays what it is: the project's whole program under the
  project's own settings. The profile's sensors are the strict set, on what the change adds.
- **Run:** ruff takes `--config FILE` from anywhere. basedpyright takes `-p FILE` from anywhere but then
  checks the settings file's own folder unless the paths are given too. `tsc -p tsconfig.json
  --noUncheckedIndexedAccess` adds an option to the project's own file. oxlint takes `-c FILE`, and its rules
  that need types want `oxlint-tsgolint` installed in the project. golangci-lint takes `-c FILE`. clippy takes
  its lint levels as flags and its options from `CLIPPY_CONF_DIR`.
- **A rule's first tier comes from a count.** In a project that began under these settings, every rule of the
  blocking set blocks. In a project adopted with old code, a rule blocks once the base has no finding of it
  left in the project, and is recorded until then: a strict type rule on a new line fails for what an old,
  untyped function returns, which the ticket cannot fix. The sweep files the tickets that bring an area to
  zero.
- **Cost:** the settings become part of the engine and move with its version. A person merges an engine
  update, so a person sees each change of them.

### 17. A tool's version is pinned, and moved by a ticket

- **Build:** each profile names the version of each tool it was tested with, and `rail doctor` says where the
  machine has another. The ticket that moves a version carries a `Check:` that runs the new version over the
  last 50 merged tickets' changes and compares what fails.
- **Reported:** trivy's releases were compromised in March 2026, and its users were told to pin it by hash.
- **Cost:** a list to keep, and a machine image that installs exact versions.
## Tests

### What the measurements say

- **A test by the author of the code checks little.** Tests a model wrote for code with a bug in it tend to
  assert the bug, and telling the model to write them from the specification reduces that (reported, 2026).
  Model-written unit tests found between 0 and 10% of planted faults in one study, and 19.7% of them did not
  run in another (reported, 2026). Mocks are in 36% of agents' test commits and 26% of people's (reported).
- **A test by someone else checks a lot.** The same agent solved 94.3% of tasks with a person's tests to work
  towards and 68.0% with its own (reported). A critic model given tests it generated raised a fix rate from
  81.5% to 85.7%, and to 89.7% with tests known to be right (reported).
- **A test kept in the repository can be rewritten to fit the code.** One team that lets no person write or
  read code keeps its scenarios outside the codebase for that reason (reported: StrongDM, 2026-02-06). Another
  found that its verifier had to be nearly perfect, "otherwise Claude will solve the wrong problem", and that
  new features kept breaking old ones (reported: Anthropic's C compiler, 2026).
- **Unit tests still find what nothing else finds.** In a study of defects in open-source projects, 55% were
  shown by unit tests only and 37% by integration tests only (reported, 2017). Neither kind replaces the
  other.
- **A retry hides a fault.** In one measurement, retrying failed CI runs raised the share of defective changes
  that merged from 49% to 70%, and running Go's tests with `-race -shuffle -count=10` brought it to none
  (reported).

### Which unit tests still count

A unit test still earns its place in four jobs. None of them is "proof that the new work is right".

1. **A pin on behaviour that works.** The next ticket is written by another run that knows nothing of this
   one. A fast, exact test is what stops it from breaking this ticket's work without anyone noticing. This is
   now the main job of a unit test, and Rail's `old-test` question is its guard.
2. **Feedback inside the work.** The worker needs an answer in seconds, at the end of each turn. Only unit
   tests are that fast.
3. **Logic with a wide space of inputs**: a parser, money, dates, a state machine. Here a property test
   replaces a list of examples: it states what must hold for every input and lets the tool look for the input
   that breaks it. In an agent's hands this found real bugs in 56% of its reports (reported: Anthropic, 2026).
4. **The contract in a form that runs**, when a run that will not write the code writes the test first.

What no longer counts:

- **A test of a private function**, written to reach a line. It breaks when the code is rearranged and says
  nothing about behaviour. A test goes through the public interface of its area.
- **A test that mocks the project's own code.** It tests the mock.
- **A snapshot the worker can regenerate.** One agent rewrote its baseline to pass (reported). A snapshot's
  file is a test file, so `old-test` asks about it.
- **A share of covered lines as a goal.**

### What Rail would hold a test to

| The rule | Held by |
|---|---|
| The checks that decide are not the worker's | The `Check:` lines of the contract, written by `[worker] contract`'s run before the work, and the product's driving checks (`rail docs product`). A change to either is asked about (`rail amend`, `old-test`) |
| A new test fails on the old code | Part 8 |
| Tests ran, and no fewer than before | Part 9 |
| A test runs each added line, and notices when one is wrong | Parts 10 and 11 |
| An edited test lost nothing | `old-test`, with the facts of part 12 |
| The same code gives the same result | Fixed seeds (below), no retry of a failed test, and the flake record Rail has |
| Examples in the docs run | pytest with `--doctest-modules`; `cargo test` (nextest does not run them); Go's `Example` functions with `// Output:` (run) |

### The tools, and their settings for an unattended run

- **Property tests.** Hypothesis with a profile that sets `derandomize=True` and `database=None`; fast-check
  with `seed` and `numRuns`; rapid for Go with `-rapid.seed`; proptest with `PROPTEST_RNG_SEED` and its
  regression file committed. All four gave the same run twice (run). The budget is a number of examples, never
  a time. Go's built-in fuzzing is not repeatable, so it runs outside the ship and what it finds is committed
  under `testdata/fuzz` as a pin.
- **Picking tests for `rail check`.** Go's own test cache is the safest: it keys on the binary, the files a
  test opened and the environment. `cargo nextest` with `-E 'rdeps(CRATE)'` picks whole crates.
  `pytest-testmon` and `vitest --changed` miss a test's dependence on a data file or on an import whose name
  is computed (run), so a change to anything that is not source runs everything. The ship always runs
  everything.
- **A product that is driven, not unit-tested.** Rail has driving checks for a product's surfaces. One team
  reports that driving the browser was what stopped its agents from calling unfinished work complete
  (reported: Anthropic, 2026), and another that an agent-driven end-to-end run fails for no fault between 0
  and 48% of the time and costs 15 to 30 dollars (reported: Slack, 2026). So a driving check is a script the
  engine runs, as now, and not a model clicking through the product at each ship.
- **Proof instead of tests.** Models write proofs for small specifications (82% in Dafny, 44% in Verus, 27% in
  Lean; reported, 2026). Nothing was found that does this for ordinary application code. Not proposed.

## The tools

Versions are the ones run. "Blocks" and "recorded" are a rule's effect once it has its count (part 16).

### Every project

| Job | Tool | Effect | Notes from the runs |
|---|---|---|---|
| Secrets in the branch's commits | gitleaks 8.30.1 | blocks; `secret` question | Already written by `rail init`. A test token must be random: one made of the alphabet in order is skipped on purpose |
| Characters nobody sees | the engine (part 12) | blocks | ruff's `PLE2502` and `PLE2515` see part of it, for Python only |
| A new dependency | the engine (part 13) | blocks | The checkers that exist for invented package names are all weeks old |
| GitHub workflows | actionlint, and zizmor (`--format github`, exit 14) | blocks | A workflow is `controls`, so a person merges it anyway |
| Shell scripts | shellcheck (`-f gcc`, exit 1) | blocks | A file with no shebang and no `-s` exits 1 for that alone |
| Dockerfiles | hadolint (SARIF) | blocks | It missed `curl \| sh` |
| SQL migrations, Postgres | squawk 2.74.0 (`--reporter gcc`) | blocks | Caught all three planted migrations. Its line numbers start at 0. Exit 1 also means "file not found". Its style rules are switched off with `-e` |
| Links and anchors in docs | lychee 0.24.2 `--offline --include-fragments` | blocks | It exits 0 after a crash on a missing input, so the engine checks that it printed its summary |
| Spelling | typos | recorded, on added doc lines | About 1 in 10 real |
| Infrastructure files | trivy `config --skip-check-update` | recorded | Pin it by hash (part 17) |
| Security patterns, every language | Semgrep or Opengrep, with Semgrep's rules fetched at one commit when the machine is set up | blocks, once the rules have their count | The rules have terms (`proposals/licensed-tools.md`). Tried on planted files only, not over past commits |
| Secrets, a second set of patterns | TruffleHog `--no-verification` | blocks; `secret` question | Not run. What it finds beyond gitleaks is not known |
| Data that flows across files to a dangerous call | GitHub's code scanning (CodeQL), for a public repository | a red required check returns the ticket | It answers at the pull request, not during the work. `rail doctor` would say when it is off |

### Python

| Job | Tool | Effect | Notes from the runs |
|---|---|---|---|
| Format, safe fixes | ruff 0.17.6 `format` and `check --fix` | fixed | |
| Lint, and security rules | ruff `check` with the report set, `--ignore-noqa` | blocks | 8% of 134 past commits had a finding, 7% after the fixes; 9 of 10 sampled were real, five of those one rule in one commit |
| Types | basedpyright 1.40.2 | blocks; the unknown-type rules by count | 36% of 80 past commits fail the strict set, all of it true and none of it a bug |
| Import cycles | grimp 3.20, compared with the base | blocks | An import inside a function counts as a cycle. pylint finds cycles and names no line; ruff has no such rule |
| Unused and missing dependencies | deptry 0.25.1 | blocks | Timed only |
| Duplication | jscpd 5.4.3 | blocks | Timed only |
| Complexity | lizard 1.26.1, numbers compared with the base | recorded | |
| Dead code | vulture 2.16 at 60%, less every name referenced anywhere | recorded | Alone, 1 in 10 was real; filtered, 10 in 10 were unreferenced and some were public API |
| Tests, counts, coverage | pytest 9.2.0 with JUnit XML and lcov | parts 9, 10 | |
| Changed lines that survive | mutmut 3.9.0 | part 11 | cosmic-ray: 2 minutes against 9 seconds |
| Public API of a library | griffe | recorded | |
| Known holes in dependencies | pip-audit, when the lockfile changes | blocks | In `verify` today |

### TypeScript

| Job | Tool | Effect | Notes from the runs |
|---|---|---|---|
| Format, safe fixes | oxfmt 0.80.0, `oxlint --fix` | fixed | The first format of an old project rewrites most files: 75 of 77 in one |
| Lint | oxlint 1.95.0 with tsgolint | blocks; the `any` rules by count | 90% of past commits in two of three repositories fail the `any` rules; the other rules fire on 1 to 3% |
| Types | tsc 7.0.2 with 14 options above `strict` | blocks | |
| Dead exports, unused dependencies, cycles, duplication, complexity | fallow 3.50.0 `audit --base`, `gate: new-only` | blocks; complexity recorded | 0.2 to 1.2 seconds. It needs `node_modules`: without them 16 of 17 "unused types" were false |
| Changed lines that survive | `fallow mutation --base` | part 11 | Needs vitest 4.1 or newer |
| Tests, counts, coverage | vitest 5.1.2 with JUnit XML and lcov | parts 9, 10 | |
| Security | oxlint's `no-eval` family, and eslint-plugin-security 4.2.1 as an oxlint `jsPlugins` entry | blocks | Caught a child process from input, `eval`, a file name from input and an unsafe regex. Nothing caught `innerHTML` or SQL built from strings |
| Known holes in dependencies | the manager's `audit`, when the lockfile changes | blocks | In `verify` today |

fallow is MIT, runs offline (no network call under `strace`), and its paid parts are separate commands. It is
also eight months old with one maintainer who wrote about 97% of it. Rail would name it in a profile and
nothing in the engine would depend on it: without it the TypeScript profile falls back to `tsc`'s unused
checks, oxlint's `import/no-cycle` and jscpd (not run as a set).

### Go

| Job | Tool | Effect | Notes from the runs |
|---|---|---|---|
| Format, safe fixes | gofumpt, run as `golangci-lint fmt --no-config -E gofumpt`; `golangci-lint run --fix` with six fixers named | fixed | gofmt changed nothing in four repositories and gofumpt 2 to 31 files in each, so it runs on the files a change touches |
| Lint, vet, security | golangci-lint 2.15.0: every linter, less 63 | blocks | 160 to 234 findings for each 1,000 lines with everything on, 6 to 9 with this set. 3 findings in 80 past commits, all real, which is too few to call a measurement |
| Dead code | `deadcode -test ./...`, compared with the base | blocks | 1 to 2 seconds |
| Unused dependencies | `go mod tidy -diff` | blocks | |
| Duplication | `dupl -plumbing` | blocks | It prints `a.go:15-33: duplicate of b.go:15-33` |
| Complexity | lizard and gocognit, numbers compared with the base | recorded | Keyed by file and function name: line numbers move |
| Tests, counts, coverage | `go test -race -shuffle=on -json -coverprofile` | parts 9, 10 | One package under `-race` took 176 of 189 seconds |
| Changed lines that survive | go-mutesting with a filter for added lines | part 11 | gremlins 0.6.0, and its main branch, pick the wrong lines when a hunk has a gap: it changed a line the diff did not touch and missed one it did. The filter was run on a toy module only |
| Public API of a library | apidiff | recorded | |
| Known holes in dependencies | govulncheck | blocks | It exits 3 for a hole in the Go release itself too |

### Rust

| Job | Tool | Effect | Notes from the runs |
|---|---|---|---|
| Format, safe fixes | `cargo fmt` with the defaults forced; `cargo clippy --fix --allow-dirty` | fixed | The fix is not limited to changed lines. Tests passed after it in two repositories |
| Lint | clippy 0.1.97: `all`, `pedantic`, `nursery`, `cargo` and 22 `restriction` lints, less 106 | blocks; 8 lints recorded | 118 to 174 findings for each 1,000 lines with everything on, 3 to 7 with this set. After the fix step 3 of 60 past commits fail, all for real findings |
| Unused dependencies | cargo-machete | blocks | rustc's own `unused_crate_dependencies` was wrong 4 times in 5 |
| Duplication | jscpd | blocks | |
| Complexity | lizard; or clippy with both limits set to 0, which prints the number for every function | recorded | |
| Tests, counts, coverage | `cargo test --no-fail-fast`; cargo-llvm-cov for lcov | parts 9, 10 | Without `--no-fail-fast` the run stops at the first failing binary and the counts are short |
| Changed lines that survive | cargo-mutants 27.1.0 `--in-diff` | part 11 | |
| Public API of a library | cargo-semver-checks | recorded | |
| Known holes, licences | cargo-deny | blocks | It names `Cargo.lock:line`. In `verify` today |

A cold run of the Go set on 34,000 lines took 10 seconds of lint and 3 minutes of tests under `-race`; warm,
the lint took 0.3 seconds. A cold run of the Rust set on 85,000 lines took 24 seconds of clippy and 46 of
tests, and 6 seconds in all when warm, with 3.8 GB of build output. So a CI runner needs the build cache kept
between runs, for Rust above all.
## The settings

Each set was made the same way: switch on everything the tool has, run it on real repositories, read five
random findings of each rule that fires often, and keep a rule only when fixing its findings removes a risk or
makes the code easier for a tool or a model to follow. Then the set was run over past commits, on the lines
each commit added. The repositories were written by people and most are libraries; the samples are 30 to 40
commits each.

### Python: ruff

Two files. The fix set runs first and is never reported.

```toml
# ruff check --fix --config FIX ; ruff format        (the formatter takes no options)
unsafe-fixes = false
[lint]
select = ["ALL"]
fixable = ["ALL"]
ignore = ["W191", "E111", "E114", "E117", "D206", "D300", "Q000", "Q001", "Q002", "Q003", "COM812", "COM819",
          "ISC001", "E501", "W505",                    # the formatter owns these
          "D",                                         # a docstring's text is not code
          "TC", "FA",                                  # moving an import breaks annotations read at run time
          "EM", "N", "ANN", "CPY", "FBT", "T20", "ERA"]  # no safe fix, or churn only
```

```toml
# ruff check --config REPORT --ignore-noqa --output-format sarif FILES
[lint]
select = ["ALL"]
ignore = [
  "E111", "E114", "E117", "E501", "W191", "W505", "D206", "D300", "ISC", "COM", "Q",   # the formatter
  "D", "N", "I", "CPY", "FBT", "EM", "TD", "FIX", "PD", "ICN", "TID252", "PTH", "SIM", "RET", "A", "INP001",
  "EXE", "DOC", "PYI", "FLY", "E402", "E731", "E741", "W291", "W293",                  # a reader's taste
  "TRY002", "TRY003", "TRY004", "TRY201", "TRY300", "TRY301", "PLR2004", "PLR1714", "PLR5501", "PLC0207",
  "PT001", "PT003", "PT006", "PT007", "PT009", "PT018", "PT023",
  "RUF001", "RUF002", "RUF003", "RUF005", "RUF022", "RUF023", "RUF036",                # taste, continued
  "ANN", "B015", "B018", "F821",                       # basedpyright reports these
  "UP", "C4", "FA", "FURB", "PERF", "RSE", "RUF100",   # the fix set removes these
  "PLR09", "C901",                                     # limits: lizard gives the number
  "TC",                                                # see the fix set
  "ARG", "SLF", "S101", "ERA", "T20", "PLW1641", "PLW0603", "PLC0415", "PLW2901", "PLR0124",  # mostly meant
]
[lint.per-file-ignores]
"**/tests/**" = ["S"]
[lint.flake8-tidy-imports.banned-api]
"importlib.import_module" = { msg = "an import whose name is computed: no tool can follow it" }
"importlib.__import__" = { msg = "an import whose name is computed: no tool can follow it" }
```

- With everything on, the four repositories had 13,632 findings and 51% of past commits failed. With this set
  they had 379, and 8% of commits failed (run).
- What still fires is mostly about suppressions: a blanket `# type: ignore` (`PGH003`), a blanket `# noqa`
  (`PGH004`), an import kept alive by a `noqa`. `eval` and `exec` are `S307` and `S102`.
- `RUF012` was right 3 times in 10. It is in the set as recorded only.

### Python: basedpyright

```json
{"typeCheckingMode": "all", "enableTypeIgnoreComments": false, "deprecateTypingAliases": false,
 "reportUnusedCallResult": false, "reportUnusedParameter": false,
 "reportUninitializedInstanceVariable": false,
 "reportImportCycles": false, "reportConstantRedefinition": false, "reportPrivateUsage": false,
 "reportImplicitStringConcatenation": false, "reportMissingSuperCall": false,
 "reportCallInDefaultInitializer": false, "reportImplicitRelativeImport": false,
 "reportUnsafeMultipleInheritance": false, "reportMissingTypeStubs": false,
 "reportUnusedImport": false, "reportUnusedVariable": false}
```

- `all` and not `strict`: `strict` leaves out `reportAny`, `reportExplicitAny`, `reportImplicitOverride`,
  `reportUnreachable` and the report of a suppression that is not needed.
- Off as taste: a call's result not assigned (451 findings; 4 of 5 sampled were calls made for their effect),
  an unused parameter (callbacks), private access, a constant redefined. Off because ruff or grimp reports it:
  unused imports and variables, cycles. Off because the ticket cannot fix it: missing stubs.
- `enableTypeIgnoreComments` off makes a `# type: ignore` hide nothing (run).
- The unknown-type rules (`reportUnknown*`, `reportAny`, a parameter with no annotation) are what part 16's
  count is for: each alone fails 9 to 17% of past commits in two libraries.

### TypeScript: tsc

`strict`, and on top of it:

```json
{"noUncheckedIndexedAccess": true, "exactOptionalPropertyTypes": true, "noImplicitOverride": true,
 "noPropertyAccessFromIndexSignature": true, "noFallthroughCasesInSwitch": true, "noImplicitReturns": true,
 "noUnusedLocals": true, "noUnusedParameters": true, "verbatimModuleSyntax": true, "isolatedModules": true,
 "erasableSyntaxOnly": true, "noUncheckedSideEffectImports": true, "allowUnreachableCode": false,
 "allowUnusedLabels": false, "moduleDetection": "force", "forceConsistentCasingInFileNames": true}
```

- All exist in tsc 7.0.2 (run). The one that finds most is `noUncheckedIndexedAccess`: `xs[i]` may be
  `undefined` (8, 39 and 141 new errors in three libraries).
- `moduleDetection: force` is there because `oxlint --fix` deletes an empty `export {}`.
- Every linted file must be in the `include` of the tsconfig that is used, tests too. In one repository the
  tests were outside it, and the rules that need types then reported nonsense.

### TypeScript: oxlint

```json
{"plugins": ["typescript", "unicorn", "oxc", "import", "promise", "vitest"],
 "categories": {"correctness": "error", "suspicious": "error", "pedantic": "off", "perf": "off",
                "style": "off", "restriction": "off", "nursery": "off"},
 "options": {"typeAware": true, "reportUnusedDisableDirectives": "error",
             "respectEslintDisableDirectives": false},
 "rules": {
  "typescript/no-explicit-any": "error", "typescript/no-unsafe-argument": "error",
  "typescript/no-unsafe-assignment": "error", "typescript/no-unsafe-call": "error",
  "typescript/no-unsafe-member-access": "error", "typescript/no-unsafe-return": "error",
  "typescript/no-non-null-assertion": "error", "typescript/no-dynamic-delete": "error",
  "typescript/no-require-imports": "error", "typescript/no-var-requires": "error",
  "typescript/use-unknown-in-catch-callback-variable": "error",
  "typescript/ban-ts-comment": ["error", {"ts-expect-error": "allow-with-description", "ts-ignore": true,
                                          "ts-nocheck": true, "minimumDescriptionLength": 10}],
  "typescript/switch-exhaustiveness-check": "error", "typescript/no-misused-promises": "error",
  "typescript/no-floating-promises": "error", "typescript/only-throw-error": "error",
  "typescript/prefer-promise-reject-errors": "error", "typescript/return-await": "error",
  "typescript/restrict-plus-operands": "error", "typescript/no-deprecated": "error",
  "typescript/no-mixed-enums": "error",
  "eslint/no-eval": "error", "eslint/no-new-func": "error", "eslint/no-implied-eval": "error",
  "eslint/no-empty": "error", "eslint/no-fallthrough": "error", "eslint/no-case-declarations": "error",
  "eslint/no-self-compare": "error", "eslint/no-loop-func": "error", "eslint/array-callback-return": "error",
  "eslint/eqeqeq": "error", "eslint/no-prototype-builtins": "error",
  "import/no-dynamic-require": "error", "import/no-cycle": "error", "import/no-self-import": "error",
  "oxc/no-accumulating-spread": "error", "unicorn/no-abusive-eslint-disable": "error",
  "promise/catch-or-return": "error",
  "eslint/no-unused-vars": "off", "typescript/consistent-return": "off", "eslint/no-shadow": "off",
  "eslint/no-underscore-dangle": "off", "unicorn/consistent-function-scoping": "off",
  "typescript/unbound-method": "off", "vitest/valid-title": "off", "promise/always-return": "off",
  "typescript/no-unnecessary-type-conversion": "off", "typescript/no-unnecessary-type-arguments": "off",
  "typescript/no-unnecessary-boolean-literal-compare": "off",
  "typescript/no-unnecessary-template-expression": "off",
  "typescript/no-unnecessary-type-parameters": "off"}}
```

- Two categories on, and from the others only the rules named. Off: what tsc reports already (unused names, a
  missing return), and rules whose sampled findings were meant (`unbound-method`: 5 of 5).
- `respectEslintDisableDirectives` off makes an `eslint-disable` hide nothing. `oxlint-disable` still hides,
  with no option against it, so the profile's text rule stays.
- The `any` rules (`no-explicit-any`, the `no-unsafe-*` family, `!`) are what part 16's count is for. `react`,
  `jsx-a11y`, `nextjs`, `vue` and `node` are switched on where the project uses them.
- oxlint has no security plugin. eslint-plugin-security runs under it as a `jsPlugins` entry in 0.13 seconds
  (run).

### TypeScript: fallow

```json
{"ignoreDependencies": ["oxlint", "oxfmt", "oxlint-tsgolint", "fallow", "typescript"],
 "duplicates": {"minOccurrences": 2},
 "audit": {"gate": "new-only", "worsened": "error"},
 "rules": {"unused-exports": "error", "unused-types": "error", "test-only-exports": "error",
           "unused-dev-dependencies": "error", "circular-dependencies": "error",
           "introduced-clone-group": "error", "complexity-cyclomatic": "error",
           "complexity-cognitive": "error", "added-suppression": "error",
           "require-suppression-reason": "error", "weakened-tests": "error", "added-dependency": "warn"}}
```

- Run as `FALLOW_CACHE_DIR=OUTSIDE fallow audit --base "$RAIL_BASE"`. With `gate: new-only` it exits 1 for a
  clone or a complex function the change introduces and 0 for ones it inherits; with `worsened: error` it
  exits 1 when the change makes an old one worse (run, on a planted sample).
- `ignoreDependencies` names the tools a project runs from the command line and imports nowhere; without it
  fallow calls them unused, and its `fix` would remove them. `fallow fix` is not in the fix step.
- `test-only-exports` and `unused-dev-dependencies` are warnings or off by default and change no exit code
  until set to `error`.
- Its complexity limits (20 and 15) only decide what it calls a finding; the comparison with the base does the
  deciding. An edit to this file in a change shows up as a finding of its own.
- Not run: fallow over past commits.

### Go: golangci-lint

```yaml
version: "2"
run: {tests: true, relative-path-mode: wd}
linters:
  default: all
  disable: [
    # layout: the formatter's, or taste
    wsl_v5, wsl, nlreturn, whitespace, lll, decorder, grouper, funcorder, tagalign,
    # names, comments, docs
    godot, godoclint, godox, dupword, misspell, varnamelen, nonamedreturns, errname, inamedparam,
    asciicheck, tagliatelle, importas, embeddedstructfieldcheck, nakedret, dogsled, iface,
    interfacebloat, testpackage,
    # limits: the numbers are compared with the base
    cyclop, gocognit, gocyclo, funlen, maintidx, nestif, dupl, mnd, goconst,
    # sampled, and mostly taste
    exhaustruct, exhaustruct_v5, paralleltest, tparallel, thelper, revive, noinlineerr, wrapcheck,
    err113, gochecknoglobals, gochecknoinits, ireturn, containedctx, gocritic, usestdlibvars,
    perfsprint, prealloc, mirror, intrange, recvcheck,
    # need a list only the project has
    depguard, forbidigo, goheader, gomoddirectives, gomodguard, gomodguard_v2, gosmopolitan,
  ]
  settings:
    errcheck: {check-type-assertions: true, check-blank: true}
    govet: {enable-all: true, disable: [fieldalignment, shadow]}
    staticcheck: {checks: ["all", "-ST*", "-QF*"]}
    gosec: {excludes: [G104, G304]}
    nolintlint: {allow-unused: false, require-explanation: true, require-specific: true}
    unparam: {check-exported: false}
    usetesting: {os-temp-dir: true}
  exclusions:
    generated: lax
    rules:
      - {path: '_test\.go', linters: [gosec, bodyclose, noctx, errcheck]}
issues: {uniq-by-line: false, max-issues-per-linter: 0, max-same-issues: 0}
```

- With everything on, nine findings in ten were layout, names or limits. `wsl_v5` alone had 4,844.
- `revive`'s unused-parameter rule had 500 findings, every sampled one a callback whose signature an interface
  fixes. `unparam` reports the real ones, and only with `uniq-by-line` off: with it on, `unused` on the same
  line hides them (run).
- `errcheck` is off in test files: there 5 of 7 findings on past commits were fixtures. `govet`'s `shadow` had
  81 findings and none judged real.
- `nolintlint` wants each `//nolint` to name its linter and give a reason, and the profile's text rule forbids
  a new one anyway.
- The fix set is a second file with six fixers: `modernize`, `staticcheck`, `usetesting`, `canonicalheader`,
  `copyloopvar`, `nolintlint`. Each was applied alone to four repositories with no new vet error and no new
  failing test.

### Rust: clippy

The lint levels are flags, because a flag wins over the `[lints]` table of a `Cargo.toml` that a change could
edit (run):

```
CLIPPY_CONF_DIR=DIR cargo clippy --all-targets --message-format=json -- --cap-lints warn \
  -W unsafe_code -W unused_must_use -W unsafe_op_in_unsafe_fn -W unused_lifetimes -W redundant_lifetimes \
  -W unit_bindings -W meta_variable_misuse -W unused_macro_rules \
  -W clippy::all -W clippy::pedantic -W clippy::nursery -W clippy::cargo \
  -A ...   # 106 lints of those groups, below
  -W ...   # 14 of nursery, 22 of restriction, below
```

- **On from `restriction`:** `unwrap_used`, `unwrap_in_result`, `get_unwrap`, `panic_in_result_fn`, `todo`,
  `unimplemented`, `dbg_macro`, `allow_attributes`, `allow_attributes_without_reason`,
  `undocumented_unsafe_blocks`, `unnecessary_safety_comment`, `multiple_unsafe_ops_per_block`, `mem_forget`,
  `exit`, `iter_over_hash_type`, `infinite_loop`, `cfg_not_test`, `rc_mutex`, `lossy_float_literal`,
  `unused_result_ok`, `fn_to_numeric_cast_any`, `mixed_read_write_in_expression`.
- **Kept from `nursery`:** `collection_is_never_read`, `fallible_impl_from`, `future_not_send`,
  `non_send_fields_in_send_ty`, `path_buf_push_overwrite`, `redundant_clone`, `needless_collect`,
  `significant_drop_in_scrutinee`, `debug_assert_with_mut_call`, `needless_pass_by_ref_mut`,
  `unused_peekable`, `readonly_write_lock`, `iter_with_drain`, `derive_partial_eq_without_eq`. The rest of
  `nursery` is allowed.
- **Allowed**, 106 lints: about 70 of `pedantic` (docs, names, limits, and how an expression is spelled), the
  rest of `nursery`, and two of `cargo`. Each is passed as `-A clippy::NAME`:

```
doc_markdown missing_errors_doc missing_panics_doc doc_link_with_quotes doc_lazy_continuation
module_name_repetitions must_use_candidate return_self_not_must_use too_many_lines similar_names
items_after_statements struct_excessive_bools fn_params_excessive_bools redundant_closure_for_method_calls
needless_raw_string_hashes match_same_arms if_not_else single_match_else manual_assert default_trait_access
unnecessary_trailing_comma unused_self inline_always used_underscore_items used_underscore_binding
type_complexity too_many_arguments many_single_char_names map_unwrap_or uninlined_format_args
semicolon_if_nothing_returned explicit_iter_loop explicit_into_iter_loop needless_pass_by_value
unnecessary_wraps trivially_copy_pass_by_ref large_types_passed_by_value manual_let_else struct_field_names
wildcard_imports enum_glob_use cast_precision_loss unreadable_literal range_plus_one range_minus_one
manual_string_new redundant_else if_then_some_else_none unnecessary_semicolon elidable_lifetime_names
bool_to_int_with_if ignored_unit_patterns implicit_hasher single_char_pattern manual_is_variant_and
unnested_or_patterns cloned_instead_of_copied needless_continue no_effect_underscore_binding option_option
match_wildcard_for_single_variants ref_option unnecessary_debug_formatting iter_not_returning_iterator
format_push_string as_ptr_cast_mut needless_type_cast coerce_container_to_any doc_link_code
too_long_first_doc_paragraph equatable_if_let imprecise_flops suboptimal_flops branches_sharing_code
large_stack_frames useless_let_if_seq literal_string_with_formatting_args while_float clear_with_drain
iter_on_empty_collections iter_on_single_items or_fun_call search_is_some missing_const_for_fn
nonstandard_macro_braces option_if_let_else read_zero_byte_vec redundant_pub_crate trivial_regex
set_contains_or_insert significant_drop_tightening single_option_map string_lit_as_bytes
suspicious_operation_groupings trailing_empty_array trait_duplication_in_bounds type_repetition_in_bounds
transmute_undefined_repr tuple_array_conversions uninhabited_references unnecessary_struct_initialization
unused_rounding use_self volatile_composites cargo_common_metadata multiple_crate_versions
```

- **Recorded only**, because fewer than 8 in 10 sampled findings were real: `expect_used`, `panic`,
  `indexing_slicing`, `arithmetic_side_effects`, `string_slice`, `as_conversions`, `let_underscore_must_use`,
  `wildcard_enum_match_arm`.
- **`clippy.toml`**, in the folder `CLIPPY_CONF_DIR` names: `allow-unwrap-in-tests`, `allow-expect-in-tests`,
  `allow-panic-in-tests`, `allow-indexing-slicing-in-tests`, `allow-dbg-in-tests` and `allow-print-in-tests`,
  all `true`. They cover a `#[test]` function and a helper inside a `#[cfg(test)]` module, and not a helper in
  `tests/*.rs` (run).
- **Warnings, capped.** With `-D`, one existing `unsafe` in a repository stopped the whole build, and a
  crate's own `#![deny]` turned the added lints into 20 build errors. So every level is `warn`, `--cap-lints
  warn` holds it there, and the sensor reads the JSON messages whatever the exit code is.
- **A suppression in the source still wins over a flag.** `allow_attributes` is what reports it.
- **Format:** `cargo fmt --all -- --config-path DIR`, where `DIR` holds an empty `rustfmt.toml`. That forces
  the defaults whatever the repository's own file says; a folder with no file is an error (run).
- The first set tried failed 10 of 60 past commits, and 5 of 10 sampled findings were real. `unreachable_pub`
  caused most of it and is out. Two repositories is a small base for the set that remains.
## What no tool does yet

- **Data that flows from an input to a dangerous call across files**, during the work. The linters see one
  file, and so does Semgrep's free engine. GitHub's code scanning follows the flow, for a public repository
  and at the pull request only (`proposals/licensed-tools.md`). For a private one this stays the security
  seat's work.
- **Dead code in Python** with few false reports. Recorded only.
- **A weakened test**, told apart from a moved one. Four tools published for it this year were tried or read;
  the one with numbers had three findings in 300 pull requests, all wrong (reported). So it is a fact for the
  triage step.
- **A breaking change to a migration** outside Postgres. Atlas's lint needs an account; sqlfluff checks style
  only.
- **Whether a test goes through a public interface or mocks the project's own code.** Text, and the sweep.
- **Design.** The sweep.

Three things were looked for and not found: a measurement that a limit on a source file's size helps a model;
a measurement of strict settings against an agent's success rate; and any report on agents keeping a linter's
version current.

## What is not proposed

- **A rule set for ast-grep shipped by Rail.** Twelve rules written for Go and Rust were run on four real
  repositories and none came near the bar; the best had 1 real finding in 5 (run). A project writes the rule
  it needs, after the review finding that shows the need.
- **A check after each edit.** See part 3.
- **A model that judges design at each ship.** It costs most of a second review and brings changes nobody
  asked for (part 14).
- **Scenarios kept outside the repository**, as StrongDM keeps them. Rail's state lives in git, and the
  nearest thing it has is a contract's `Check:` lines, which a worker cannot change without an `amend` that is
  asked about. Whether that is near enough is for the numbers of part 14 to show.
- **A threshold in a settings file**: lines in a function, branches, arguments, a coverage share.
- **A linter rule about how code reads to a person.**

## Order

Each step is useful without the next, and the first two need no wording a model reads.

1. **Facts the engine already has or nearly has.** One ship gives every fact (4). `rail check` (2). The fix
   step (5). Test counts (9). Characters nobody sees (12). The scope hook (1).
2. **The sensors' plumbing.** Formats and rule ids (6). Compared with the base (7). The profiles' settings and
   sensors, with the past-commit run for each rule as that profile's test (16). Pinned versions (17). The
   general tools table, Semgrep's rules among them once they have had that run.
3. **The tests.** New tests on old code (8). Coverage of added lines (10). Surviving changes (11). The
   weakened-test facts (12). The new-dependency check (13).
4. **Wording, which needs runs with a model.** The Stop hook's reason (3). The review's lines and `about`
   (14). The sweep's facts and sections (15).

## Open decisions

1. **The Stop hook blocks a worker's turn**, twice at most (3). It changes a rule the guards page states.
2. **Which design facts block.** Proposed: a clone the change introduces blocks, since it is cheapest to fix
   while the worker holds the context; growth in complexity and new public names nobody uses are recorded for
   the sweep.
3. **An uncovered added line and a surviving change block** unless a `not tested:` line names them (10, 11).
   The other choice is to give them to the reviewer as facts only.
4. **Strict type rules by count** (16): blocking from the first day in a new project, recorded in an adopted
   one until the base is clean.
5. **Rail ships the settings** and a project does not edit them (16). The other choice is a starting file that
   `rail init` writes into the project, which a change could then loosen unless the file is a person's path.
6. **The engine commits the fixes** on the worker's branch (5), or leaves them in the worktree for the worker
   to commit.
7. **fallow** in the TypeScript profile, given its age and its one maintainer.
8. **`erasableSyntaxOnly`** in the TypeScript set: it refuses `enum`, which much existing code uses.
9. **Private access from tests.** basedpyright's `reportPrivateUsage` is off as taste. On for test files only,
   it would hold "a test goes through the public interface" for Python. Not tried.

## Not verified

- No part of this ran inside Rail: every run was a tool on a repository, or Claude Code with a hook.
- The past-commit counts are from commits people wrote, 40 or fewer for each repository. What a model's
  commits trip is not known, and it is the number that matters.
- The hook runs used the smallest model. A larger one may act on added context after an edit.
- No wording proposed here was tried with a model.
- The reported numbers come from the sources named and were not reproduced. Several are a vendor's own.
- Semgrep's rules were run on planted files only. How often they fire on real commits, and how often they are
  right, is not known for any language.
- deps.dev's answer for a package that does not exist, and its coverage of each registry, were read and not
  called.
