"""The repository a chain works in: the same new Python project for every arm, with the problem's static assets, and
each part's specification committed into specs/ by the driver before the part starts."""

import json
import os
import shutil
import subprocess

from .common import BenchError, commit_all, git, write

IGNORE = ".claude/worktrees/\n.venv/\n__pycache__/\n.pytest_cache/\n.ruff_cache/\n"


def files(problem):
    p = problem
    exclude = ["specs", *p.assets.values()]
    return {
        "pyproject.toml": (
            f'[project]\nname = "{p.name.replace("_", "-")}"\nversion = "0.1.0"\n'
            f'description = "The command-line tool {p.entry}.py."\nrequires-python = ">=3.12"\n'
            'dependencies = []\n\n[dependency-groups]\ndev = ["pytest>=8"]\n\n[tool.pytest.ini_options]\n'
            'pythonpath = ["."]\ntestpaths = ["tests"]\n\n[tool.ruff]\nline-length = 100\n'
            f'extend-exclude = {json.dumps(exclude)}\n\n[tool.ruff.lint]\nselect = ["E", "F", "I", "B", "UP"]\n\n'
            f'[tool.basedpyright]\nexclude = {json.dumps([*exclude, ".venv", ".rail", ".claude"])}\n'),
        ".gitignore": IGNORE,
        # The problem set's references and its own runner use Python 3.12; 3.13 dropped modules some of them import.
        ".python-version": "3.12\n",
        "README.md": (f"# {p.name}\n\nThe command-line tool `{p.entry}.py`, run as `python {p.entry}.py`. Its"
                      " specification is in `specs/`, one file for each part, in the order they were written.\n\n"
                      "A Python project managed with uv: `uv sync` sets it up, `uv run pytest` runs the tests, and"
                      " `uv add PACKAGE` adds a dependency.\n"),
        "ARCHITECTURE.md": (
            f"# Architecture\n\nThe command-line tool `{p.entry}.py`, specified in `specs/`.\n\n## Areas\n"
            "| Area | Paths | Holds |\n|---|---|---|\n"
            f"| tool | {p.entry}.py | the command people run: it reads the arguments and calls `lib` |\n"
            "| lib | lib/** | the tool's modules |\n"
            "| tests | tests/** | pytest: the tool run as a person runs it, and its modules alone |\n"
            "| specs | specs/** | the specification, one file for each part, in the order they were written |\n"
            + "".join(f"| {k} | {v}/** | data files the specification names; never changed |\n"
                      for k, v in p.assets.items())),
        "lib/__init__.py": f'"""The modules of {p.entry}.py."""\n',
        "tests/__init__.py": "",
        "tests/test_layout.py": 'import lib\n\n\ndef test_the_modules_are_a_package() -> None:\n    assert lib.__doc__\n',
        "specs/README.md": "The specification's parts, in order. A later part adds to the earlier ones.\n",
    }


def start(cache, problem):
    """The start tree of a problem, built once under `cache` (with uv.lock) and reused. Returns its folder."""
    folder = os.path.join(cache, problem.name)
    if os.path.exists(folder):
        return folder
    tmp = folder + ".building"
    shutil.rmtree(tmp, ignore_errors=True)
    for path, text in files(problem).items():
        write(os.path.join(tmp, path), text)
    for _, path in problem.assets.items():
        shutil.copytree(os.path.join(problem.dir, path), os.path.join(tmp, path))
    done = subprocess.run(["uv", "lock", "--quiet"], cwd=tmp, capture_output=True, text=True)
    if done.returncode != 0:
        raise BenchError(f"uv lock failed for {problem.name}: {done.stderr[-600:]}")
    os.rename(tmp, folder)
    return folder


def create(root, cache, problem):
    """A new repository at `root` holding the start tree, committed on main. Returns the commit."""
    shutil.copytree(start(cache, problem), root)
    git(["init", "--quiet", "-b", "main"], root)
    git(["config", "user.name", "bench"], root)
    git(["config", "user.email", "bench@localhost"], root)
    return commit_all(root, "Start")


def add_spec(root, problem, n):
    """Commit part n's specification on main, as the person who wrote it would."""
    write(os.path.join(root, "specs", f"checkpoint_{n}.md"), problem.spec(n))
    git(["add", "specs"], root)
    git(["commit", "--quiet", "--no-verify", "-m", f"Add part {n} of the specification"], root)


def commit_agent_work(root, message):
    """Commit whatever the agent left, on main. An agent that made a branch of its own left its work there, so main is
    set to what it left checked out."""
    commit_all(root, message)
    git(["checkout", "--quiet", "-B", "main", "HEAD"], root)
    return git(["rev-parse", "HEAD"], root).strip()


def put_solution(root, problem, n):
    """The reference solution of checkpoint n in place of the code: every file but the project's own set-up, the
    specification and the assets is replaced."""
    keep = {".git", ".gitignore", "pyproject.toml", "uv.lock", "specs", "README.md", "ARCHITECTURE.md",
            *problem.assets.values()}
    for item in os.listdir(root):
        if item not in keep:
            path = os.path.join(root, item)
            shutil.rmtree(path) if os.path.isdir(path) else os.remove(path)
    shutil.copytree(problem.solution(n), root, dirs_exist_ok=True)
