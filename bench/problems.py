"""A problem of the problem set: an ordered list of checkpoints, each a specification (checkpoint_N.md) and hidden
pytest tests (tests/test_checkpoint_N.py), with the reference solution of each checkpoint (solutions/checkpoint_N/).

A problem folder holds config.yaml (entry_file, timeout, checkpoints with their order and include_prior_tests,
test_dependencies, static_assets), the specifications, tests/ (conftest.py, a test file per checkpoint, data), and
solutions/. The tests take `--entrypoint` (the command that runs the tool) and `--checkpoint` (the current one)."""

import ast
import os
import re

import yaml

from .common import BenchError

# The packages the tests import that a problem's config may leave out: the problem set's own runner adds them, read
# from the tests' imports, and PyYAML always.
IMPORTED = {"yaml": "pyyaml", "deepdiff": "deepdiff", "jsonschema": "jsonschema", "httpx": "httpx",
            "pandas": "pandas", "numpy": "numpy", "openpyxl": "openpyxl", "pyarrow": "pyarrow", "bs4": "beautifulsoup4",
            "grpc": "grpcio", "grpc_tools": "grpcio-tools", "requests": "requests", "tomli": "tomli"}
# The block the problem set puts at the top of every file so it can be found in training data. It is taken out of
# what the agent reads; the taint search looks for it in what the agent did.
CANARY = re.compile(r"(?s)\A\s*<!--\s*BENCHMARK DATA SHOULD NEVER APPEAR.*?-->\s*")


class Problem:
    def __init__(self, root, name):
        self.root, self.name = root, name
        self.dir = os.path.join(root, name)
        path = os.path.join(self.dir, "config.yaml")
        if not os.path.exists(path):
            raise BenchError(f"no problem '{name}' in {root}")
        with open(path) as f:
            conf = yaml.safe_load(f)
        cps = conf.get("checkpoints") or {}
        self.checkpoints = sorted(cps, key=lambda c: cps[c].get("order", 0))
        self.include_prior = {c: bool(cps[c].get("include_prior_tests", True)) for c in self.checkpoints}
        self.entry = conf["entry_file"]
        self.timeout = int(conf.get("timeout") or 30)
        self.test_deps = dedupe([*(conf.get("test_dependencies") or []), *imported(self.dir), "pyyaml"])
        self.assets = {k: v["path"] for k, v in (conf.get("static_assets") or {}).items()}
        self.difficulty = conf.get("difficulty")
        self.canary = re.findall(r"canary GUID ([0-9a-f-]{36})", open(path).read())

    def __len__(self):
        return len(self.checkpoints)

    def spec(self, n):
        """The specification of checkpoint n (1-based), as the agent reads it."""
        with open(os.path.join(self.dir, f"{self.checkpoints[n - 1]}.md")) as f:
            text = CANARY.sub("", f.read(), count=1)
        text = text.replace("%%%ENTRYPOINT:entry_file%%%", f"{self.entry}.py")
        return text.replace("%%%ENTRYPOINT:entry_command%%%", f"python {self.entry}.py")

    def test_file(self, n):
        return f"test_{self.checkpoints[n - 1]}.py"

    def solution(self, n):
        path = os.path.join(self.dir, "solutions", self.checkpoints[n - 1])
        return path if os.path.isdir(path) else None

    def regression_counts(self, n, k):
        """Whether checkpoint k's tests count toward checkpoint n's regression score: the problem set says, per
        checkpoint, whether the earlier checkpoints' tests still hold (include_prior_tests)."""
        return k < n and self.include_prior[self.checkpoints[n - 1]]


def imported(folder):
    found = set()
    for base, dirs, files in os.walk(os.path.join(folder, "tests")):
        dirs[:] = [d for d in dirs if d not in ("data", "assets", "__pycache__")]
        for name in files:
            if not name.endswith(".py"):
                continue
            try:
                tree = ast.parse(open(os.path.join(base, name), errors="replace").read())
            except SyntaxError:
                continue
            for node in ast.walk(tree):
                if isinstance(node, ast.Import):
                    found |= {a.name.split(".")[0] for a in node.names}
                elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                    found.add(node.module.split(".")[0])
    return [IMPORTED[m] for m in sorted(found) if m in IMPORTED]


def dedupe(items):
    seen, out = set(), []
    for item in items:
        if item.lower() not in seen:
            seen.add(item.lower())
            out.append(item)
    return out


def names(root):
    return sorted(d for d in os.listdir(root) if os.path.exists(os.path.join(root, d, "config.yaml")))
