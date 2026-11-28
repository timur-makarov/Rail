#!/bin/bash
# The tools Rail's own tests use, for a machine made for the work: a Claude Code cloud session or a CI runner.
#
# Rail is developed without Rail, so no ticket is claimed in this repository and nothing installs the tools of
# Rail's list (engine/tools.toml) the way a project's machine gets them. This file does: it installs every tool
# of that list with the engine's own code, at the list's versions, into ~/.local/bin, and the mutation tools,
# which are on no list yet, with lines of its own. The language tests (python3 tests/run.py --languages) leave
# out a check whose tool is missing and print it as "not run", so a green run on a machine without these tools
# checks less.
#
# In a cloud environment for work on Rail, the setup script is one line, run from the folder that holds the
# repositories:
#
#   [ -f Rail/tests/tools.sh ] && RAIL_CLOUD=1 bash Rail/tests/tools.sh || true
#
# On a person's own machine it installs nothing: it lists what is missing and how this file would install it.
# A tool that is on PATH already is left alone, and an install that fails prints "skipped: NAME" and goes on, so
# the script never stops a session from starting. It always exits 0.
#
# The list's installs ran on Linux x86-64 on 2026-11-28. The mutation tools' lines are each tool's documented
# install as far as known, and nobody has run them from this file.

# Where the installers put what they install, for a setup script whose PATH lacks these folders. RAIL_TOOLS_PATH
# names other folders on a machine where they differ.
export PATH="$PATH:${RAIL_TOOLS_PATH-$HOME/.local/bin:$HOME/.cargo/bin:/usr/local/go/bin:/usr/local/bin:/opt/node22/bin}"

# NAME|what uses it|the command that installs it
TOOLS='
mutmut|python mutation|uv tool install mutmut
gremlins|go mutation|GOBIN=/usr/local/bin go install github.com/go-gremlins/gremlins/cmd/gremlins@latest
cargo-mutants|rust mutation|cargo install --locked cargo-mutants
'

made_for_the_work() {
  case "${RAIL_CLOUD:-}" in 1 | true) return 0 ;; 0 | false) return 1 ;; esac
  [ "${CLAUDE_CODE_REMOTE:-}" = true ] || [ "${GITHUB_ACTIONS:-}" = true ]
}

# Rail's own list first: uv is on it, and the tools installed with uv come after it.
ENGINE="$(cd "$(dirname "${BASH_SOURCE[0]}")/../engine" && pwd)"
if made_for_the_work; then INSTALL=1; else INSTALL=0; fi
python3 - "$ENGINE" "$INSTALL" <<'PY'
import sys

sys.path.insert(0, sys.argv[1])
from rail import toolbox

for name in toolbox.catalog():
    if toolbox.present(name):
        print(f"present: {name}")
    elif sys.argv[2] != "1":
        print(f"missing: {name} (Rail's list). This is your own machine, so nothing is installed; "
              f"this file would run: {toolbox.line(name)}")
    else:
        ok, output = toolbox.install(name, 900)
        print(f"installed: {name}" if ok else f"skipped: {name} (Rail's list): {output.strip().splitlines()[-1]}")
PY

echo "$TOOLS" | while IFS='|' read -r name use command; do
  [ -n "$name" ] || continue
  if command -v "$name" >/dev/null 2>&1; then
    echo "present: $name"
  elif ! made_for_the_work; then
    echo "missing: $name ($use). This is your own machine, so nothing is installed; this file would run: $command"
  elif output=$(eval "$command" 2>&1) && command -v "$name" >/dev/null 2>&1; then
    echo "installed: $name"
  else
    echo "skipped: $name ($use): $(echo "$output" | tail -n 1)"
  fi
done
exit 0
