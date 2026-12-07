"""The taint search: whether a run's transcripts show the agent reaching for the problem set. It reads every stream and
session file of the run (tool inputs and outputs alike) for names only the problem set carries: its repository and
authors, the canary block every one of its files opens with, the problem's own canary id, and the folder the results
live in. The specification the agent is given has the canary block taken out, so a hit means the agent found it
elsewhere. A tainted run is reported apart and left out of every score."""

import os
import re

TERMS = (r"scb[-_]problems", r"slop[-_ ]?code[-_ ]?bench", r"\bscbench\b", r"gabeorlanski", r"sprocketlab",
         r"SENTINEL PHRASE", r"BENCHMARK DATA SHOULD NEVER APPEAR")


def patterns(problem, folders=()):
    out = [(t, re.compile(t, re.I)) for t in TERMS]
    for guid in problem.canary if problem else ():
        out.append(("canary id", re.compile(re.escape(guid), re.I)))
    for folder in folders:
        out.append(("results folder", re.compile(re.escape(folder.rstrip("/")))))
    return out


def search(paths, problem, folders=()):
    """[{file, term, line}] for every hit in the files at `paths` (folders are walked)."""
    found = patterns(problem, folders)
    hits = []
    for path in files(paths):
        try:
            with open(path, errors="replace") as f:
                for n, line in enumerate(f, 1):
                    for name, regex in found:
                        m = regex.search(line)
                        if m:
                            hits.append({"file": path, "term": name, "line": n,
                                         "text": line[max(0, m.start() - 80):m.end() + 80]})
        except OSError:
            continue
    return hits


def files(paths):
    for path in paths:
        if os.path.isdir(path):
            for base, _, names in os.walk(path):
                for name in names:
                    if name.endswith((".jsonl", ".json", ".log", ".txt")):
                        yield os.path.join(base, name)
        elif os.path.exists(path):
            yield path
