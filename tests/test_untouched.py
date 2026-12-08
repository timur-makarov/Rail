"""The engine's own checks leave a ticket's worktree as they found it. A project's check that rewrites a tracked
file, or leaves a file behind, left the worktree dirty, and a dirty worktree reads as work in progress: a ticket
that had just shipped was answered with the build brief again. The step that ran the command names the files, and
after the checks they are put back (steps.Watch)."""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CHECK_ADD, CONFIG, RailTest, ticket

FIXED = "def add(a, b):\n    return a + b\n"
HANDLERS = "def handle():\n    return 200\n"
# A check that passes, rewrites a tracked file and leaves a file git does not track.
WRITES = CHECK_ADD + " && echo '# checked' >> api/handlers.py && echo seen > check.out"
REWROTE = "rewrote tracked files, which Rail put back: api/handlers.py"
SENSOR = '''
[[sensors]]
id = "words"
paths = ["src/**"]
command = "echo '# sensed' >> api/handlers.py; echo seen > sensor.out"
'''


def status(p, nn="1"):
    return p.git("status", "--porcelain", "--untracked-files=all", cwd=p.worktree(nn)).splitlines()


def receipt(answer, step):
    return [s for s in answer["steps"] if s["step"] == step][-1]


def events(p, step, branch="1-fix-add"):
    rows = [json.loads(line) for line in p.git("show", f"{branch}:.rail/journal/1-events.jsonl").splitlines()]
    return [e for e in rows if e["event"] == "step" and e["step"] == step]


class Untouched(RailTest):
    def claimed(self, **kw):
        check = kw.pop("check", CHECK_ADD)
        p = self.fixture(**kw)
        p.add(ticket(check=check))
        p.rail("next")
        p.write("src/calc.py", FIXED, base=p.worktree("1"))
        return p

    def test_a_check_that_rewrites_a_tracked_file_leaves_a_shipped_ticket_shipped(self):
        p = self.claimed(check=WRITES)
        shipped = p.rail("advance", "1")
        said = receipt(shipped, "checks")
        self.assertEqual(said["result"], "pass")
        # The step names what its command changed: a fault of the project's check.
        self.assertTrue(said["detail"].endswith(f"; {REWROTE}; left files behind, which Rail removed: check.out"),
                        said["detail"])
        (event,) = events(p, "checks")
        self.assertEqual((event["rewrote"], event["left_behind"]), (["api/handlers.py"], ["check.out"]))
        self.assertEqual(event["detail"], WRITES)  # the event's detail still names the command and no more
        # The worktree is as the checks found it, so the ticket reads as shipped, not as back at work.
        self.assertEqual(status(p), [])
        with open(os.path.join(p.worktree("1"), "api", "handlers.py")) as f:
            self.assertEqual(f.read(), HANDLERS)
        self.assertNotEqual(shipped["reason"]["code"], "IMPLEMENT", shipped)
        self.assertEqual(p.rail("advance", "1")["state"], "merged")

    def test_verify_and_a_sensor_are_each_named_for_what_they_changed(self):
        verify = "python3 -m py_compile src/calc.py && echo '# verified' >> api/handlers.py"
        p = self.claimed(config=CONFIG.replace('sensors_off = ["*"]\n', "").replace(
            'verify = "python3 -m py_compile src/calc.py"', f'verify = "{verify}"') + SENSOR)
        shipped = p.rail("advance", "1")
        self.assertEqual(receipt(shipped, "verify")["detail"], f"exit 0; {REWROTE}")
        # The file was changed already when the sensor wrote to it again: only what a command adds is its own.
        self.assertEqual(receipt(shipped, "sensors")["detail"],
                         "words left files behind, which Rail removed: sensor.out")
        self.assertEqual(status(p), [])
        self.assertNotEqual(shipped["reason"]["code"], "IMPLEMENT", shipped)

    def test_rail_sensors_puts_back_what_a_sensor_rewrote_and_keeps_every_file_of_the_worker(self):
        p = self.claimed(config=CONFIG.replace('sensors_off = ["*"]\n', "") + SENSOR)
        work = p.worktree("1")
        p.write("src/notes.py", "NOTES = []\n", base=work)  # a file of the worker's that git does not track yet
        before = status(p)
        found = p.rail("sensors", "1")
        # In a worktree with work that is not committed, a file the sensor left behind is named and stays.
        self.assertEqual(receipt(found, "sensors")["detail"],
                         f"words {REWROTE}; left files behind, which are still there: sensor.out")
        self.assertEqual(status(p), sorted([*before, "?? sensor.out"]))
        with open(os.path.join(work, "src", "calc.py")) as f:
            self.assertEqual(f.read(), FIXED)


if __name__ == "__main__":
    import unittest
    unittest.main()
