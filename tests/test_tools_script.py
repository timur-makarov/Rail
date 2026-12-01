"""tests/tools.sh: the tools Rail's own tests use, installed on a machine made for the work and only there.
Stand-ins play uv, go, cargo, npm, rustup and curl, so nothing is installed by these tests."""

import glob
import os
import re
import subprocess
import sys
import tomllib

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import RailTest  # noqa: E402

FRAMEWORK = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPT = os.path.join(FRAMEWORK, "tests", "tools.sh")

# An installer's stand-in: it records its call and, unless told to fail, puts a program named after what it was
# asked for into its own folder, which is on PATH. The program answers --version with the version it was asked
# for, and the stand-in for go answers `go version -m` with it. curl always fails, so no download happens. rustup leaves a note
# of the component it added, and `cargo fmt` and `cargo clippy`, the list's probes for the two, read it. For
# llvm-tools it puts llvm-cov where the stand-in rustc says the toolchain is, which is what that probe looks for.
INSTALLER = """#!/bin/sh
here=$(dirname "$0"); me=$(basename "$0")
if [ "$me" = cargo ] && [ "$1" = fmt ]; then [ -e "$here/rustfmt.component" ]; exit $?; fi
if [ "$me" = cargo ] && [ "$1" = clippy ]; then [ -e "$here/clippy.component" ]; exit $?; fi
if [ "$me" = rustc ] && [ "$1" = --print ]; then echo "$here/sysroot"; exit 0; fi
if [ "$me" = rustc ]; then echo "host: stand-in"; exit 0; fi
if [ "$me" = go ] && [ "$1" = version ]; then cat "$3"; exit 0; fi  # go version -m: the program names its version
echo "$me $*" >> "$here/calls.log"
case " $FAIL " in *" $me "*) echo "$me: no network"; exit 1 ;; esac
[ "$me" = curl ] && { echo "curl: no network" >&2; exit 22; }
[ "$me" = git ] && exit 0  # a fetch that brings nothing: the folder is made by the list's own code
for last; do :; done
name=$(basename "${last%@*}"); name=${name%%==*}
[ "$name" = oxlint-tsgolint ] && name=tsgolint  # the one package whose program has another name
if [ "$me" = rustup ] && [ "$name" = llvm-tools ]; then
  mkdir -p "$here/sysroot/lib/rustlib/stand-in/bin"
  printf '#!/bin/sh\n' > "$here/sysroot/lib/rustlib/stand-in/bin/llvm-cov" && chmod +x "$here/sysroot/lib/rustlib/stand-in/bin/llvm-cov"
fi
[ "$me" = rustup ] && { : > "$here/$name.component"; exit 0; }
version=${last##*==}; version=${version##*@}; version=${version#v}
printf '#!/bin/sh\n# %s v%s\n[ "$1" = --version ] && echo "%s %s"\nexit 0\n' "$name" "$version" "$name" "$version" > "$here/$name"
chmod +x "$here/$name"
"""

# What a profile's command uses and neither this file nor Rail's list installs: the toolchains and their package
# managers, which the machine brings, and the tools a project keeps among its own dependencies.
NOT_THIS_FILES = {"npm", "yarn", "bun", "cargo", "go", "pytest", "tsc"}
# The list's tools that are downloaded as a release file, which the stand-in for curl refuses.
DOWNLOADED = {"gitleaks", "cargo-deny", "golangci-lint"}


def rails_list():
    with open(os.path.join(FRAMEWORK, "engine", "tools.toml"), "rb") as f:
        return list(tomllib.load(f))


def listed():
    """Every tool the file installs: Rail's list, then the table of its own."""
    with open(SCRIPT) as f:
        table = re.search(r"^TOOLS='\n(.*?)^'", f.read(), re.S | re.M).group(1)
    return rails_list() + [line.split("|")[0] for line in table.splitlines() if line]


