# Tools a project adds

Rail brings its own checks for Python, TypeScript, Go and Rust (`rail docs sensors`, `rail docs languages`).
Every other tool is the project's to add. This page has one entry for each of twenty such tools: what it finds,
how to get it onto a machine, and the entry to copy into `.rail/config.toml`. Each entry that is marked as run was
run on 2026-11-28, on Linux x86-64, at the version it names: the command, through `bash -o pipefail -c` as Rail
runs it, on a scratch repository with a planted mistake and without one. Six of them were also run through Rail
itself, as a ticket whose ship the planted line failed: squawk, lychee, grimp, `go mod tidy`, cargo-machete and
TruffleHog. The last section lists what was not run, and why.

## Before the entries

**A sensor must never read a crash as clean.** Rail reads a sensor's exit code first. An exit in `ok_exit`
passes; one in `violations_exit` has its output read, and only lines of the form `path:line: message` count
(`path:12-18:` and `path:12:5:` too). When the exit is one of violations and no line has that form, Rail records
the step as could not run: many of these tools exit 1 for a finding and for a file they cannot read alike. That
catches a tool that fails and prints nothing readable. It does not catch a tool that exits 0 when it fails
(cargo-machete on a `Cargo.toml` it cannot parse, apidiff on a breaking change), one that prints its findings in
another form (JSON, a location on a line of its own, lines counted from 0), or one whose error text happens to
hold a `path:line:`. Where a tool does any of these, the entry gives a wrapper that reads the tool's output (its
JSON where it has one) and exits 0 for clean, 1 for findings, 2 for a crash and 127 for a missing tool; Rail
records the last two as "could not run". Most Python wrappers below hold these lines, with
`sys.excepthook = crashed`, so that an exception of their own exits 2 and not Python's 1:

```python
def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)
```

**Where a wrapper lives.** In `.rail/sensors/`, and the command reads it through `$RAIL_SENSORS`, which holds the
base branch's copy of that folder: a ticket that edits a wrapper changes nothing for its own ship, and
`.rail/sensors/**` is in `person_paths`, so a person merges any change to it. The folder is outside the worktree,
so a wrapper must not expect to find the project's files beside itself (the eslint-plugin-security entry shows
where this bites).

**How a tool gets onto a machine.** Rail installs only the tools of its own list. For any other tool:

- On a cloud machine and on a CI runner, `[commands] provision` installs it. It runs as root, once per machine,
  from `rail provision`. On a person's own computer it never runs; `rail provision` shows it and the person runs
  the install themselves.
- Every command the engine runs has `~/.local/bin` (or the `bin` folder of `RAIL_TOOLS_DIR`) on its `PATH`, so a
  binary placed there is found by a sensor even when the person's own shell does not have that folder.
- Pin the version and check the download's sha256. One way that works for every binary below: a script
  `.rail/sensors/install.sh` that takes the folder to install into, and

  ```toml
  [commands]
  provision = "bash .rail/sensors/install.sh /usr/local/bin"
  ```

  ```bash
  # .rail/sensors/install.sh FOLDER: the project's own tools, pinned and checked
  set -euo pipefail
  DEST="$1"; T=$(mktemp -d)
  get() { curl -fsSL -o "$T/$2" "$1" && echo "$3  $T/$2" | sha256sum -c - >/dev/null; }
  # one `get` line and one install line for each tool, from its entry below
  rm -rf "$T"
  ```

  On a person's own machine: `bash .rail/sensors/install.sh ~/.local/bin`. The `get` and install lines of every entry
  that has them were run through this script into a scratch folder in place of `/usr/local/bin`, and each binary
  printed its version.
- Where a sensor's command starts with `python3`, `git` or `uv`, add `tools = ["the-tool"]` to the entry. `rail
  doctor` checks the first name in `tools` (else the command's first word) and names a sensor whose tool is not
  on the machine, before a ship finds out. A name that is not on Rail's own list is checked, not installed.

**How to read an entry.** What the tool finds and when a project wants it; how to install it; the entry; what
was run and seen, with the exit codes for a clean run, a finding, a crash and a missing tool; the quirks that bite;
and, for a tool with terms, what the terms ask and what leaves the machine. "Through Rail" means the entry ran as a
ship step of a real ticket. The `fix` line of an entry is text the worker reads beside each violation.

## actionlint

Checks GitHub workflow files: expressions, types, contexts, job dependencies, unsafe use of untrusted input in
`run:`, and, when shellcheck is on the machine, the shell of each `run:` script. For any project with workflows.

Install (1.7.12, MIT):

```bash
get https://github.com/rhysd/actionlint/releases/download/v1.7.12/actionlint_1.7.12_linux_amd64.tar.gz a.tgz 8aca8db96f1b94770f1b0d72b6dddcb1ebb8123cb3712530b08cc387b349a3d8
tar -xzf "$T/a.tgz" -C "$DEST" actionlint
```

```toml
[[sensors]]
id = "actionlint"
paths = [".github/workflows/**"]
command = "actionlint -oneline"
ok_exit = [0]
violations_exit = [1]
fix = "Fix what actionlint names. A value from the event goes into a script through env:, never inside ${{ }}."
```

Run (command only). Planted `run: echo "${{ github.event.head_commit.message }}"` and `${{ matrix.os }}` with no
matrix:

```
.github/workflows/ci.yml:8:24: "github.event.head_commit.message" is potentially untrusted. avoid using it directly in inline scripts. ...
.github/workflows/ci.yml:9:23: property "os" is not defined in object type {} [expression]
```

Exit codes: clean 0; findings 1; a workflow that is not valid YAML 1, reported as `ci.yml:1:0: could not parse as
YAML` (so it fails the ship like a finding); an unknown flag 2; a named file that is missing, or no
`.github/workflows` folder at all, 3; not installed 127.

Quirks:

- Without shellcheck on `PATH` it skips the shell of `run:` scripts and says nothing: `run: rm -rf $DIR/build`
  exited 0 without it and 1 with it (`SC2086`). Install shellcheck too.
- A workflow is of the kind `runs-with-secrets` in the seed's `[kinds]`, so a change to one is a person's to merge
  whatever the sensor says.

## zizmor

Security audits of GitHub workflows and actions: template injection, `pull_request_target` with a checkout of the
pull request, credentials left in the checkout, actions not pinned to a commit, permissions wider than needed.
Beside actionlint, which checks correctness.

Install (1.33.1, MIT): `uv tool install zizmor==1.33.1`, which puts it in `~/.local/bin`.

```toml
[[sensors]]
id = "zizmor"
paths = [".github/workflows/**", ".github/actions/**", "**/action.yml", "**/action.yaml", ".github/dependabot.yml"]
command = '''zizmor --offline --no-progress --format github . | sed -E 's/^::[a-z]+ file=([^,]+),line=([0-9]+),title=([^:]+)::[^ ]+ /\1:\2: \3: /' '''
ok_exit = [0]
violations_exit = [10, 11, 12, 13, 14]
fix = "Fix what zizmor names: pin the action to a commit, set persist-credentials: false, pass event data through env:."
```

zizmor's own format puts the location on a line of its own, under the message, and its `--format github` prints
`::error file=PATH,line=N,title=RULE::...`; the `sed` turns that into `PATH:N: RULE: message`. With `pipefail`
the pipe exits with zizmor's code.

Run (command only). Planted a workflow on `pull_request_target` that checks out the pull request's head and echoes
its title:

```
.github/workflows/ci.yml:7: artipacked: credential persistence through GitHub Actions artifacts: does not set persist-credentials: false
.github/workflows/ci.yml:4: excessive-permissions: overly broad permissions: default permissions used due to no permissions: block
.github/workflows/ci.yml:2: dangerous-triggers: use of fundamentally insecure workflow trigger: pull_request_target is almost always used insecurely
.github/workflows/ci.yml:10: template-injection: code injection via template expansion: may expand into attacker-controllable code
.github/workflows/ci.yml:7: unpinned-uses: unpinned action reference: action is not pinned to a hash (required by blanket policy)
```

Exit codes: clean 0; findings 10 plus the highest severity found: 12 (low, seen with `--persona pedantic`), 13
(medium), 14 (high); 10 and 11 were not seen. No input it can audit 3; a named file that is missing 1; not
installed 127.

Quirks:

- A workflow zizmor cannot parse is skipped with a warning, and the run exits 0 on the others. actionlint reports
  it, so run both.
- `--offline` matters: with a GitHub token in the environment zizmor also runs audits that call GitHub's API.
- A crash prints a Rust backtrace with lines such as `at ./csu/libc-start.c:360:3`, which match the line pattern;
  the exit (1 or 3) is not a violations code, so they are never read.

## shellcheck

Bugs in shell scripts: unquoted variables, `cd` without a check, word splitting, syntax the shell will not parse.
For any project that keeps scripts.

Install (0.11.0, GPL-3.0, which puts no condition on a project that runs it):

```bash
get https://github.com/koalaman/shellcheck/releases/download/v0.11.0/shellcheck-v0.11.0.linux.x86_64.tar.xz s.txz 8c3be12b05d5c177a04c29e3c78ce89ac86f1595681cab149b65b97c4e227198
tar -xJf "$T/s.txz" -C "$DEST" --strip-components=1 shellcheck-v0.11.0/shellcheck
```

```toml
[[sensors]]
id = "shellcheck"
paths = ["**/*.sh", "**/*.bash"]
command = '''mapfile -t f < <(git ls-files --cached --others --exclude-standard -- "*.sh" "*.bash"); [ ${#f[@]} -eq 0 ] || shellcheck -f gcc "${f[@]}"'''
tools = ["shellcheck"]
ok_exit = [0]
violations_exit = [1]
fix = "Quote the variable, check the cd, or give the script a shebang, as the SC code's page says."
```

Run (command only). Planted `rm -rf $1/build` and a script with no shebang:

```
scripts/bad.sh:3:8: note: Double quote to prevent globbing and word splitting. [SC2086]
scripts/noshebang.sh:1:1: error: Tips depend on target shell and yours is unknown. Add a shebang or a 'shell' directive. [SC2148]
```

Exit codes: clean, or no shell script at all, 0; findings 1, a script that does not parse among them (`SC1073`);
a file that is missing 2; an unknown option 3; not installed 127.

Quirks:

- A file with no shebang is an error for that alone (`SC2148`). Add the shebang, or a `# shellcheck shell=bash`
  line.
