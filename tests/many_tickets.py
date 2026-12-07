"""Time `rail status` and `rail next` in a project that holds many merged tickets.

    python3 tests/many_tickets.py DIR COUNT [COUNT ...]

One ticket is taken through the real loop to its merge. Its ticket file, journal and review file are then written
again under each further id, each in a commit of its own with the `Ticket:` trailer, so the base branch looks as it
does after COUNT merged tickets. One more ticket is accepted and left waiting, so `next` has work to find. Each
command is timed three times and the middle time is printed. DIR is made new. No model and no network."""

import json
import os
import statistics
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import railtest  # noqa: E402
from railtest import Fixture, ticket  # noqa: E402


def environment(tmp):
    home = os.path.join(tmp, "home")
    os.makedirs(home)
    config = os.path.join(home, ".gitconfig")
    with open(config, "w") as f:
        f.write("[user]\n\tname = Rail Test\n\temail = rail@example.com\n[commit]\n\tgpgsign = false\n"
                "[init]\n\tdefaultBranch = main\n")
    os.environ.update(GIT_CONFIG_GLOBAL=config, GIT_CONFIG_NOSYSTEM="1", CLAUDE_CODE_REMOTE="true",
                      RAIL_PYCACHE=os.path.join(tmp, "pycache"))
    os.environ.pop("GITHUB_ACTIONS", None)


def merged_one(p):
    """Ticket 1 through the real loop; what its merge left on the base branch."""
    p.add(ticket(tier="AUTO"))
    p.rail("next")
    p.fix_calc("1")
    state = p.rail("advance", "1")["state"]
    while state != "merged":
        state = p.rail("advance", "1")["state"]
    files = {path: p.git("show", f"main:{path}") for path in p.git("ls-tree", "-r", "--name-only", "main", ".rail/tickets/",
                                                                    ".rail/journal/").splitlines()
             if os.path.basename(path).startswith("1")}
    return files, p.git("log", "-1", "--format=%B", "main")


def copies(p, files, message, count):
    """Tickets 2..count, each its own commit on the base branch, written with one git fast-import."""
    lines = []
    for nn in range(2, count + 1):
        text = message.replace("Ticket: 1", f"Ticket: {nn}").encode()
        lines.append(b"commit refs/heads/main\ncommitter Rail Test <rail@example.com> %d +0000\ndata %d\n%s\n"
                     % (1700000000 + nn, len(text), text))
        if nn == 2:
            lines.append(b"from refs/heads/main^0\n")
        for path, body in files.items():
            folder, name = os.path.split(path)
            blob = body.replace('"ticket": "1"', f'"ticket": "{nn}"').encode() + b"\n"
            lines.append(b"M 100644 inline %s/%s\ndata %d\n%s\n" % (folder.encode(), (str(nn) + name[1:]).encode(),
                                                                   len(blob), blob))
    subprocess.run(["git", "fast-import", "--quiet"], cwd=p.root, input=b"".join(lines), check=True)
    p.git("reset", "--quiet", "--hard", "main")


def timed(p, *args):
    took = []
    for _ in range(3):
        start = time.monotonic()
        p.rail(*args)
        took.append(time.monotonic() - start)
    return statistics.median(took)


def main():
    root, counts = sys.argv[1], [int(x) for x in sys.argv[2:]]
    os.makedirs(root)
    environment(os.path.realpath(root))
    railtest.INIT_CACHE = None
    for count in counts:
        p = Fixture(os.path.join(os.path.realpath(root), f"proj-{count}"))
        files, message = merged_one(p)
        copies(p, files, message, count)
        p.add(ticket(title="Fix add again", tier="AUTO"))
        row = {"merged tickets": count}
        for verb in ("status", "next"):
            row[f"rail {verb}, seconds"] = round(timed(p, verb), 2)
        print(json.dumps(row), flush=True)


if __name__ == "__main__":
    main()
