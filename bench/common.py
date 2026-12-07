"""What every part of the bench shares: errors, files written whole, git with a fixed identity, and the clock."""

import datetime
import json
import os
import shutil
import subprocess
import threading
import time

BENCH = os.path.dirname(os.path.abspath(__file__))
FRAMEWORK = os.path.dirname(BENCH)  # the Rail checkout the bench sits in

# Every commit the bench makes has this author and date, so the same tree gives the same commit id on any machine.
GIT_IDENTITY = {"GIT_AUTHOR_NAME": "bench", "GIT_AUTHOR_EMAIL": "bench@localhost", "GIT_COMMITTER_NAME": "bench",
                "GIT_COMMITTER_EMAIL": "bench@localhost", "GIT_AUTHOR_DATE": "2000-01-01T00:00:00Z",
                "GIT_COMMITTER_DATE": "2000-01-01T00:00:00Z"}
PRINT = threading.Lock()


class BenchError(Exception):
    """A refusal with one sentence that says why."""


def say(*parts):
    with PRINT:
        print(time.strftime("%H:%M:%S"), *parts, flush=True)


def now_iso():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def git(args, cwd, check=True, env=None):
    """A git command with the bench's identity. Returns stdout."""
    full = dict(os.environ if env is None else env)
    full.update(GIT_IDENTITY)
    full["GIT_CONFIG_NOSYSTEM"] = "1"
    done = subprocess.run(["git", "-c", "core.quotePath=false", "-c", "commit.gpgsign=false",
                           "-c", "init.defaultBranch=main", "-c", "safe.directory=*", *args],
                          cwd=cwd, env=full, capture_output=True, text=True)
    if check and done.returncode != 0:
        raise BenchError(f"git {' '.join(args[:3])} failed in {cwd}: {done.stderr.strip()[-800:]}")
    return done.stdout


def commit_all(cwd, message):
    """Stage everything, ignored files left out, and commit it. Returns the commit id."""
    git(["add", "-A"], cwd)
    git(["commit", "--quiet", "--allow-empty", "--no-verify", "-m", message], cwd)
    return git(["rev-parse", "HEAD"], cwd).strip()


def write(path, text):
    """Write a file whole: a reader never sees half of it."""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    tmp = f"{path}.{os.getpid()}.{threading.get_ident()}.tmp"
    with open(tmp, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def write_json(path, data):
    write(path, json.dumps(data, indent=1, sort_keys=True) + "\n")


def read_json(path, default=None):
    try:
        with open(path) as f:
            return json.load(f)
    except (OSError, ValueError):
        return default


def private_dir(path):
    """A folder only root may enter (mode 700)."""
    os.makedirs(path, exist_ok=True)
    os.chmod(path, 0o700)
    return path


def rmtree(path):
    shutil.rmtree(path, ignore_errors=True)