- Do not feed it through `xargs`: `xargs` turns every exit from 1 to 125 into 123, so a finding and a missing file
  look the same. The `mapfile` line keeps shellcheck's own code.
- A script without a `.sh` or `.bash` name (`bin/deploy`) is not found; name it in the command and in `paths`.
- `git ls-files --cached` lists a file deleted in the worktree and not yet committed; `rail sensors` before the
  commit then reports exit 2. At the ship the deletion is committed and the file is gone from the list.

## hadolint

Dockerfile mistakes: an image tag `latest`, unpinned packages, `apt-get` without cleaning, `cd` in a `RUN`, a pipe
without `pipefail`. Its own shellcheck pass reads each `RUN`.

Install (2.15.1, GPL-3.0):

```bash
get https://github.com/hadolint/hadolint/releases/download/v2.15.1/hadolint-linux-x86_64 hadolint c7187db94eeeeca956519a6af171adc31453941a1e777961f6e680f697c8c507
install -m 755 "$T/hadolint" "$DEST/hadolint"
```

It needs a wrapper. Its `tty` format prints `app/Dockerfile:4 DL3066 info: ...` with no colon after the line, and
its `gnu` format prints `hadolint:app/Dockerfile:4: ...`; neither matches. It exits 1 for a finding, for a file it
cannot read and for an unknown option, and the backtrace it prints on a crash holds lines that do match
(`called at libraries/ghc-internal/src/GHC/Internal/IO.hs:260:11 in ...`). With `--no-fail` it exits 0 whatever it
finds and 1 only when it fails, and its JSON is read.

```python
# .rail/sensors/hadolint.py
"""hadolint on the Dockerfiles, one `path:line: message` a finding. Exit 0 clean, 1 findings, 2 crash."""
import json
import os
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
PATTERNS = ["*Dockerfile", "*Dockerfile.*", "*.Dockerfile", "*Containerfile"]
names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *PATTERNS],
                       capture_output=True, text=True, check=True).stdout.split("\0")
files = sorted({n for n in names if n and os.path.isfile(n)})
if not files:
    sys.exit(0)
config = os.path.join(os.environ.get("RAIL_SENSORS", ""), "hadolint.yaml")  # the base branch's, if there is one
command = ["hadolint", "-f", "json", "--no-fail", *(["--config", config] if os.path.exists(config) else []), *files]
try:
    run = subprocess.run(command, capture_output=True, text=True)
except FileNotFoundError:
    print("hadolint is not on PATH", file=sys.stderr)
    sys.exit(127)
found = json.loads(run.stdout) if run.returncode == 0 else None
if found is None:
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
for f in found:
    print(f"{f['file']}:{f['line']}: {f['code']} {f['level']}: {f['message']}")
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "hadolint"
paths = ["**/Dockerfile", "**/Dockerfile.*", "**/*.Dockerfile", "**/Containerfile"]
command = 'python3 "$RAIL_SENSORS/hadolint.py"'
tools = ["hadolint"]
ok_exit = [0]
violations_exit = [1]
fix = "Do what the DL rule asks: pin the image and the packages, clean the apt lists, use WORKDIR, set pipefail."
```

Run (command only). Planted `FROM python:latest`, `apt-get install -y curl` and `curl ... | sh`:

```
app/Dockerfile:1: DL3007 warning: Using latest is prone to errors if the image will ever update. Pin the version explicitly to a release tag
app/Dockerfile:2: DL3008 warning: Pin versions in apt get install. Instead of `apt-get install <package>` use `apt-get install <package>=<version>`
app/Dockerfile:3: DL4006 warning: Set the SHELL option -o pipefail before RUN with a pipe in it. ...
```

Exit codes of the wrapper: clean 0; findings 1; hadolint failing (a stand-in that exits 1) 2; not installed 127.
A Dockerfile that does not parse is a finding, `DL1000`.

Quirks:

- It says nothing about `curl ... | sh` beyond the missing `pipefail`.
- It reads a `.hadolint.yaml` in the repository, which a ticket can change; the wrapper passes `--config` with
  the base branch's `.rail/sensors/hadolint.yaml` when that file exists, and then a broken `.hadolint.yaml` in the
  repository was ignored. A broken file named by `--config` was ignored too, with no error: check it by hand.

## squawk

Postgres migrations that lock a busy table or rewrite it: an index built without `CONCURRENTLY`, `SET NOT NULL`
on a large table, a column type change, a missing `lock_timeout`. For a project whose migrations are plain SQL
(or that can render them to SQL first).

Install (2.74.0):

```bash
get https://github.com/sbdchd/squawk/releases/download/v2.74.0/squawk-linux-x64 squawk 62e2df12169cfdc77bb5f151261cdce419db9b72c49816d6fbcc421314bf1083
install -m 755 "$T/squawk" "$DEST/squawk"
```

It needs a wrapper. Its `gcc` format counts lines from 0 (a statement on line 2 is printed as line 1), so it would
fail the line above the one the change adds. It exits 1 for a finding and for a file it cannot find alike.

```python
# .rail/sensors/squawk.py
"""squawk on the SQL migrations, one `path:line: message` a finding. squawk counts lines from 0, and exits 1 for a
finding and for a file it cannot read alike, so its JSON is read. Exit 0 clean, 1 findings, 2 crash.

python3 squawk.py PATHSPEC...  (git pathspecs of the migrations; every `migrations` folder when none is given)"""
import json
import os
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
PATTERNS = sys.argv[1:] or ["*migrations/*.sql"]
OFF = "prefer-robust-stmts,prefer-bigint-over-int"  # rules of style, not of a lock or a rewrite
names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", *PATTERNS],
                       capture_output=True, text=True, check=True).stdout.split("\0")
files = sorted({n for n in names if n and os.path.isfile(n)})
if not files:
    sys.exit(0)
try:
    run = subprocess.run(["squawk", "--reporter", "json", "--exclude", OFF, *files], capture_output=True, text=True)
except FileNotFoundError:
    print("squawk is not on PATH", file=sys.stderr)
    sys.exit(127)
try:
    found = json.loads(run.stdout)
except ValueError:
    found = None
if run.returncode not in (0, 1) or not isinstance(found, list):
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
for f in found:
    advice = f" ({f['help']})" if f.get("help") else ""
    print(f"{f['file']}:{f['line'] + 1}: {f['rule_name']}: {f['message']}{advice}")
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "squawk"
paths = ["db/migrations/**"]
command = 'python3 "$RAIL_SENSORS/squawk.py" "db/migrations/*.sql"'
tools = ["squawk"]
ok_exit = [0]
violations_exit = [1]
fix = "Take no long lock: build the index CONCURRENTLY, set lock_timeout first, add NOT NULL through a CHECK."
```

Through Rail. A ticket added `CREATE INDEX users_email ON users (email);` on line 2 of a new migration, beside an
old migration that has findings of its own. The ship failed at `sensors` with three lines, all on line 2, and none
in the old file:

