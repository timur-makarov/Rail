#!/usr/bin/env python3
"""Rail's duplication sensor (rail docs sensors): code this change adds that stands somewhere else too. One
violation a line, `path:start-end: message`, and exit 1 with any.

jscpd compares every source file of the tree, so a copy of code that was there before is found. Each pair it finds
is printed once for each side that the change wrote: more than half of the side's lines are lines the change
adds, or one run of added lines inside it is a copy by itself, as long as jscpd's own --min-lines, counted less the
lines that run replaced. Such a run is printed alone: jscpd joins new code pasted next to old code that is copied
too into one long pair, mostly old. Two old copies fail nothing, nor do lines edited inside one of them, and the
engine drops code that was only moved.

usage: duplication.py [--min-tokens N] [--min-lines N]
"""

import json
import os
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import common  # noqa: E402

MIN_TOKENS, MIN_LINES = 50, 10
# Source code only: a second copy of a config block, a table of data or a page of text is no finding.
FORMATS = ("python,javascript,jsx,typescript,tsx,rust,go,java,kotlin,c,cpp,csharp,ruby,php,swift,scala,lua,dart,"
           "elixir,bash")


def option(argv, name, default):
    return argv[argv.index(name) + 1] if name in argv else str(default)


def new_copies(hunks, start, end, least):
    """The ranges of one side of a pair, lines start to end, that the change made a copy: the whole side when more
    than half of its lines are added, else each run of added lines inside it that has at least `least` lines more
    than it replaced. A file the change adds (hunks None) is new throughout. An edit inside an old copy adds no
    copy: a line or a block rewritten, however long, replaces as many lines as it adds."""
    if hunks is None:
        return [(start, end)]
    runs = [(max(first, start), min(first + count - 1, end), replaced)
            for _, replaced, first, count in hunks if count and first <= end and first + count - 1 >= start]
    if 2 * sum(last - first + 1 for first, last, _ in runs) > end - start + 1:
        return [(start, end)]
    return [(first, last) for first, last, replaced in runs if last - first + 1 - replaced >= least]


def main(argv):
    touched = set(common.changed(common.base()))
    if not touched:
        return 0
    with tempfile.TemporaryDirectory(prefix="rail-duplication-") as tmp:
        ran = subprocess.run(
            ["jscpd", "--min-tokens", option(argv, "--min-tokens", MIN_TOKENS),
             "--min-lines", option(argv, "--min-lines", MIN_LINES), "--format", FORMATS,
             "--ignore", ",".join(f"**/{part}**" for part in common.SKIP),
             "--reporters", "json", "--output", tmp, "--silent", "--no-tips", "."],
            capture_output=True, text=True, errors="replace")
        report = os.path.join(tmp, "jscpd-report.json")
        if ran.returncode != 0 or not os.path.exists(report):
            sys.stderr.write(ran.stdout + ran.stderr)
            return 127 if ran.returncode == 127 else 2
        with open(report, encoding="utf-8") as f:
            pairs = json.load(f).get("duplicates") or []
    failed, start, hunks, least = 0, common.base(), {}, int(option(argv, "--min-lines", MIN_LINES))
    for pair in pairs:
        sides = [pair["firstFile"], pair["secondFile"]]
        for mine, other in (sides, sides[::-1]):
            path = os.path.normpath(mine["name"])
            if path not in touched:
                continue
            if path not in hunks:
                hunks[path] = common.hunks(start, path)
            whole = f"{pair.get('lines') or mine['end'] - mine['start'] + 1} lines"
            where = f"{os.path.normpath(other['name'])}:{other['start']}-{other['end']}"
            for first, last in new_copies(hunks[path], mine["start"], mine["end"], least):
                if (first, last) == (mine["start"], mine["end"]):
                    print(f"{path}:{first}-{last}: these {whole} are also at {where}")
                else:
                    print(f"{path}:{first}-{last}: these {last - first + 1} lines are part of {whole}"
                          f" ({path}:{mine['start']}-{mine['end']}) that are also at {where}")
                failed += 1
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
