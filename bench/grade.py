"""The grade: a checkpoint's hidden tests, and every earlier checkpoint's, run by the driver against one commit of the
run's repository, in a sandbox of the grader's own.

A grade gets a new folder under the results (never visible to an agent) holding:
  repo/    the commit's files (git archive: the commit and nothing else, no .git, no build folders)
  tests/   the problem's tests, with its static assets under tests/assets/NAME
  out/     a JUnit report per test file
In the sandbox it sets the project up as a person would (`uv sync` when there is a pyproject.toml, a requirements.txt
installed on top), then runs each test file 1..n with pytest, the tool run as `.venv/bin/python ENTRY.py` from the
repository, and `--checkpoint` naming checkpoint n, as the problem set's own runner does. The tests run as an
ordinary user (GRADER_UID), as that runner's do: some of them expect a permission error that root never gets. The grader's sandbox has no
network but the package index, and its own home and cache."""

import os
import shlex
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET

from . import isolation
from .common import BenchError, git

GRADER_UID = 65534        # nobody
PYTEST = ["pytest==9.0.3", "pytest-timeout==2.4.0"]
FILE_MINUTES = 40          # one test file, wall clock
SETUP_MINUTES = 15         # the project's setup
NAMES_KEPT = 40            # failing test names kept per file


def prepare(folder, problem, repo, commit):
    """Fill `folder` with the commit's files and the hidden tests."""
    os.makedirs(os.path.join(folder, "repo"))
    os.makedirs(os.path.join(folder, "out"))
    archive = subprocess.run(["git", "-c", "safe.directory=*", "archive", "--format=tar", commit], cwd=repo,
                             capture_output=True)
    if archive.returncode != 0:
        raise BenchError(f"git archive {commit} failed in {repo}: {archive.stderr.decode(errors='replace')[-400:]}")
    subprocess.run(["tar", "-x", "-C", os.path.join(folder, "repo")], input=archive.stdout, check=True)
    tests = os.path.join(folder, "tests")
    shutil.copytree(os.path.join(problem.dir, "tests"), tests)
    for name, path in problem.assets.items():
        shutil.copytree(os.path.join(problem.dir, path), os.path.join(tests, "assets", name), dirs_exist_ok=True)


def script(problem, n):
    """The shell script the sandbox runs: setup, then one pytest per test file 1..n."""
    entry = f"/mnt/work/g/repo/{problem.entry}.py"
    python = "/mnt/work/g/repo/.venv/bin/python"
    lines = ["export UV_PYTHON=3.12", "cd /mnt/work/g/repo",
             "if [ -f pyproject.toml ]; then uv sync --quiet || uv venv --quiet .venv; else uv venv --quiet .venv; fi",
             "if [ -f requirements.txt ]; then uv pip install --quiet --python .venv/bin/python -r requirements.txt;"
             " fi",
             "echo SETUP-DONE"]
    withs = " ".join(f"--with {shlex.quote(d)}" for d in [*PYTEST, *problem.test_deps])
    timeout = max(60, problem.timeout * 3)
    for k in range(1, n + 1):
        lines.append(
            f"cd /mnt/work/g/tests && timeout {FILE_MINUTES * 60} uv run --quiet --no-project {withs} python -m pytest"
            f" -q -p no:cacheprovider --rootdir /mnt/work/g/tests --timeout={timeout}"
            f" --entrypoint={shlex.quote(f'{python} {entry}')} --checkpoint={problem.checkpoints[n - 1]}"
            f" --junitxml=/mnt/work/g/out/report-{k}.xml {problem.test_file(k)} >/mnt/work/g/out/log-{k}.txt 2>&1;"
            f" echo FILE-{k}-EXIT=$?")
    return "\n".join(lines) + "\n"


def counts(report, log):
    out = {"total": 0, "passed": 0, "failed": 0, "skipped": 0, "failed_names": []}
    try:
        root = ET.parse(report).getroot()
    except (OSError, ET.ParseError):
        out["error"] = (log or "no report")[-600:]
        return out
    for case in root.iter("testcase"):
        out["total"] += 1
        bad = case.find("failure") if case.find("failure") is not None else case.find("error")
        if bad is not None:
            out["failed"] += 1
            if len(out["failed_names"]) < NAMES_KEPT:
                out["failed_names"].append(case.get("name"))
        elif case.find("skipped") is not None:
            out["skipped"] += 1
        else:
            out["passed"] += 1
    if out["total"] == 0:
        out["error"] = (log or "no tests collected")[-600:]
    return out


def grade(sandbox, problem, repo, commit, n, scratch):
    """Grade checkpoint n of `problem` on `commit` of the repository at `repo`. Returns
    {"files": {k: {total, passed, failed, skipped, failed_names[, error]}}, "this": {...}, "regression": {...}}."""
    os.makedirs(scratch, exist_ok=True)
    folder = tempfile.mkdtemp(prefix="grade-", dir=scratch)
    try:
        prepare(folder, problem, repo, commit)
        if sandbox.uid:
            isolation.give(folder, sandbox.uid)
        code, out = sandbox.run(["bash", "-c", script(problem, n)], [(folder, "g")], "/mnt/work/g",
                                timeout=SETUP_MINUTES * 60 + n * FILE_MINUTES * 60)
        files = {}
        for k in range(1, n + 1):
            log_path = os.path.join(folder, "out", f"log-{k}.txt")
            log = open(log_path, errors="replace").read() if os.path.exists(log_path) else out
            files[str(k)] = counts(os.path.join(folder, "out", f"report-{k}.xml"), log)
        return summarize(problem, n, files, setup_ok="SETUP-DONE" in out)
    finally:
        if not os.environ.get("BENCH_KEEP_GRADE"):
            shutil.rmtree(folder, ignore_errors=True)


def summarize(problem, n, files, setup_ok=True):
    """The part's own score and its regression score. A test the tests skip themselves (one that applies only to
    other checkpoints) counts neither way: a score is passed / (total - skipped)."""
    def counted(fs):
        passed = sum(f["passed"] for f in fs)
        total = sum(f["total"] - f["skipped"] for f in fs)
        return {"passed": passed, "total": total, "score": round(passed / total, 4) if total else None}

    this = counted([files[str(n)]])
    if this["score"] is None:
        this["score"] = 0.0
    ks = [k for k in range(1, n) if problem.regression_counts(n, k)]
    return {"files": files, "setup_ok": setup_ok, "this": this,
            "regression": dict(counted([files[str(k)] for k in ks]), files=ks)}


def commit_of(repo, ref="HEAD"):
    return git(["rev-parse", ref], repo).strip()