```
db/migrations/0002_email.sql:2: require-concurrent-index-creation: during normal index creation, table updates are blocked, but reads are still allowed (use `concurrently` to avoid blocking writes)
db/migrations/0002_email.sql:2: require-lock-timeout: missing `set lock_timeout` before potentially slow `share` lock operations ...
db/migrations/0002_email.sql:2: require-statement-timeout: missing `set statement_timeout` before potentially slow operations ...
```

With `SET lock_timeout`, `SET statement_timeout` and `CREATE INDEX CONCURRENTLY IF NOT EXISTS` the ship passed.
Exit codes of the wrapper: clean 0; findings 1; squawk failing 2; not installed 127. A migration that does not
parse is a finding, `syntax-error`.

Quirks:

- Rail's seed marks `**/migrations/**` as the kind `data-loss`, so a migration ticket is a person's anyway; the
  sensor tells the worker what to fix before that.
- The two timeout rules fire on every migration that has no `SET lock_timeout` and `SET statement_timeout`. A
  project whose migration tool sets them drops them with `OFF`.
- `--assume-in-transaction` is for a migration tool that wraps each file in a transaction; not tried.
- squawk reads a `.squawk.toml` in the repository, which a ticket can change; not tried.

## lychee, offline

Links in Markdown to a file that is not there, or to an anchor no heading makes. Offline, so it reads no web page
and never fails for a site that is down. For a project with docs.

Install (0.24.2, Apache-2.0 or MIT):

```bash
get https://github.com/lycheeverse/lychee/releases/download/lychee-v0.24.2/lychee-x86_64-unknown-linux-gnu.tar.gz l.tgz 1f4e0ef7f6554a6ed33dd7ac144fb2e1bbed98598e7af973042fc5cd43951c9a
tar -xzf "$T/l.tgz" -C "$DEST" --strip-components=1 lychee-x86_64-unknown-linux-gnu/lychee
```

It needs a wrapper: its own output names a link as `[ERROR] file:///full/path/setup.md#first-step (at 5:5)`, and it
exits 2 for broken links and for an unknown flag alike, and 0 for a glob that matches nothing.

```python
# .rail/sensors/lychee.py
"""lychee, offline, on the Markdown files: a link to a file that is not there, or to an anchor no heading makes.
One `path:line: message` a broken link. Exit 0 clean, 1 broken links, 2 crash."""
import json
import os
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
names = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard", "--", "*.md"],
                       capture_output=True, text=True, check=True).stdout.split("\0")
files = sorted({n for n in names if n and os.path.isfile(n)})
if not files:
    sys.exit(0)
try:
    run = subprocess.run(["lychee", "--offline", "--include-fragments", "--no-progress", "--format", "json", *files],
                         capture_output=True, text=True)
except FileNotFoundError:
    print("lychee is not on PATH", file=sys.stderr)
    sys.exit(127)
if run.returncode not in (0, 2) or not run.stdout.strip().startswith("{"):
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
here = "file://" + os.getcwd() + "/"
found = 0
for path, links in sorted(json.loads(run.stdout)["error_map"].items()):
    for link in links:
        line = (link.get("span") or {}).get("line") or 1
        print(f"{path}:{line}: {link['url'].replace(here, '')}: {link['status']['text']}")
        found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "links"
paths = ["**/*.md"]
command = 'python3 "$RAIL_SENSORS/lychee.py"'
tools = ["lychee"]
compare = "base"
ok_exit = [0]
violations_exit = [1]
fix = "Point the link at a file and a heading that exist, or change the heading back."
```

`compare = "base"`, because the usual way to break a link is to rename the heading it points to: the broken link
is then on a line the change never touched.

Through Rail. The base had `src/guide.md` linking to `setup.md#first-steps` (fine) and to `old.md` (broken
already). A ticket renamed the heading `## First steps` to `## Getting started`. The ship failed with one line, on
a line of the base, and the old broken link failed nothing:

```
src/guide.md:3: src/setup.md#first-steps: Cannot find fragment
```

Exit codes of lychee itself: clean 0; broken links 2; an input that is missing 1; an unknown flag 2. Of the
wrapper: 0, 1, 2 (lychee failing), 127.

Quirks:

- A file that is not UTF-8 is skipped with a warning.
- The line numbers from the JSON (`span`) start at 1 and were right for every planted link.

## typos

Misspelt words in code and docs, from a list of common misspellings, so it seldom flags a word that is right. For
a project that wants its docs clean; on code it reads identifiers too.

Install (1.52.2, MIT or Apache-2.0):

```bash
get https://github.com/crate-ci/typos/releases/download/v1.52.2/typos-v1.52.2-x86_64-unknown-linux-musl.tar.gz t.tgz 3b13d1291281d39d01822e54035636487a7a0f228e70097899b1e33aeb0e7e93
tar -xzf "$T/t.tgz" -C "$DEST" ./typos
```

```toml
[[sensors]]
id = "typos"
paths = ["**/*.md"]
command = 'git ls-files --cached --others --exclude-standard -- "*.md" | typos --format brief --file-list -'
tools = ["typos"]
ok_exit = [0]
violations_exit = [2]
fix = "Correct the spelling. A word that is right goes into _typos.toml under [default.extend-words]."
```

The command names the files, so the sensor reads the same files whose change runs it; add patterns to both
`paths` and the command to read code too.

Run (command only). Planted `serivce` and `teh` in a guide and `recieve` in a comment:

```
docs/guide.md:3:5: error: `serivce` should be `service`
docs/guide.md:3:26: error: `teh` should be `the`
```

Exit codes: clean, or no file listed, 0; findings 2; a listed file that is missing 64; an unknown flag 64; a
config file it cannot parse 78; not installed 127.

Quirks:

- Its exit for a finding is 2, not 1.
- It reads `_typos.toml`, `typos.toml`, `.typos.toml` or `[tool.typos]` in `pyproject.toml`, which a ticket can
  change; a word added there by the ticket is in the diff the reviewer reads.
- `typos --write-changes` rewrites the files with the corrections (not tried).

## trivy config

Mistakes in infrastructure files: Terraform, Kubernetes manifests, Helm charts, CloudFormation, Dockerfiles. A
public bucket, a security group open to the world on port 22, a privileged container. For a project with any of
these.

Install (0.76.2, Apache-2.0). Pin it by hash; the hash below matched the checksums file of the release:

```bash
get https://github.com/aquasecurity/trivy/releases/download/v0.76.2/trivy_0.76.2_Linux-64bit.tar.gz tr.tgz bc0fc726e017b8927a62b2d3531d7a84ee01769daf5c99ed866dced54089fdbf
tar -xzf "$T/tr.tgz" -C "$DEST" trivy
```

A template, kept in `.rail/sensors/trivy.tpl`, prints one line a finding:

```
{{- range . }}{{ $t := .Target }}{{ range .Misconfigurations -}}
{{ $t }}:{{ if .CauseMetadata.StartLine }}{{ .CauseMetadata.StartLine }}-{{ .CauseMetadata.EndLine }}{{ else }}1{{ end }}: {{ .ID }} {{ .Severity }}: {{ .Title }}
{{ end }}{{ end -}}
```

```toml
[[sensors]]
id = "trivy-config"
paths = ["**/*.tf", "**/*.yaml", "**/*.yml", "**/*.json", "**/Dockerfile"]
command = 'trivy config --quiet --skip-check-update --skip-version-check --disable-telemetry --severity HIGH,CRITICAL --skip-dirs "**/node_modules" --exit-code 3 --format template --template "@$RAIL_SENSORS/trivy.tpl" .'
ok_exit = [0]
violations_exit = [3]
fix = "Change the resource so the check passes: block public access, narrow the rule, drop the privilege."
```

Run (command only). Planted an S3 bucket with no access block, a security group open on port 22, a privileged
pod and a Dockerfile with no `USER`:

```
Dockerfile:1: DS-0002 HIGH: Image user should not be 'root'
infra/main.tf:1-3: AWS-0086 HIGH: S3 Access block should block public ACL
infra/main.tf:11-11: AWS-0107 HIGH: Security groups should not allow unrestricted ingress to SSH or RDP from any IP address.
k8s/pod.yaml:7-10: KSV-0017 HIGH: Privileged
```

Exit codes: clean 0; findings 3 (the `--exit-code` it is given); a crash 1 (a path that is missing, the template
file missing); an unknown flag 1; not installed 127.

Quirks:

- Its own exit for findings is 1 only with `--exit-code 1`, and a crash is 1 too: give it 3.
- A finding about a whole file, such as no `USER`, has line 0, which is never a line a change adds; the template
  prints line 1 for it, so it fails a change that adds the file.
- A finding spans its resource (`1-3`); the engine keeps it when the change adds any line of the span.
- `--skip-check-update` uses the checks inside the binary: nothing was downloaded, and no cache folder was made.
  `--disable-telemetry` stops the usage data it otherwise sends to Aqua, and `--skip-version-check` its notices.
