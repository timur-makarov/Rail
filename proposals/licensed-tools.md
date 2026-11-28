# Tools with terms: what could be built

This page is a proposal. None of it is implemented. It lists the tools whose terms ask something of whoever
uses them: which of them Rail could fetch and switch on from the start, which a project adds itself, and what
Rail must never do. Status: written 2026-11-28 from the licence texts and from runs made that day (Semgrep
1.187.0, Opengrep 1.27.1, gitleaks 8.24.2 and 8.30.1); each line that was not run says so. It is a reading of
the texts and not legal advice. `proposals/checks.md` has the tools that come with no such terms.

## Whose the terms are

**Whoever runs a tool is the one its terms bind.** A project that copies Rail runs the tools on its own code,
on its own machine, so using them within their terms is the project's to answer for. Rail naming a tool, or
fetching it from its owner onto the project's machine, passes nothing on: the project gets the tool from
whoever owns it. So Rail can have these tools from the start, switched on, and say in the README what each one
asks.

**A tool's licence does not decide whether Rail may run it.** Rail starts every tool as a separate program, so
a tool under the GPL, the LGPL or the AGPL puts no condition on Rail or on the project it checks.
golangci-lint, shellcheck and hadolint are under the GPL and are ordinary tools for Rail.

A line in the README cannot cover three things, because they are Rail's own acts or need a person's:

- **Rail's repository holds none of it.** Rail is copied into every project, so whatever its repository holds,
  Rail distributes: Semgrep's rules, a rule set made from them, the CodeQL program, and a test fixture that
  quotes a rule are all out. They are fetched when a machine is set up.
- **A default must not put a project in breach without its knowing.** Where the terms depend on what the
  project is, Rail switches a tool on only when it can see that the project fits, and otherwise leaves it to
  the project.
- **An account, or code and secrets sent to a service,** needs a person who creates the account and agrees to
  what leaves the machine.

## The tools

| Tool | The term | From the start | The project's own act |
|---|---|---|---|
| Semgrep's rules (`semgrep/semgrep-rules`, and the registry sets such as `p/python`), run by Semgrep or by Opengrep | Both engines are LGPL-2.1 and ship no rule. The rules are under the Semgrep Rules License v1.0: "You may use the rules only for your own internal business purposes. This license does not allow you to distribute the rules, or to make them available to others as a service." Checking one's own code is that use on a plain reading | On: fetched at one commit when the machine is set up, kept outside the repository (part 1) | Switch it off. Never commit the rules. A project that analyses other people's code as a service is not covered |
| TruffleHog | AGPL-3.0, which is no obstacle. By default it verifies each candidate secret by calling the service the secret belongs to; `--no-verification` turns that off (read, not run) | On, with `--no-verification` (part 2) | Turn verification on: every candidate string then goes to a third party |
| CodeQL | The queries are MIT. The program's terms allow analysis of a codebase under an OSI-approved licence, and automated analysis only when that codebase is hosted on GitHub.com; private code needs GitHub's paid code security. The program may not be redistributed (read, not run) | Off. `rail doctor` tells a public repository to turn on GitHub's code scanning, which runs CodeQL on GitHub's side (part 3) | Turn on code scanning, or run the program itself where the terms fit |
| Snyk, Socket and other hosted scanners | An account, and the project's manifest or code sent to the service (read, not run) | Off | Add the scanner as a required check on GitHub |
| Bearer CLI | Elastic License 2.0: it may not be offered to others as a service (read, not run) | Off | Run it as a sensor on its own code |

Opengrep's own way to get rules changes nothing: `--config auto` downloads from semgrep.dev, 1,074 rules,
1,056 of them under the Semgrep Rules License and 18 under the AGPL-3.0 (run). `opengrep/opengrep-rules` is
LGPL-2.1 with the Commons Clause, says it is "intended for research, testing & benchmarking", and had its last
commit on 2025-01-26.

Rule sets that anyone may pass on do exist, and they are small. `elttam/semgrep-rules` is MIT and has 5
Python, 13 JavaScript and TypeScript and 14 Go rules, most of which mark entry points for an audit: on a file
with a command injection, an `eval` of user input and MD5 it reported the route handler and nothing else
(run). `0xdea/semgrep-rules` is MIT and covers C only. `trailofbits/semgrep-rules` is AGPL-3.0 and has 24
Python, 18 JavaScript and TypeScript, 18 Go and 1 Rust rule; it reported nothing on that file (run). The rules
in GitLab's `sast-rules` carry the licence of their folder (LGPL-3.0, LGPL with the Commons Clause, or
GitLab's own), not the MIT licence at the repository's root. So a rule set with real coverage is one that is
fetched, not one Rail carries.

## What already works

- **A project can run any of these today as a sensor** (`rail docs sensors`). A sensor is a command that
  prints `path:line: message`, and only a line the change adds fails. Semgrep's `--vim` output has that shape
  (run):

  ```toml
  [[sensors]]
  id = "semgrep"
  command = 'semgrep scan --config "$HOME/.cache/semgrep-rules/python" --metrics=off --vim --error -q .'
  fix = "Fix what the rule names, or answer it with a SENSOR(NN) comment that says why it is wrong here."
  ```

  Semgrep exits 0 with findings unless `--error` is given; with it the exit is 1, which a sensor reads as
  violations (run). `--metrics=off` stops the usage data Semgrep sends by default.
