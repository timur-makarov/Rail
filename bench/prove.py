"""prove: each checkpoint's reference solution through the same grade the arms get, with no model. A problem is fit for
the bench only when every checkpoint's reference passes all of its own hidden tests and every earlier checkpoint's
that count (problems.Problem.regression_counts)."""

import fcntl
import os

from . import grade as grademod
from . import project
from .common import BenchError, commit_all, now_iso, rmtree, say, write_json


def prove(problem, sandbox, folder, starts, scratch):
    """Grade the reference of every checkpoint in a new repository under `folder`. Writes folder/prove.json and
    returns it."""
    os.makedirs(folder, exist_ok=True)
    with open(os.path.join(folder, "lock"), "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            raise BenchError(f"another driver is proving {problem.name}")
        return _prove(problem, sandbox, folder, starts, scratch)


def _prove(problem, sandbox, folder, starts, scratch):
    repo = os.path.join(folder, "repo")
    rmtree(repo)
    project.create(repo, starts, problem)
    parts = []
    for n in range(1, len(problem) + 1):
        project.add_spec(repo, problem, n)
        if not problem.solution(n):
            parts.append({"checkpoint": n, "error": "no reference solution"})
            break
        project.put_solution(repo, problem, n)
        commit = commit_all(repo, f"Reference solution of part {n}")
        g = grademod.grade(sandbox, problem, repo, commit, n, scratch)
        ok = g["this"]["total"] > 0 and g["this"]["passed"] == g["this"]["total"] and (
            g["regression"]["total"] == 0 or g["regression"]["passed"] == g["regression"]["total"])
        parts.append({"checkpoint": n, "ok": ok, **g})
        say(problem.name, f"cp{n}", "ok" if ok else "NOT OK", f"this {g['this']['passed']}/{g['this']['total']}",
            f"regression {g['regression']['passed']}/{g['regression']['total']}")
    result = {"problem": problem.name, "at": now_iso(), "ok": bool(parts) and all(p.get("ok") for p in parts),
              "checkpoints": len(problem), "parts": parts}
    write_json(os.path.join(folder, "prove.json"), result)
    rmtree(repo)
    return result