- `--severity HIGH,CRITICAL` leaves out a long tail of LOW findings: the privileged pod alone had 17 at all levels.

## deptry

A Python import of a package the project does not declare, and a declared package nothing imports. For a project
whose dependencies drift: a new import that works only because something else pulled the package in.

Install (0.25.1, MIT): nothing beyond uv; the wrapper runs `uv run --with deptry==0.25.1`, which puts deptry
beside the project's own environment (uv's cache holds it after the first run).

It needs a wrapper: it names an unused dependency as `pyproject.toml: DEP002 'pyyaml' defined as a dependency but
not used`, with no line, so Rail would never read it. The wrapper puts it on the line that declares the package.

```python
# .rail/sensors/deptry.py
"""deptry in a Python project's own environment, one `path:line: message` a finding: an import of a package the
project does not declare (DEP001, on the import), a declared package nothing imports (DEP002, on the line that
declares it), a package imported but there only through another (DEP003), a dev dependency the code imports
(DEP004). Exit 0 clean, 1 findings, 2 crash.

python3 deptry.py FOLDER  (the project's folder, from the repository's root: `.` or `api`)"""
import json
import os
import re
import subprocess
import sys
import tempfile


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


def declared(path, package):
    """The line of the manifest that names the package, or 1."""
    name = re.compile(r"[\"'\s]" + "[-_.]".join(map(re.escape, re.split(r"[-_.]", package))) + r"\b", re.I)
    with open(path) as f:
        return next((n for n, line in enumerate(f, 1) if name.search(" " + line)), 1)


sys.excepthook = crashed
folder = sys.argv[1] if len(sys.argv) > 1 else "."
if not os.path.isfile(os.path.join(folder, "pyproject.toml")):
    print(f"no pyproject.toml in {folder}", file=sys.stderr)
    sys.exit(2)
with tempfile.TemporaryDirectory() as tmp:
    out = os.path.join(tmp, "deptry.json")
    try:
        command = ["uv", "run", "--no-sync", "--with", "deptry==0.25.1", "deptry", ".", "--json-output", out]
        run = subprocess.run(command, cwd=folder, capture_output=True, text=True)
    except FileNotFoundError:
        print("uv is not on PATH", file=sys.stderr)
        sys.exit(127)
    if run.returncode not in (0, 1) or not os.path.exists(out):
        sys.stderr.write(run.stdout + run.stderr)
        sys.exit(2)
    with open(out) as f:
        found = json.load(f)
for f in found:
    path = os.path.normpath(os.path.join(folder, f["location"]["file"]))
    line = f["location"]["line"] or declared(path, f["module"])
    print(f"{path}:{line}: {f['error']['code']} {f['error']['message']}")
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "deptry"
paths = ["api/**/*.py", "api/pyproject.toml"]
command = 'python3 "$RAIL_SENSORS/deptry.py" api'
tools = ["uv"]
ok_exit = [0]
violations_exit = [1]
fix = "Declare the package the code imports (uv add), or remove the one nothing imports."
```

Run (command only), on a uv project declaring `requests` and `pyyaml`, whose code imported `requests` and `httpx`:

```
api/pyproject.toml:5: DEP002 'pyyaml' defined as a dependency but not used in the codebase
api/src/app/__init__.py:2: DEP001 'httpx' imported but missing from the dependency definitions
```

Exit codes of deptry itself: clean 0; findings 1; a usage error 2. Of the wrapper: 0, 1, 2 (deptry failing, or
no `pyproject.toml` in the folder), 127 (no uv).

Quirks:

- It must run in the project's environment, after `setup`. Run from an environment of its own it could not map
  the package `pyyaml` to the module `yaml`, and reported `yaml` as missing and `pyyaml` as unused, both false.
  So the entry is not a comparing one: the base is checked out with no setup, and the same false findings would
  differ between the two sides.
- A change that removes the last import of a package leaves its declaration on an old line, so this entry does
  not fail it. Run `deptry .` in the project's `verify` instead, once the project is clean, to fail that too.
- It writes the uv project's lock and environment only as `uv run` does; `--no-sync` keeps it from syncing.

## grimp, import cycles

A Python import cycle that the change creates: module `a` imports `c` and `c` imports `a`, directly or through
others. compared with the base, so the cycles a codebase already has fail nothing. Neither ruff nor pylint names a
line for a cycle.

Install (grimp 3.20, BSD): nothing beyond uv; `uv run --no-project --with grimp==3.20` brings it.

```python
# .rail/sensors/cycles.py
"""Import cycles in a Python package, found by grimp: one `path:line: message` for each import that is part of a
cycle, on the import's line. The message names the two modules and no line, so a comparison with the base matches
a cycle that only moved. Exit 0 no cycle, 1 cycles, 2 crash.

python3 cycles.py SOURCE_FOLDER PACKAGE  (as `src app`, or `. app` for a package at the project's root)"""
import os
import sys

import grimp

folder, package = sys.argv[1], sys.argv[2]
sys.path.insert(0, os.path.abspath(folder))
try:
    graph = grimp.build_graph(package, exclude_type_checking_imports=True, cache_dir=None)
except Exception as e:  # a crash must not exit 1, which the sensor reads as findings
    print(f"grimp could not read {package} in {folder}: {e}", file=sys.stderr)
    sys.exit(2)


def path_of(module):
    base = os.path.join(folder, *module.split("."))
    return os.path.normpath(base + ".py" if os.path.isfile(base + ".py") else os.path.join(base, "__init__.py"))


found = 0
for importer in sorted(graph.modules):
    for imported in sorted(graph.find_modules_directly_imported_by(importer)):
        if not graph.find_shortest_chain(importer=imported, imported=importer):
            continue
        for detail in graph.get_import_details(importer=importer, imported=imported):
            print(f"{path_of(importer)}:{detail['line_number']}: {importer} imports {imported}, which leads back to"
                  f" {importer}: an import cycle")
            found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "import-cycles"
paths = ["src/**/*.py"]
command = 'uv run -q --no-project --with grimp==3.20 python3 "$RAIL_SENSORS/cycles.py" src app'
compare = "base"
ok_exit = [0]
violations_exit = [1]
fix = "Move what both modules need into a third one, so the imports run one way."
```

Through Rail. The base had a cycle between `app.a` and `app.b`. A first ticket changed `app.c` and passed. A second
made `app.c` import `app.a` and `app.a`, on a line it added, import `app.c`. Its ship failed with:

```
src/app/a.py:2: app.a imports app.c, which leads back to app.a: an import cycle
src/app/c.py:1: app.c imports app.a, which leads back to app.c: an import cycle
```

and nothing about `app.a` and `app.b`. Exit codes of the wrapper: clean 0; cycles 1; a package it cannot find, or
a module that does not parse, 2; not installed (no uv) 127.

Quirks:

- An import inside a function counts, though it is the usual way to break a cycle at run time: `def h(): from
  app.a import f` was reported. An import under `if TYPE_CHECKING:` does not.
- `cache_dir=None`: by default grimp writes a `.grimp_cache` folder into the project.
- The base is read in a checkout with no setup; grimp needs only the source text, so that works.

## griffe, public API of a Python library

A change that breaks a library's callers: a parameter removed, a required one added, positional parameters
reordered, a public function or class removed. For a library others import. It fails the ship, and a break the
ticket means to make is answered with a `SENSOR(NN)` comment that says so.

Install (griffe 2.4.1, ISC): nothing beyond uv; `uv run --no-project --with griffe==2.4.1`.

It needs a wrapper. `griffe check -a "$(git merge-base "$RAIL_BASE" HEAD)"` prints the right lines, but when the
reference is wrong the substitution yields an empty `-a`, griffe falls back to the latest tag, finds none and exits
0; and a package it cannot find ends in a traceback with exit 1, read as a clean list of findings.

```python
# .rail/sensors/api.py
"""The changes to a Python library's public API that break its callers, found by griffe against the commit the
change started from. One `path:line: message` a breakage. Exit 0 none, 1 breakages, 2 crash.

python3 api.py SOURCE_FOLDER PACKAGE  (as `src mylib`)"""
import os
import subprocess
import sys

import griffe


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
folder, package = sys.argv[1], sys.argv[2]
base = subprocess.run(["git", "merge-base", os.environ["RAIL_BASE"], "HEAD"], capture_output=True, text=True,
                      check=True).stdout.strip()
old = griffe.load_git(package, ref=base, search_paths=[folder])
new = griffe.load(package, search_paths=[folder])
found = 0
for breakage in griffe.find_breaking_changes(old, new):
    print(breakage.explain(style=griffe.ExplanationStyle.ONE_LINE))
    found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "python-api"
paths = ["src/mylib/**/*.py"]
command = 'uv run -q --no-project --with griffe==2.4.1 python3 "$RAIL_SENSORS/api.py" src mylib'
compare = "tool"
ok_exit = [0]
violations_exit = [1]
fix = "Keep the old signature working (a default, a keyword-only parameter, a wrapper), or say why it must break."
```

