# Tools with terms: what could be built

This page is a proposal. None of it is implemented. It lists the tools Rail does not ship or switch on because
of their terms, what a project that accepts those terms would gain, how each could be built, and what it would
cost. Status: written 2026-11-28 from the licence texts and from runs made that day (Semgrep 1.187.0, Opengrep
1.27.1, gitleaks 8.24.2 and 8.30.1); each line that was not run says so.

## Which terms matter

A tool's licence does not decide whether Rail may run it. Rail starts every tool as a separate program, so a
tool under the GPL, the LGPL or the AGPL puts no condition on Rail or on the project it checks. golangci-lint,
shellcheck and hadolint are under the GPL and are ordinary tools for Rail.

No licence read for this page has an exception for open-source or non-commercial use that Rail could rely on.
Three kinds of terms do matter:

- **Rail may not pass the thing on.** Rail is copied into every project, so whatever Rail ships, it
  distributes.
- **The terms say whose code may be analysed.** Rail cannot know that for the project it runs in.
- **The tool needs an account, or sends the project's code or secrets to a service.** A person has to agree to
  that for the project.

## The tools

| Tool | The term | What Rail cannot do | What a project can do |
|---|---|---|---|
| Semgrep's rules (`semgrep/semgrep-rules`, and the registry sets such as `p/python`) | Semgrep Rules License v1.0: "You may use the rules only for your own internal business purposes. This license does not allow you to distribute the rules, or to make them available to others as a service." | Ship a rule, or a set made from the rules | Fetch the rules itself and run them, when its owner reads its use as covered. The text does not mention open-source or non-commercial use |
| Opengrep with fetched rules | The engine is LGPL-2.1 and ships no rule. `--config auto` downloads from semgrep.dev: 1,074 rules, 1,056 of them under the Semgrep Rules License and 18 under the AGPL-3.0 (run). `opengrep/opengrep-rules` is LGPL-2.1 with the Commons Clause, says it is "intended for research, testing & benchmarking", and had its last commit on 2025-01-26 | The same as for Semgrep: the rules are the same rules | The same |
| CodeQL | The queries are MIT. The CLI's terms allow analysis of a codebase under an OSI-approved licence, and automated analysis only when that codebase is hosted on GitHub.com; private code needs GitHub's paid code security. The CLI may not be redistributed (read, not run) | Ship the CLI, or run it in a project whose licence Rail does not know | Turn on GitHub's code scanning, which runs CodeQL on GitHub's side |
| TruffleHog | AGPL-3.0, which is no obstacle. By default it verifies each candidate secret by calling the service the secret belongs to; `--no-verification` turns that off (read, not run) | Switch on a step that sends candidate secrets to third parties | Run it with `--no-verification`, or accept the verification |
| Snyk, Socket and other hosted scanners | An account, and the project's manifest or code sent to the service (read, not run) | Create the account or agree to the service's terms | Add the scanner as a required check on GitHub |
| Bearer CLI | Elastic License 2.0 (read, not run) | Offer it to others as a service | Run it on its own code |

Rule sets a third party may pass on do exist, and they are small. `elttam/semgrep-rules` is MIT and has 5
Python, 13 JavaScript and TypeScript and 14 Go rules, most of which mark entry points for an audit: on a file
with a command injection, an `eval` of user input and MD5 it reported the route handler and nothing else
(run). `0xdea/semgrep-rules` is MIT and covers C only. `trailofbits/semgrep-rules` is AGPL-3.0 and has 24
Python, 18 JavaScript and TypeScript, 18 Go and 1 Rust rule; it reported nothing on that file (run). The rules
in GitLab's `sast-rules` carry the licence of their folder (LGPL-3.0, LGPL with the Commons Clause, or
GitLab's own), not the MIT licence at the repository's root. So there is no permissive set with real coverage:
security rules Rail ships are rules Rail writes, or rules of the linters a language profile already runs.

## What already works