- **A change to a sensor is a person's to merge.** `.rail/config.toml` and `.rail/sensors/**` are in
  `person_paths`.
- **A red required check returns the ticket to the agent** (`rail docs github`). Code scanning, or a hosted
  scanner's check, made required in the ruleset, already stops a merge and brings the ticket back.

## What would be built

### 1. Semgrep's rules, fetched, pinned and on

The linters of a language profile see one kind of mistake each. Semgrep's rules add security patterns for
every language Rail serves, and they are the widest set there is that costs nothing.

- **Build:** setting up a machine (`rail provision`, and the CI job) clones `semgrep/semgrep-rules` at one
  commit into a folder outside the repository. Each profile has a sensor like the entry above for its
  language's folder of rules. The commit is named beside the tools' versions, and a ticket moves it
  (`proposals/checks.md`, part 17). One line of `.rail/config.toml` switches the sensor off.
- **Why pinned:** `--config p/python` fetches whatever the registry serves that day, so the same change can
  pass on Monday and fail on Tuesday, and a ship and its CI run can disagree.
- **Why outside the repository:** a public repository that holds the rules distributes them. The folder is in
  no worktree, so no ticket can commit it.
- **Before it is on:** the rules run over past commits like every other rule (`proposals/checks.md`, rule 9),
  folder by folder, and only what fires seldom and is mostly right blocks. That run was not made: the rules
  were tried on planted files only.
- **Cost:** the machine must reach github.com when it is set up. A CI runner is a new machine every run, so it
  clones every run; the time was not measured. Which engine runs the rules is open: Semgrep sends usage data
  unless told not to, and Opengrep is younger.

### 2. A second secret scanner, without verification

gitleaks, which Rail runs, matches patterns. TruffleHog has other patterns, and it can also tell whether a
secret is live by calling the service it belongs to.

- **Build:** TruffleHog with `--no-verification` as a sensor of every project. With verification on, every
  candidate string goes to a third party, and that is the kind `data-exposure` (`rail docs kinds`): the ticket
  that turns it on is a person's.
- **Cost:** one more tool on every machine. What it finds beyond gitleaks was not measured, and it should be
  before this is built. One thing was: a test token made of the alphabet in order is skipped by gitleaks on
  purpose, so a test of a secret scanner needs a random token.

### 3. Nothing says that a public repository has code scanning off

CodeQL follows data from an input to a dangerous call across files, which no tool Rail runs does. For a public
repository it is free and runs on GitHub's side. Rail says nothing when it is off.

- **Build:** a line in `rail doctor`: for a public repository, whether default code scanning is configured
  (`GET /repos/OWNER/REPO/code-scanning/default-setup`), with the link to the settings page when it is not.
  The line informs and fails nothing: a private repository without the paid product cannot turn it on. Not
  tried.
- **Not built:** running the CodeQL program on the worker's machine by default. Whether a project may use it
  depends on its licence and on where it is hosted, and a project that copies Rail and keeps its code private
  would be in breach from its first ship.
- **Cost:** one REST call in `rail doctor`. Code scanning answers at the pull request and not during the work.

### 4. A red code-scanning check names no line

When GitHub's code scanning fails a pull request, the ticket comes back with the check's name. The worker has
to find the alerts itself.

- **Build:** on such a return the engine reads the alerts for the pull request's merge ref (`GET
  /repos/OWNER/REPO/code-scanning/alerts?ref=refs/pull/N/merge`) and puts each into the brief as `path:line:
  rule: message`, the form a sensor's violations have. Not tried.
- **Cost:** one REST call for each return, and the token needs the `security_events` read permission, which a
  cloud session's token may not have.

### 5. The README says what each tool asks

- **Build:** a section of the README, "Tools with terms", with one line for each tool Rail fetches or switches
  on: what its terms ask of the project, in the terms' own words, and the config line that switches it off.
  `rail init` prints the same lines in its receipts, and `rail doctor` lists which of these tools are on.
- **Build:** a page `rail docs licensed-tools` for the tools a project adds itself (the CodeQL program, a
  hosted scanner, Bearer): one tested entry each, with the term beside it.
- **Cost:** text to keep true as the terms change. Each entry needs a run on a machine with the tool.

## What is not proposed

- **Rules in Rail's repository**, under any name. A set translated or reworded from Semgrep's rules is a set
  made from them, and a fixture that quotes one distributes it.
- **Verification of secrets by default.** It sends candidate secrets out.
- **A hosted scanner by default.** Nobody but a person can create its account.
- **The CodeQL program by default.** See part 3.

## Open decisions

- Whether Semgrep's rules are on before their run over past commits, or only after it.
- Semgrep or Opengrep as the engine that runs them.
- Whether part 4 is worth a token permission that every project then has to grant.