`compare = "tool"`: griffe compares with the base itself, and every line it prints counts.

Run (command only). Removed `rate=1.0` from `total`, swapped two parameters of `Cart.add`:

```
src/lib/__init__.py:4: total(rate): Parameter was removed
src/lib/__init__.py:10: Cart.add(item): Positional parameter was moved
src/lib/__init__.py:10: Cart.add(count): Parameter is now required
```

Removing `total` entirely printed `src/lib/__init__.py:0: total: Public object was removed`. Exit codes of the
wrapper: none 0; breakages 1; a wrong `RAIL_BASE` or a package it cannot find 2.

Quirks:

- A removed object has line 0. It still fails the ship (a comparing sensor counts every line), but no
  `SENSOR(NN)` comment can stand on line 0, so the ticket that means to remove it needs a person.
- It reads source text only, so it sees what a stub or a C extension exports only when it can import it.

## go mod tidy -diff

A Go module's `go.mod` that names a requirement nothing needs, or lacks one the code imports. For any Go module.

Install: nothing; `go mod tidy -diff` is in Go 1.23 and later (run with Go 1.24.7).

It needs a wrapper. It prints a unified diff, and exits 1 for a diff and for an error alike (a `go.mod` that does
not parse, no `go.mod` at all).

```python
# .rail/sensors/tidy.py
"""`go mod tidy -diff` in each module folder named, one `path:line: message` for each requirement tidy would remove
from go.mod or add to it, on its line. It exits 1 for a diff and for an error alike, so the output is read.
Exit 0 tidy, 1 not tidy, 2 crash.

python3 tidy.py FOLDER...  (the module folders, from the repository's root: `.` or `svc`)"""
import os
import re
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
REQUIREMENT = re.compile(r"^[-+]\s*(?:require\s+)?([\w.~/-]+\.[\w.~/-]+)\s+(v\S+)")
found = 0
for folder in sys.argv[1:] or ["."]:
    if not os.path.isfile(os.path.join(folder, "go.mod")):
        print(f"no go.mod in {folder}", file=sys.stderr)
        sys.exit(2)
    try:
        run = subprocess.run(["go", "mod", "tidy", "-diff"], cwd=folder, capture_output=True, text=True)
    except FileNotFoundError:
        print("go is not on PATH", file=sys.stderr)
        sys.exit(127)
    if run.returncode == 0:
        continue
    if run.returncode != 1 or not run.stdout.startswith("diff "):
        sys.stderr.write(run.stdout + run.stderr)
        sys.exit(2)
    removed, added, name, at = {}, {}, None, 0
    for line in run.stdout.splitlines():
        if line.startswith("diff "):
            name = line.rsplit("/", 1)[-1]
        elif line.startswith("@@ "):
            at = int(re.match(r"@@ -(\d+)", line).group(1))
        elif name == "go.mod" and not line.startswith(("---", "+++")):
            m = REQUIREMENT.match(line)
            if m and line[0] == "-":
                removed[m.groups()] = at
            elif m and line[0] == "+":
                added.setdefault(m.groups(), max(at, 1))
            if line[:1] in " -":
                at += 1
    go_mod = os.path.normpath(os.path.join(folder, "go.mod"))
    for (module, version), n in sorted(removed.items()):
        if (module, version) not in added:
            print(f"{go_mod}:{n}: go mod tidy removes {module} {version}: nothing the module builds needs it")
            found += 1
    for (module, version), n in sorted(added.items()):
        if (module, version) not in removed:
            print(f"{go_mod}:{n}: go mod tidy adds {module} {version}, which the code imports")
            found += 1
    if not any(m not in added for m in removed) and not any(m not in removed for m in added):
        print(f"{go_mod}:1: go mod tidy changes go.mod or go.sum")  # an `// indirect` mark, a go.sum line
        found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "go-tidy"
paths = ["svc/go.mod", "svc/go.sum", "svc/**/*.go"]
command = 'python3 "$RAIL_SENSORS/tidy.py" svc'
tools = ["go"]
compare = "base"
ok_exit = [0]
violations_exit = [1]
fix = "Run go mod tidy in the module's folder and commit go.mod and go.sum."
```

`compare = "base"`, because the usual way to leave a requirement unused is to remove its last import: the
requirement is then on a line the change never touched.

Through Rail. The base's `svc/main.go` imported `golang.org/x/mod/semver` and `golang.org/x/sync/errgroup`, both
required. A ticket removed the `semver` import. Its ship failed with:

```
svc/go.mod:6: go mod tidy removes golang.org/x/mod v0.22.0: nothing the module builds needs it
```

Exit codes of the wrapper: tidy 0; not tidy 1; a `go.mod` that does not parse, or a folder with none, 2; no Go
127.

Quirks:

- Without the wrapper's matching of requirements, tidy's diff of a `require ( ... )` block that it rewrites as
  one line gave five findings for one unused module, `require (` and `)` among them.
- A requirement that only changes its `// indirect` mark gives the one line `go.mod:1: go mod tidy changes go.mod
  or go.sum`.
- The base is read in a checkout with no setup: tidy needs the module cache to hold what the base requires. Here
  it did; on a machine where it does not, tidy reaches the module proxy.

## apidiff, public API of a Go module

A change that breaks the code that imports a Go module: an exported function's signature changed, an exported field or
function removed. For a module others import.

Install: `GOBIN="$DEST" go install golang.org/x/exp/cmd/apidiff@v0.0.0-20261128033645-f63ec7c7eed0` (BSD). That
commit of `golang.org/x/exp` needs Go 1.26 to build; Go downloads that toolchain for the build unless
`GOTOOLCHAIN=local` is set. The binary then ran with Go 1.24.7.

It needs a wrapper. It compares export data, which it writes for one tree at a time; it prints `- ./shapes.Area:
changed from func(int, int) int to func(int, int, int) int`, with no file or line; and it exits 0 when it finds
incompatible changes.

```python
# .rail/sensors/goapi.py
"""The changes to a Go module's exported API that break the code importing it, found by apidiff against the
commit the change started from. One `path:line: message` an incompatible change, on the declaration where it is
still there. apidiff exits 0 with incompatible changes, so its output is read. Exit 0 none, 1 breaking changes,
2 crash.

python3 goapi.py FOLDER  (the module's folder, from the repository's root: `.` or `lib`)"""
import glob
import os
import re
import subprocess
import sys
import tempfile


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


def run(command, cwd=None):
    try:
        done = subprocess.run(command, cwd=cwd, capture_output=True, text=True)
    except FileNotFoundError:
        print(f"{command[0]} is not on PATH", file=sys.stderr)
        sys.exit(127)
    if done.returncode != 0:
        sys.stderr.write(done.stdout + done.stderr)
        sys.exit(2)
    return done.stdout


def where(folder, package, name):
    """The file and line that declare `name` (`Box.H`, `Area`) in the package's folder, or the package's first file."""
    files = sorted(f for f in glob.glob(os.path.join(folder, package, "*.go")) if not f.endswith("_test.go"))
    last = name.split(".")[-1]
    pattern = re.compile(rf"^\s*(func\s+(\([^)]*\)\s*)?|type\s+|var\s+|const\s+)?{re.escape(last)}\b")
    for path in files:
        with open(path) as f:
            for n, line in enumerate(f, 1):
                if pattern.match(line):
                    return path, n
    return (files[0], 1) if files else (os.path.join(folder, "go.mod"), 1)


sys.excepthook = crashed
folder = sys.argv[1] if len(sys.argv) > 1 else "."
with open(os.path.join(folder, "go.mod")) as f:
    module = re.search(r"^module\s+(\S+)", f.read(), re.M).group(1)
base = run(["git", "merge-base", os.environ["RAIL_BASE"], "HEAD"]).strip()
top = run(["git", "rev-parse", "--show-toplevel"]).strip()
inside = os.path.relpath(os.path.abspath(folder), top)
with tempfile.TemporaryDirectory() as tmp:
    old = os.path.join(tmp, "old")
    os.makedirs(old)
    archive = subprocess.run(["git", "archive", base], cwd=top, capture_output=True, check=True).stdout
    subprocess.run(["tar", "-x", "-C", old], input=archive, check=True)
    run(["apidiff", "-m", "-w", os.path.join(tmp, "old.exp"), module], cwd=os.path.join(old, inside))
    run(["apidiff", "-m", "-w", os.path.join(tmp, "new.exp"), module], cwd=folder)
    out = run(["apidiff", "-m", "-incompatible", os.path.join(tmp, "old.exp"), os.path.join(tmp, "new.exp")])