- **A project can run any of these today as a sensor** (`rail docs sensors`). A sensor is a command that prints
  `path:line: message`, and only a line the change adds fails. Semgrep's `--vim` output has that shape (run):

  ```toml
  [[sensors]]
  id = "semgrep"
  command = 'semgrep scan --config "$HOME/.cache/semgrep-rules/python" --metrics=off --vim --error -q .'
  fix = "Fix what the rule names, or answer it with a SENSOR(NN) comment that says why it is wrong here."
  ```

  Semgrep exits 0 with findings unless `--error` is given; with it the exit is 1, which a sensor reads as
  violations (run). `--metrics=off` stops the usage data Semgrep sends by default.
- **A person agrees by merging.** `.rail/config.toml` and `.rail/sensors/**` are in `person_paths`, so the
  ticket that adds such a sensor is a PERSON ticket, and the person who merges it is the one who accepts the
  tool's terms for the project.
- **A red required check returns the ticket to the agent** (`rail docs github`). Code scanning, or a hosted
  scanner's check, made required in the ruleset, already stops a merge and brings the ticket back.

## What a project would miss

### 1. The rules are not pinned

`--config p/python` fetches whatever the registry serves that day, so the same change can pass on Monday and
fail on Tuesday, and a ship and its CI run can disagree.

- **Build:** the project's `provision` command clones `semgrep/semgrep-rules` at one commit into a folder
  outside the repository, and the sensor names that folder, as in the entry above. The commit is a line in
  `.rail/config.toml`; a ticket moves it. The rules stay out of the repository, because a public repository
  that holds them distributes them.
- **Cost:** no engine code. A CI runner is a new machine every run, so it clones every run; the time was not
  measured.

### 2. A red code-scanning check names no line

When GitHub's code scanning fails a pull request, the ticket comes back with the check's name. The worker has
to find the alerts itself.

- **Build:** on such a return the engine reads the alerts for the pull request's merge ref
  (`GET /repos/OWNER/REPO/code-scanning/alerts?ref=refs/pull/N/merge`) and puts each into the brief as
  `path:line: rule: message`, the form a sensor's violations have. Not tried.
- **Cost:** one REST call for each return, and the token needs the `security_events` read permission, which a
  cloud session's token may not have.

### 3. Nothing says that a public repository has code scanning off

For a public repository CodeQL is free and runs on GitHub's side, and it is the widest security check
available to an open-source project. Rail says nothing when it is off.

- **Build:** a line in `rail doctor`: for a public repository, whether default code scanning is configured
  (`GET /repos/OWNER/REPO/code-scanning/default-setup`), with the link to the settings page when it is not.
  The line informs and fails nothing: a private repository without the paid product cannot turn it on. Not
  tried.
- **Cost:** one REST call in `rail doctor`.

### 4. Verified secrets

gitleaks, which Rail runs, matches a pattern and cannot say whether a secret is live. TruffleHog can, by
calling the service.

- **Build:** nothing in the engine. A project adds TruffleHog as a sensor with `--no-verification`. With
  verification on, every candidate string goes to a third party, and that is the kind `data-exposure`
  (`rail docs kinds`): the ticket that turns it on is a person's.
- **Cost:** none. What a second pattern scanner finds beyond gitleaks was not measured. One thing was: a test
  token made of the alphabet in order is skipped by gitleaks on purpose, so a test of a secret scanner needs a
  random token.

### 5. A project has to write each entry itself

The entries above are short, and each took a run to get right: the output format, the exit codes, the flag
that stops the tool from sending usage data.

- **Build:** a page `rail docs licensed-tools` with one tested entry for each tool, the term the project
  accepts next to it, and the `provision` line it needs. A page and not a pack: a pack has commands, and this
  has none.
- **Cost:** a page to keep true as the tools change. Each entry needs a run on a machine with the tool.

## What is not proposed

- **Shipping rules under another name.** A set translated or reworded from Semgrep's rules is a set made from
  them.
- **Fetching rules by default.** A default is Rail choosing for every project, and the terms are the
  project's to accept.
- **Running the CodeQL CLI from Rail.** GitHub runs it within its own terms, and a required check already
  brings the result back.

## Open decisions

- Whether Rail should name these tools in its docs at all, or leave them to each project.
- Whether part 2 is worth a token permission that every project then has to grant.
