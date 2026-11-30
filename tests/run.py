#!/usr/bin/env python3
"""Run the end-to-end tests on several workers: python3 tests/run.py [-j N] [-k TEXT] [--languages].

Every test builds its own project in a temporary folder, so tests don't touch each other. unittest has no
parallel mode, so this hands the tests one at a time to worker processes, the slowest first, and prints the output
of each test that fails. `python3 -m unittest discover -s tests` still runs them one after another.

--languages runs only the language tests: tests/test_languages.py, which takes one small real project per
supported language (tests/projects/) from rail init to a merged ticket with that language's own toolchain, and
tests/test_gates_LANGUAGE.py, which plants a violation for each of a language's sensors and its fix step. A
plain run skips a language whose toolchain this machine lacks; with --languages that is a failure, so a pass
means all four ran. It ends with the parts of a profile's verify that were left out because their tool is
missing here: those lines of the profile are still unchecked.
"""

import argparse
import concurrent.futures
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
# How long each test took in the last run on this machine, so the next run starts the slowest first and no worker is
# left with a long test at the end. Kept outside the repository; a test it doesn't know counts as slow.
TIMES = os.path.join(os.path.expanduser("~"), ".cache", "rail", "test-times.json")


def ids(suite):
    for item in suite:
        if isinstance(item, unittest.TestSuite):
            yield from ids(item)
        else:
            yield item.id()


def start_worker():
    sys.path.insert(0, HERE)
    os.chdir(HERE)


def run_one(name):
    """Run one test in this worker: (name, passed, skipped, output, seconds)."""
    out = io.StringIO()
    start = time.time()
    result = unittest.TextTestRunner(stream=out, verbosity=2, buffer=True).run(
        unittest.defaultTestLoader.loadTestsFromName(name))
    return name, result.wasSuccessful(), len(result.skipped), out.getvalue(), time.time() - start


def real_git(folder):
    """On macOS /usr/bin/git is Xcode's stand-in, which looks the real git up at every call: that triples what a git
    command costs, and the tests run git a hundred thousand times. Lays the real git out in `folder` as it is installed
    (bin, libexec, share), so that it still finds its own helpers, and returns the folder to put first on PATH; None
    where git is not the stand-in."""
    if sys.platform != "darwin" or shutil.which("git") != "/usr/bin/git":
        return None
    found = subprocess.run(["xcrun", "--find", "git"], capture_output=True, text=True).stdout.strip()
    usr = os.path.dirname(os.path.dirname(found))
    if not found or not all(os.path.isdir(os.path.join(usr, part)) for part in ("libexec", "share")):
        return None
    os.makedirs(os.path.join(folder, "bin"))
    os.symlink(found, os.path.join(folder, "bin", "git"))
    for part in ("libexec", "share"):
        os.symlink(os.path.join(usr, part), os.path.join(folder, part))
    return os.path.join(folder, "bin")


def load_times():
    try:
        with open(TIMES) as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save_times(times):
    try:
        os.makedirs(os.path.dirname(TIMES), exist_ok=True)
        with open(TIMES, "w") as f:
            json.dump(times, f, indent=0, sort_keys=True)
    except OSError:
        pass


def main():
    parser = argparse.ArgumentParser(description="Run Rail's tests on several workers.")
    parser.add_argument("-j", "--jobs", type=int, default=2 * (os.cpu_count() or 2),
                        help="worker processes (default: twice the CPUs)")
    parser.add_argument("-k", dest="text", help="run only the tests whose id contains this text")
    parser.add_argument("--languages", action="store_true",
                        help="run only the language tests, and fail where a language's toolchain is missing")
    args = parser.parse_args()

    sys.path.insert(0, HERE)
    names = sorted(ids(unittest.defaultTestLoader.discover(HERE)))
    broken = [n for n in names if n.startswith("unittest.loader._FailedTest")]
    if broken:
        print("These test files don't import: " + ", ".join(n.rsplit(".", 1)[-1] for n in broken))
        return 1
    report = None
    if args.languages:
        names = [n for n in names if n.startswith(("test_languages.", "test_gates_"))]
        report = tempfile.NamedTemporaryFile(prefix="rail-languages-", suffix=".txt", delete=False).name
        os.environ.update(RAIL_LANGUAGES="1", RAIL_LANGUAGES_REPORT=report)  # the workers inherit it
    if args.text:
        names = [n for n in names if args.text in n]
    if not names:
        print("No tests match.")
        return 1
    # Kept for the run, and shared by the workers (tests/railtest.py): what rail init made of each fixture's files, and
    # the engine's compiled files.
    cache = tempfile.mkdtemp(prefix="rail-test-run-")
    os.environ.update(RAIL_TEST_INIT_CACHE=os.path.join(cache, "init"), RAIL_PYCACHE=os.path.join(cache, "pycache"))
    git = real_git(os.path.join(cache, "git"))
    if git:
        os.environ["PATH"] = git + os.pathsep + os.environ["PATH"]
    times = load_times()
    names.sort(key=lambda n: -times.get(n, float("inf")))
    jobs = max(1, min(args.jobs, len(names)))
    start = time.time()
    failed, skipped = [], 0
    try:
        with concurrent.futures.ProcessPoolExecutor(jobs, initializer=start_worker) as pool:
            for name, passed, skips, output, took in pool.map(run_one, names):
                times[name] = round(took, 2)
                skipped += skips
                if not passed:
                    failed.append(name)
                    print(output)
    finally:
        shutil.rmtree(cache, ignore_errors=True)
    took = time.time() - start
    save_times(times)
    if report:
        with open(report) as f:
            left = sorted(set(f.read().splitlines()))
        os.unlink(report)
        print("\n".join(left) if left else "Every part of every profile's verify ran.")
    print(f"{len(names)} tests on {jobs} workers in {took:.0f}s" + (f", {skipped} skipped" if skipped else "")
          + (": OK" if not failed else f": FAILED {len(failed)}\n" + "\n".join(failed)))
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