found = 0
for line in out.splitlines():
    m = re.match(r"^- (\S+?)\.([A-Za-z_][\w.]*): (.*)$", line)
    if not m:
        continue
    package, name, what = m.groups()
    path, n = where(folder, package, name)
    where_name = f"{package.lstrip('./') or module}.{name}"
    print(f"{os.path.normpath(path)}:{n}: {where_name}: {what}, which breaks code that imports the module")
    found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "go-api"
paths = ["lib/**/*.go"]
command = 'python3 "$RAIL_SENSORS/goapi.py" lib'
tools = ["apidiff"]
compare = "tool"
ok_exit = [0]
violations_exit = [1]
fix = "Keep the old exported API working beside the new one, or say why it must break."
```

Run (command only, module at the repository's root). Gave `Area` a third parameter, removed the field `Box.H` and
the function `Perimeter`:

```
shapes/shapes.go:4: shapes.Area: changed from func(int, int) int to func(int, int, int) int, which breaks code that imports the module
shapes/shapes.go:1: shapes.Box.H: removed, which breaks code that imports the module
shapes/shapes.go:1: shapes.Perimeter: removed, which breaks code that imports the module
```

Exit codes of apidiff itself: 0 with or without incompatible changes; 1 when it cannot load a package. Of the
wrapper: none 0; breaking changes 1; a wrong `RAIL_BASE`, or code that does not compile, 2; not installed 127.

Quirks:

- What was removed has no line in the new tree; the wrapper puts it on line 1 of the package's first file.
- The run above had the module at the repository's root; the same entry with the module in `lib/` was run too, and
  printed `lib/shapes/shapes.go:4: shapes.Area: changed ...`.

## cargo-machete

A Rust dependency in `Cargo.toml` that no code of the crate names. It reads source text, with no build, so it
takes no time to speak of. For any Rust project.

Install (0.10.1, MIT):

```bash
get https://github.com/bnjbvr/cargo-machete/releases/download/v0.10.1/cargo-machete-v0.10.1-x86_64-unknown-linux-musl.tar.gz m.tgz 785d381985140ffa172246d82089adeb7f2eb9c774d961c48f77a4494023afb5
tar -xzf "$T/m.tgz" -C "$DEST" --strip-components=1 cargo-machete-v0.10.1-x86_64-unknown-linux-musl/cargo-machete
```

It needs a wrapper. It names a crate and a manifest but no line (`app -- ./Cargo.toml:` then `serde` on a line of
its own). A `Cargo.toml` it cannot parse is printed as an error and the run exits 0. An unknown flag exits 1, its
code for findings.

```python
# .rail/sensors/machete.py
"""cargo-machete on the repository's crates, one `path:line: message` for each dependency no code of the crate
names, on the line of Cargo.toml that declares it. cargo-machete exits 0 when it cannot read a Cargo.toml, so its
error output is read too. Exit 0 clean, 1 unused dependencies, 2 crash."""
import json
import os
import re
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
try:
    run = subprocess.run(["cargo-machete", "--json", "--skip-target-dir"], capture_output=True, text=True)
except FileNotFoundError:
    print("cargo-machete is not on PATH", file=sys.stderr)
    sys.exit(127)
if run.returncode not in (0, 1) or "error when handling" in run.stderr:
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
found = 0
for crate in json.loads(run.stdout).get("crates", []):
    manifest = os.path.normpath(crate["manifest_path"])
    with open(manifest) as f:
        lines = f.read().splitlines()
    for name in crate["unused"]:
        named = re.compile(rf"^\s*{re.escape(name)}\s*(=|\.)|^\s*\[[\w.-]*dependencies\.{re.escape(name)}\]")
        line = next((n for n, text in enumerate(lines, 1) if named.search(text)), 1)
        print(f"{manifest}:{line}: {crate['package_name']} depends on {name}, which no code of it names")
        found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "unused-crates"
paths = ["**/Cargo.toml", "**/*.rs"]
command = 'python3 "$RAIL_SENSORS/machete.py"'
tools = ["cargo-machete"]
compare = "base"
ok_exit = [0]
violations_exit = [1]
fix = "Remove the dependency from Cargo.toml, or use it."
```

`compare = "base"`, because the usual way to leave a dependency unused is to remove its last use: its line in
`Cargo.toml` is then one the change never touched.

Through Rail. The base's crate depended on `serde`, `log` and `regex`, and used `regex` nowhere already. A ticket
removed the one line that used `serde`. Its ship failed with:

```
crates/app/Cargo.toml:7: app depends on serde, which no code of it names
```

and nothing about `regex`. Exit codes of cargo-machete itself: clean 0; unused 1; a path that is missing 2; an
unknown flag 1; a `Cargo.toml` it cannot parse 0. Of the wrapper: 0, 1, 2, 127.

Quirks:

- It matches names in the text, so a crate used only through a macro of another, or renamed in `Cargo.toml`, can
  be reported. `[package.metadata.cargo-machete] ignored = ["name"]` in the crate's `Cargo.toml` answers it, or
  `--with-metadata`, which runs `cargo metadata` and may change `Cargo.lock` (not tried).

## cargo-semver-checks

A change to a Rust library's public API that its version number does not allow: a function removed, a parameter
added, a private field that stops code outside the crate building a struct. A version bumped to the next major (or next
minor below 1.0) allows it. For a crate others depend on.

Install (0.51.0, Apache-2.0 or MIT):

```bash
get https://github.com/obi1kenobi/cargo-semver-checks/releases/download/v0.51.0/cargo-semver-checks-x86_64-unknown-linux-gnu.tar.gz c.tgz cacadafaa5cd27ae6d05a74a103266917ebab4c5e43c898360e177d4fbf06a65
tar -xzf "$T/c.tgz" -C "$DEST" cargo-semver-checks
```

It needs a wrapper. It names each break under `Failed in:` as `field Boxed.h in /full/path/src/lib.rs:7`, and a
removed item as `previously in file /full/path/target/semver-checks/git-main/HASH/src/lib.rs:9`, in the copy of
the base it builds. It exits 100 for a break and 101 when it panics, as it does for a wrong `--baseline-rev`.

```python
# .rail/sensors/semver.py
"""cargo-semver-checks against the commit the change started from: one `path:line: message` for each change to the
crate's public API that its version number does not allow. A function that was removed is named at its old line.
Exit 0 none, 1 breaking changes, 2 crash. Arguments after the script go to cargo semver-checks (`-p NAME`)."""
import os
import re
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
base = subprocess.run(["git", "merge-base", os.environ["RAIL_BASE"], "HEAD"], capture_output=True, text=True,
                      check=True).stdout.strip()
top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
try:
    run = subprocess.run(["cargo", "semver-checks", "--baseline-rev", base, "--color", "never", *sys.argv[1:]],
                         capture_output=True, text=True)
except FileNotFoundError:
    print("cargo is not on PATH", file=sys.stderr)
    sys.exit(127)
if run.returncode == 0:
    sys.exit(0)
if run.returncode != 100:  # what it exits with for a breaking change; a panic is 101
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
lint, found = "", 0
for line in (run.stdout + run.stderr).splitlines():
    head = re.match(r"^--- failure (\S+): (.*) ---$", line)
    if head:
        lint = f"{head.group(1)}: {head.group(2)}"
        continue
    at = re.match(r"^\s+(.*?),? (?:previously )?in (?:file )?(/\S+):(\d+)$", line)
    if at and lint:
        what, path, n = at.groups()
        path = re.sub(r"^.*/target/semver-checks/[^/]+/[0-9a-f]{40}/", top + "/", path)
        print(f"{os.path.relpath(path)}:{n}: {lint}: {what}")
        found += 1