class Tools(RailTest):
    def machine(self):
        self.bin = os.path.join(self.tmp, "bin")
        os.makedirs(self.bin)
        for name in ("uv", "go", "cargo", "npm", "rustup", "rustc", "curl", "git"):  # git: no test fetches a repository
            path = os.path.join(self.bin, name)
            with open(path, "w") as f:
                f.write(INSTALLER)
            os.chmod(path, 0o755)
        os.symlink(sys.executable, os.path.join(self.bin, "python3"))

    def run_script(self, cloud, fail=""):
        # The stand-ins come first on PATH, and none of the machine's own tool folders is on it: /usr/bin and /bin
        # are there for bash's helpers only. Rail's own folder for tools is a scratch one.
        env = {"PATH": f"{self.bin}:/usr/bin:/bin", "HOME": os.path.join(self.tmp, "home"), "RAIL_TOOLS_PATH": self.bin,
               "RAIL_TOOLS_DIR": os.path.join(self.tmp, "tools"), "RAIL_CLOUD": "1" if cloud else "0", "FAIL": fail}
        done = subprocess.run(["bash", SCRIPT], env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        state = {}
        for line in done.stdout.splitlines():  # "installed: NAME", "skipped: NAME (what uses it): why"
            what, rest = line.split(": ", 1)
            state[rest.split(" ")[0]] = what
        self.assertEqual(state.pop("uv"), "present")  # the stand-in: the tools installed with uv need one
        return state, done.stdout

    def calls(self):
        path = os.path.join(self.bin, "calls.log")
        return open(path).read().splitlines() if os.path.exists(path) else []

    def test_on_a_persons_own_machine_it_installs_nothing_and_says_what_it_would_run(self):
        self.machine()
        state, output = self.run_script(cloud=False)
        self.assertEqual(set(state.values()), {"missing"})
        self.assertEqual(sorted(state), sorted(set(listed()) - {"uv"}))
        self.assertIn("uv tool install --force pip-audit==", output)   # a tool of Rail's list, at the list's version
        self.assertIn("this file would run: uv tool install mutmut", output)
        self.assertEqual(self.calls(), [])

    def test_on_a_machine_made_for_the_work_it_installs_what_is_missing_once(self):
        self.machine()
        state, output = self.run_script(cloud=True)
        # The downloads fail here, which stops nothing: each line says why, and the rest is installed.
        self.assertEqual({name for name, what in state.items() if what == "skipped"}, DOWNLOADED)
        self.assertIn("skipped: gitleaks (Rail's list): curl: no network", output)
        self.assertEqual({what for name, what in state.items() if name not in DOWNLOADED}, {"installed"})
        calls = "\n".join(self.calls())
        for line in ("uv tool install --force pip-audit==", "oxlint@", "rustup component add clippy",
                     "go install golang.org/x/vuln/cmd/govulncheck@v", "cargo install --locked cargo-mutants"):
            self.assertIn(line, calls)
        first = len(self.calls())

        state, _ = self.run_script(cloud=True)  # a second run finds them on PATH and installs none again
        self.assertEqual({name for name, what in state.items() if what == "skipped"}, DOWNLOADED)
        self.assertEqual({what for name, what in state.items() if name not in DOWNLOADED}, {"present"})
        self.assertEqual(len(self.calls()) - first, len(DOWNLOADED))  # only the downloads were tried again

    def test_an_install_that_fails_is_skipped_and_the_others_go_on(self):
        self.machine()
        state, _ = self.run_script(cloud=True, fail="cargo")
        self.assertEqual({name for name, what in state.items() if what == "skipped"}, DOWNLOADED | {"cargo-mutants"})
        self.assertEqual(state["pip-audit"], "installed")
        self.assertEqual(state["oxlint"], "installed")

    def test_every_tool_a_profile_names_is_installed_here_or_comes_with_the_machine_or_the_project(self):
        named = set()
        for path in glob.glob(os.path.join(FRAMEWORK, "engine", "profiles", "*", "profile.toml")):
            with open(path) as f:
                named |= set(re.findall(r'\btool = "([^"]+)"', f.read()))
        self.assertTrue(named, "the profiles name their tools")
        self.assertEqual(named - set(listed()) - NOT_THIS_FILES, set())