if not found:  # it failed and named no line: say so rather than pass
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
sys.exit(1)
```

```toml
[[sensors]]
id = "rust-api"
paths = ["src/**/*.rs", "Cargo.toml"]
command = 'python3 "$RAIL_SENSORS/semver.py"'
tools = ["cargo-semver-checks"]
compare = "tool"
ok_exit = [0]
violations_exit = [1]
fix = "Keep the old API working, or raise the crate's version as far as the break needs and say so."
```

Run (command only), on a crate at version 0.1.0 with no dependencies. Gave `area` a third parameter, added a
private field to `Boxed`, removed `perimeter`:

```
src/lib.rs:7: constructible_struct_adds_private_field: struct no longer constructible due to new private field: field Boxed.h
src/lib.rs:9: function_missing: pub fn removed or renamed: function shapes::perimeter
src/lib.rs:1: function_parameter_count_changed: pub fn parameter count changed: shapes::area now takes 3 parameters instead of 2
```

With the version raised to 0.2.0 the same change passed. Exit codes of the wrapper: none 0; breaks 1; a wrong
`RAIL_BASE`, or code that does not compile, 2; no cargo 127.

Quirks:

- It builds rustdoc output of the crate twice, the change and the base, into `target/semver-checks`. On a crate
  with dependencies that is a build of them too; only a crate with none was run.
- A removed item's line is from the base's file (`src/lib.rs:9` above, where `perimeter` was).

## eslint-plugin-security, under oxlint

Security patterns in JavaScript and TypeScript: a child process started from a value, a file name from a value,
`eval` of an expression, a regular expression that can take exponential time. oxlint runs the plugin's ESLint rules
through its `jsPlugins` setting. For a Node service.

Install: the project's own dev dependencies, `pnpm add -D oxlint@1.95.0 eslint-plugin-security@4.2.1` (MIT and
Apache-2.0); its `setup` then installs them.

The rules, in `.rail/sensors/security.oxlintrc.json`. `detect-object-injection` is left out: it fires on most
`obj[key]`. `correctness` is off so that only these rules speak; `typescript-lint` runs the others.

```json
{
  "jsPlugins": ["eslint-plugin-security"],
  "categories": { "correctness": "off" },
  "rules": {
    "security/detect-bidi-characters": "error",
    "security/detect-buffer-noassert": "error",
    "security/detect-child-process": "error",
    "security/detect-disable-mustache-escape": "error",
    "security/detect-eval-with-expression": "error",
    "security/detect-new-buffer": "error",
    "security/detect-no-csrf-before-method-override": "error",
    "security/detect-non-literal-fs-filename": "error",
    "security/detect-non-literal-regexp": "error",
    "security/detect-non-literal-require": "error",
    "security/detect-possible-timing-attacks": "error",
    "security/detect-pseudoRandomBytes": "error",
    "security/detect-unsafe-regex": "error"
  }
}
```

It needs a wrapper, for two reasons. oxlint looks for a JS plugin beside the config file, and `$RAIL_SENSORS` is
a folder outside the project with no `node_modules`: run from there it ended with `Failed to load JS plugin:
eslint-plugin-security` and exit 1, which is also its exit for findings, so the ship would have passed with
nothing checked. And with `--format unix` a finding and a config it cannot load both exit 1.

```python
# .rail/sensors/security.py
"""oxlint with eslint-plugin-security, one `path:line: message` a finding. oxlint looks for a JS plugin beside its
config file, and $RAIL_SENSORS is outside the project, so the config is written again with the plugin's path in the
project's node_modules. oxlint exits 1 for a finding and for a config it cannot load alike, so its JSON is read.
Exit 0 clean, 1 findings, 2 crash.

python3 security.py FOLDER...  (the folders to lint, as `src`)"""
import json
import os
import subprocess
import sys
import tempfile


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
with open(os.path.join(os.environ["RAIL_SENSORS"], "security.oxlintrc.json")) as f:
    config = json.load(f)
config["jsPlugins"] = [os.path.abspath(os.path.join("node_modules", name)) for name in config.get("jsPlugins", [])]
oxlint = os.path.join("node_modules", ".bin", "oxlint")
if not os.path.exists(oxlint):
    print("node_modules/.bin/oxlint is missing: the project's setup installs it", file=sys.stderr)
    sys.exit(127)
with tempfile.NamedTemporaryFile("w", suffix=".json") as tmp:
    json.dump(config, tmp)
    tmp.flush()
    run = subprocess.run([oxlint, "--config", tmp.name, "--format", "json", *sys.argv[1:]], capture_output=True,
                         text=True)
try:
    found = json.loads(run.stdout)["diagnostics"]
except (ValueError, KeyError):
    found = None
if run.returncode not in (0, 1) or found is None:
    sys.stderr.write(run.stdout + run.stderr)
    sys.exit(2)
for d in found:
    line = d["labels"][0]["span"]["line"] if d.get("labels") else 1
    print(f"{d['filename']}:{line}: {d['code']}: {d['message']}")
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "js-security"
paths = ["src/**/*.ts", "src/**/*.js"]
command = 'python3 "$RAIL_SENSORS/security.py" src'
ok_exit = [0]
violations_exit = [1]
fix = "Do not pass a value into a command, a file name, eval or a RegExp; validate it against a fixed list first."
```

Run (command only, with the rules file in a folder outside the project, as `$RAIL_SENSORS` is). Planted
`` exec(`ls ${name}`) ``, `fs.readFileSync(name)`, `eval(code)`, `/^(a+)+$/`, an `innerHTML` assignment and a SQL
string built with `${}`:

```
src/run.ts:5: security(detect-child-process): Found child_process.exec() with non Literal first argument
src/run.ts:6: security(detect-non-literal-fs-filename): Found readFileSync from package "fs" with non literal argument at index 0
src/run.ts:7: security(detect-eval-with-expression): eval with argument of type Identifier
src/run.ts:8: security(detect-unsafe-regex): Unsafe Regular Expression
```

Nothing caught the `innerHTML` assignment or the SQL string. Exit codes of the wrapper: clean 0; findings 1; a
plugin it cannot load 2; no `node_modules/.bin/oxlint` 127.

Quirks:

- With `--format json` oxlint exited 0 with findings; with `--format unix` it exited 1. The wrapper reads the JSON
  and decides itself.
- Only a pnpm or npm `node_modules` layout was run (npm); the plugin must be a direct dev dependency so that
  `node_modules/eslint-plugin-security` exists.

## TruffleHog, without verification

A second secret scanner beside the `gitleaks` scan `rail init` writes into `verify`: TruffleHog has detectors of
its own, "over 700" by its README. It reads the commits of the branch since it left the base, so a secret added in
one commit and removed in the next still fails: the branch keeps it in its history.

Install (3.100.1). The hash matched the checksums file of the release:

```bash
get https://github.com/trufflesecurity/trufflehog/releases/download/v3.100.1/trufflehog_3.100.1_linux_amd64.tar.gz th.tgz b2460688116f29ce33f1afe16d14fef3fa3db928e74ba55a6c9fed392c60ad69
tar -xzf "$T/th.tgz" -C "$DEST" trufflehog
```

It needs a wrapper: its findings are JSON, and each holds the secret itself (`Raw`), which must not go into a
brief or a log.

```python
# .rail/sensors/trufflehog.py
"""TruffleHog over the commits of the branch since it left the base, with verification off: no candidate is sent to
the service it belongs to. One `path:line: message` a finding, and never the secret itself.
Exit 0 none, 1 findings, 2 crash."""
import json
import os
import subprocess
import sys


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
base = subprocess.run(["git", "merge-base", os.environ["RAIL_BASE"], "HEAD"], capture_output=True, text=True,
                      check=True).stdout.strip()
top = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True, check=True).stdout.strip()
command = ["trufflehog", "git", f"file://{top}", "--since-commit", base, "--branch", "HEAD", "--no-verification",
           "--no-update", "--json", "--fail"]
try:
    run = subprocess.run(command, capture_output=True, text=True)
except FileNotFoundError:
    print("trufflehog is not on PATH", file=sys.stderr)
    sys.exit(127)
if run.returncode not in (0, 183):  # 183: --fail, and it found something
    sys.stderr.write(run.stderr[-4000:])
    sys.exit(2)
found = 0
for line in run.stdout.splitlines():
    result = json.loads(line)
    git = result["SourceMetadata"]["Data"]["Git"]
    print(f"{git['file']}:{git['line']}: a {result['DetectorName']} secret, unverified, added in commit"
          f" {git['commit'][:12]}")
    found += 1
sys.exit(1 if found else 0)
```

```toml
[[sensors]]
id = "trufflehog"
command = 'python3 "$RAIL_SENSORS/trufflehog.py"'
tools = ["trufflehog"]
compare = "tool"
ok_exit = [0]
violations_exit = [1]
fix = "Take the secret out and have a person rotate it: the branch's history keeps it."
```

No `paths`: a secret can be in any file. `compare = "tool"`: it reads only the branch's own commits.

Through Rail. A ticket committed `TOKEN = "ghp_..."`, 36 random characters after the prefix, on line 1 of
`src/calc.py`. Its ship failed with the line below, and the token was in neither the brief nor the output:

```
src/calc.py:1: a Github secret, unverified, added in commit ecee4d285f92
```

Run as a command, it also found a random AWS key id beside a random secret (`a AWS secret, unverified`). Exit codes
of TruffleHog: none 0; findings 183 (with `--fail`); a stand-in that failed 1. Of the wrapper: 0, 1, 2 (a wrong
`RAIL_BASE`, TruffleHog failing), 127.

Quirks:

- It reads commits, so `rail sensors` before a commit finds nothing new; the ship, which commits first, does.
- A test token made of the alphabet in order is skipped by gitleaks on purpose; use random characters to plant one.
- A false finding is answered with a `SENSOR(NN)` comment on the line, or `trufflehog:ignore` in the line (not
  tried).

Terms: TruffleHog is under the AGPL-3.0. Rail and the project run it as a separate program, which puts no
condition on either. Verification is the part with a cost: its README says "For every potential credential that
is detected, we've painstakingly implemented programmatic verification against the API that we think it belongs
to", for example a `GetCallerIdentity` call to AWS for an AWS key. With verification on, every candidate string
goes to a third party. With `--no-verification --no-update`, a trace of the run's network calls showed none. Run
once without `--no-verification`, on random strings that are no one's secret, it opened outbound connections.
Turning verification on is a change to `.rail/sensors/`, so a person merges it.

## Bearer CLI

Security patterns in several languages, Python, JavaScript and Go among them, with an eye on where personal data
flows: weak hashing, injection, data sent to a logger or a third party. For a project that handles personal data
and whose terms fit (below).

Install (1.51.1). The hash matched the checksums file of the release:

```bash
get https://github.com/Bearer/bearer/releases/download/v1.51.1/bearer_1.51.1_linux_amd64.tar.gz b.tgz f61a4903db2f9f0842e630013a2bb0c7fa8bd924639e55f991b865d34de4d786
tar -xzf "$T/b.tgz" -C "$DEST" bearer
```

It needs a wrapper: its findings are JSON, and it exits 1 both for findings and when it fails. With `--exit-code 3`
findings exit 3.

```python
# .rail/sensors/bearer.py
"""Bearer CLI's SAST scan, one `path:line: message` a finding. Exit 0 clean, 1 findings, 2 crash."""
import json
import os
import subprocess
import sys
import tempfile


def crashed(kind, value, tb):  # a crash must not exit 1, which the sensor reads as findings
    sys.__excepthook__(kind, value, tb)
    os._exit(2)


sys.excepthook = crashed
with tempfile.TemporaryDirectory() as tmp:
    report = os.path.join(tmp, "bearer.json")
    command = ["bearer", "scan", ".", "--quiet", "--hide-progress-bar", "--disable-version-check", "--format", "json",
               "--output", report, "--exit-code", "3", *sys.argv[1:]]
    try:
        run = subprocess.run(command, capture_output=True, text=True)
    except FileNotFoundError:
        print("bearer is not on PATH", file=sys.stderr)
        sys.exit(127)
    if run.returncode not in (0, 3):  # 3: --exit-code, it found something
        sys.stderr.write(run.stdout + run.stderr)
        sys.exit(2)
    with open(report) as f:
        found = json.load(f)
count = 0
for severity, items in sorted(found.items()):
    for item in items:
        print(f"{item['filename']}:{item['line_number']}: {item['id']} ({severity}): {item['title']}")
        count += 1
sys.exit(1 if count else 0)
```

```toml
[[sensors]]
id = "bearer"
paths = ["**/*.py", "**/*.ts", "**/*.js", "**/*.go"]
command = 'python3 "$RAIL_SENSORS/bearer.py"'
tools = ["bearer"]
ok_exit = [0]
violations_exit = [1]
fix = "Do what the rule's page says; a finding that is wrong here gets a SENSOR comment with the reason."
```

Run (command only). Planted a Flask route that passes a query parameter to `subprocess.call(cmd, shell=True)` and
returns its MD5:

```
app/views.py:13: python_lang_weak_hash_md5 (medium): Usage of weak hashing library (MDx)
```

It did not report the command built from the request. Exit codes of Bearer: clean 0; findings 3 (with `--exit-code
3`); a path that is missing 1; an unknown flag 1; no rules (below) 1. Of the wrapper: 0, 1, 2, 127.

Quirks:

- It fetches its rules at each run. Through a stand-in proxy that recorded and refused each connection, it tried
  `api.cycode.com` and `api.github.com`, with `--disable-version-check` given, and then stopped: "0 rules found for
  supported language, default rules could not be downloaded". The wrapper reads that as a crash, not as clean. A
  machine with no network needs `--external-rule-dir` with the rules on disk (not tried).
- It leaves files in the system temp folder (`bearer-rules`, `bearer*.jsonl`).

Terms: Bearer CLI and its rules (`Bearer/bearer-rules`) are under the Elastic License 2.0, which says: "You may not
provide the software to third parties as a hosted or managed service, where the service provides users with access
to any substantial set of the features or functionality of the software." Running it on the project's own code is
not that; a project whose product scans other people's code is the case to think about. What leaves the machine:
the connections to `api.cycode.com` and `api.github.com` above, at every run; what they carry was not read.

## CodeQL, and GitHub's code scanning

Data that flows from an input to a dangerous call across files and functions, which no tool on this page follows.
For a public repository on GitHub it is free and runs on GitHub's side.

Not a sensor. It answers at the pull request, not during the work, and the program's terms (below) rule out
running it on a worker's machine for most projects. The shape that fits:

- Turn on code scanning's default setup in the repository's settings, on a public repository. GitHub then runs
  CodeQL on each pull request.
- Make its check required on the base branch, in the ruleset beside the `rail` check. A red required check returns
  the ticket to the worker (`rail docs github`), with the check's name; the worker reads the alerts on the pull
  request itself.

Read, not run: no repository on GitHub was set up for this page.

Terms: the CodeQL program (`github/codeql-cli-binaries`) may be used on "an Open Source Codebase", one "released
under an OSI-approved License", and "If the Open Source Codebase is hosted and maintained on GitHub.com, generate
CodeQL databases for or during automated analysis, CI, or CD". It may not be used "in connection with any codebase
that is not an Open Source Codebase (e.g., code in a private repo in GitHub)", unless "under a paid customer license
for GitHub Advanced Security". It may not be redistributed: no "share, publish, distribute or lend the Software".
So a private project runs CodeQL only with that paid licence, and no project commits the program. The queries are
under MIT. What leaves the machine with code scanning: nothing from a worker's machine; GitHub analyses the code it
already hosts.

## Snyk, Socket and other hosted scanners

Known holes in dependencies, malicious packages, and (Snyk Code) patterns in the code, judged by a service with
data of its own. For a project that has, or wants, an account with one.

Not a sensor by default. Each needs an account, which only a person can create, and each sends something to the
service. The shape that fits is the service's own GitHub app or CI step, made a required check in the ruleset; a
red check returns the ticket like any other.

A sensor is possible where the person accepts that the code leaves at each ship. `snyk code test` has the exit
codes a sensor needs: "0: success (scan completed), no vulnerabilities found", "1: action_needed (scan
completed), vulnerabilities found", "2: failure, try to re-run the command", "3: failure, no supported projects
detected", so `ok_exit = [0]`, `violations_exit = [1]`, and 2 and 3 are read as could not run. Its output would
still need a wrapper to give `path:line: message` (not tried). `socket ci` "will use the default org of the Socket
API token. The exit code will be non-zero when the scan does not pass your security policy", one non-zero code
for a finding and a failure alike, so it belongs in a required check rather than a sensor.

Read, not run: no account was created and nothing was sent.

Terms and what leaves the machine, in the services' own words. Snyk's CLI needs "your Snyk account" (OAuth, a
personal access token or an API token). For dependencies, "Snyk accesses manifest files, lock files, and related
configuration files to identify your open-source dependencies". For Snyk Code, "Snyk accesses your repository code
for a one-time analysis and caches the source code according to the Cloud provider's storage minimum policy",
after which "only the location (file path, line, and column) of the issues found, the issue ID, and explanations
are maintained". Socket's CLI starts with `socket login`, "Setup Socket CLI with an API token and defaults"; which
files `socket scan create` sends was not read. The key for either goes into the environment's secrets, never into
the repository.

## What was not run, and why

- **CodeQL and GitHub's code scanning:** the program's terms allow automated analysis only of an open-source
  codebase hosted on GitHub.com, and no repository was set up on GitHub for this page.
- **Snyk, Socket:** each needs an account, and each sends code or manifests to the service.
- **TruffleHog's verification:** it sends each candidate secret to the service it belongs to; the entry runs with
  it off.
- **Bearer with no network:** its rules come over the network at each run; `--external-rule-dir` was not tried.
- **Parts of entries:** squawk's `--assume-in-transaction` and its `.squawk.toml`; cargo-machete's
  `--with-metadata`; cargo-semver-checks on a crate with dependencies; the eslint-plugin-security wrapper with
  pnpm's `node_modules`; zizmor's exit codes 10 and 11; `trufflehog:ignore`; `typos --write-changes`.
- **Through Rail:** six entries ran as a ticket's ship (squawk, lychee, grimp, `go mod tidy`, cargo-machete,
  TruffleHog). The others ran as the sensor's command, through `bash -o pipefail -c`, with each output line checked
  against the engine's line pattern.
- **Over real projects:** every entry ran on small planted projects only, so how often each is wrong about a
  careful change is not known.
