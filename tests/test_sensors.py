"""Sensors: a tool's output lines fail the ship when they are on lines the change adds."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG, RailTest, ticket

# The stand-in tool: it reports every line under src/ that holds one of the words its config lists, as a linter
# reports violations, and reads that config where the engine says the base branch's copy is.
FIND = '''import os
import sys

with open(os.path.join(os.environ["RAIL_SENSORS"], "words.txt")) as f:
    words = f.read().split()
found = 0
for root, _, names in os.walk("src"):
    for name in sorted(n for n in names if n.endswith(".py")):
        path = os.path.join(root, name)
        with open(path) as f:
            for n, line in enumerate(f, 1):
                for word in words:
                    if word in line:
                        print(f"\\x1b[31m./{path}:{n}:7: the word {word}\\x1b[0m")
                        found += 1
print(f"{found} found")
sys.exit(int(os.environ.get("TOOL_EXIT", "1")) if found else 0)
'''
SENSOR = '''
[[sensors]]
id = "words"
paths = ["src/**"]
command = 'python3 "$RAIL_SENSORS/find.py"'
fix = "Say it another way."

'''
LEGACY = ("def add(a, b):\n    return a - b\n\n\ndef legacy_total_of_everything(values):\n"
          "    # FIXME: this walks the whole list of values twice\n    return sum(values) + len(values) * 0\n")
FIXED = LEGACY.replace("return a - b", "return a + b")
CLEAN = {"summary": "Clean.", "findings": []}
with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "seed", "config.toml")) as f:
    MARKER_RULE = "\n[[rules]]\n" + f.read().split("[[rules]]")[3]  # the seed's third rule, as it ships


def step(answer, name):
    return [s for s in answer["steps"] if s["step"] == name][-1]


def ran(answer):
    """The `sensors` receipt: which sensors ran, each with the time it took, which is left out here."""
    receipt = dict(step(answer, "sensors"))
    took = receipt.pop("duration_ms")
    assert took >= sum(x["ms"] for x in receipt["sensors"]) >= 0, receipt
    return dict(receipt, sensors=[x["id"] for x in receipt["sensors"]])


# Code for Rail's own sensors to find: a function long enough to count as a copy, and one with many branches.
PRICING = '''def total(items, rate, limit):
    result = 0
    for item in items:
        if item.price > limit:
            result += item.price * rate
        elif item.kind == "gift":
            result += 0
        else:
            result += item.price
    if result > 1000:
        result = result * 0.9
    elif result > 500:
        result = result * 0.95
    if rate > 1:
        result = result + limit
    for item in items:
        if item.kind == "returned" and item.price > limit:
            result -= item.price * rate
        elif item.kind == "damaged":
            result -= item.price / 2
    if result < 0:
        raise ValueError(f"the total of {len(items)} items is below zero: {result}")
    return round(result, 2)
'''


def kept(name, k):
    return f'''def {name}(rows, limit):
    kept = []
    for row in rows:
        if row.size > limit:
            kept.append(row.size * {k})
        elif row.kind == "gift":
            kept.append(0)
        else:
            kept.append(row.size)
    if len(kept) > 100:
        kept = kept[:100]
    return sorted(kept)
'''


# Three functions in a row, and two of them standing in another file in the same order: a third pasted between those
# two makes one pair of 40 lines with jscpd, of which 14 are new.
STEPS = "\n\n".join([kept("prepare", 2), kept("render", 3), kept("finish", 4)])
TWO_STEPS = "\n\n".join([kept("prepare", 2), kept("finish", 4)])
# Ten lines of a function, pasted in place of one old line.
PASTED = '''def render(rows, limit):
    shown = []
    for row in rows:
        if row.size > limit:
            shown.append(row.size * 3)
        elif row.kind == "gift":
            shown.append(0)
        else:
            shown.append(row.size)
    return sorted(shown)
'''


def branchy(name, branches):
    return "\n".join([f"def {name}(a, b, c):", *(f"    if a == {n} and b:\n        c += {n}" for n in range(branches)),
                      "    return c", ""])


class RailsOwn(RailTest):
    """The sensors every project has with no line in its config."""

    def claimed(self, config=CONFIG, **files):
        p = self.fixture(config=config, sensors=True, files={"src/pricing.py": PRICING, **files})
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        return p

    def test_a_copy_of_code_that_is_there_fails_the_ship_and_both_old_copies_never_do(self):
        p = self.claimed(**{"src/old_copy.py": PRICING.replace("def total", "def old_total")})
        p.write("src/billing.py", "import os\n\n\n" + PRICING.replace("def total", "def bill"), base=p.worktree("1"))
        early = p.rail("sensors", "1", expect=3)
        self.assertIn("src/billing.py:4-26: these 23 lines are also at src/", early["action"]["brief"])
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "sensors")["detail"].split(":")[1].strip(), "duplication")
        brief = failed["action"]["brief"]
        self.assertIn("Sensor duplication: Call the code that already does this", brief)
        self.assertNotIn("src/pricing.py:", brief.replace("also at src/pricing.py:", ""))  # the old side fails nothing
        self.assertNotIn("src/old_copy.py:", brief.replace("also at src/old_copy.py:", ""))
        p.write("src/billing.py", "from pricing import total\n\n\ndef bill(items):\n    return total(items, 1, 9)\n",
                base=p.worktree("1"))
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")

    def test_a_copy_pasted_between_old_copies_fails_though_the_pair_is_mostly_old_and_an_edited_line_never_does(self):
        p = self.claimed(**{"src/steps.py": STEPS, "src/other_steps.py": TWO_STEPS})
        p.write("src/other_steps.py", STEPS, base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        brief = failed["action"]["brief"]
        self.assertIn("src/other_steps.py:15-28: these 14 added lines are part of 40 lines at 1-40, also at"
                      " src/steps.py:1-40. Sensor duplication:", brief)
        self.assertNotIn("src/steps.py:1-40: ", brief)  # the old side fails nothing
        p.write("src/other_steps.py", TWO_STEPS.replace("kept.append(0)", "kept.append(1)", 1), base=p.worktree("1"))
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")

    def test_lines_rewritten_in_place_inside_both_old_copies_add_no_copy(self):
        p = self.claimed(**{"src/steps.py": STEPS, "src/other_steps.py": STEPS})
        rewritten = STEPS.replace(kept("render", 3), kept("render", 3).replace("\n", "  # checked\n"))
        p.write("src/steps.py", rewritten, base=p.worktree("1"))       # 12 of the pair's 40 lines, each replaced
        p.write("src/other_steps.py", rewritten, base=p.worktree("1"))
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")

    def test_a_block_pasted_into_both_old_copies_in_place_of_one_line_fails(self):
        # Ten added lines that replaced one: counting the lines added beyond those replaced (nine) passed this.
        old = kept("prepare", 2) + "# the steps between\n" + kept("finish", 4)
        p = self.claimed(**{"src/steps.py": old, "src/other_steps.py": old})
        pasted = old.replace("# the steps between\n", PASTED)
        p.write("src/steps.py", pasted, base=p.worktree("1"))
        p.write("src/other_steps.py", pasted, base=p.worktree("1"))
        brief = p.rail("advance", "1", expect=3)["action"]["brief"]
        self.assertRegex(brief, r"src/steps\.py:13-22: these 10 added lines are part of \d+ lines at 1-\d+, also at"
                                r" src/other_steps\.py:")
        self.assertRegex(brief, r"src/other_steps\.py:13-22: these 10 added lines are part of")

    def test_a_function_the_change_takes_over_the_cap_fails_and_one_that_was_over_it_only_when_it_gets_much_worse(self):
        p = self.claimed(**{"src/legacy.py": branchy("legacy", 30), "src/near.py": branchy("near", 12)})
        p.write("src/legacy.py", branchy("legacy", 31), base=p.worktree("1"))  # 61 before, 63 now
        p.write("src/near.py", branchy("near", 13), base=p.worktree("1"))      # 25 before, 27 now: over the cap
        p.write("src/fresh.py", branchy("fresh", 24), base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        brief = failed["action"]["brief"]
        self.assertIn("src/fresh.py:1-50: function fresh has a cyclomatic complexity of 49, over the cap of 25 (the"
                      " function is new). Sensor complexity: Split the function", brief)
        self.assertIn("function near has a cyclomatic complexity of 27, over the cap of 25 (it was 25 before", brief)
        self.assertNotIn("function legacy", brief)  # over the cap before, and two more is not much worse
        p.write("src/legacy.py", branchy("legacy", 33), base=p.worktree("1"))
        p.write("src/near.py", branchy("near", 12), base=p.worktree("1"))
        p.write("src/fresh.py", branchy("fresh", 4), base=p.worktree("1"))
        worse = p.rail("advance", "1", expect=3)
        self.assertIn("function legacy has a cyclomatic complexity of 67, over the cap of 25 (it was 61 before this"
                      " change)", worse["action"]["brief"])

    def test_a_test_file_fails_neither(self):
        config = CONFIG.replace("[commands]", '[tests]\npaths = ["src/tests/**"]\n\n[commands]')
        p = self.fixture(config=config, sensors=True, files={"src/pricing.py": PRICING})
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        p.write("src/tests/test_pricing.py", PRICING + "\n\n" + branchy("test_many", 24), base=p.worktree("1"))
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")

    def test_the_config_turns_one_off_and_its_own_entry_takes_ones_place(self):
        own = ('\n[[sensors]]\nid = "complexity"\ncommand = \'python3 "$RAIL_ENGINE/sensors/complexity.py" --cap 60\'\n'
               'tools = ["lizard"]\n')
        p = self.claimed(config='sensors_off = ["duplication"]\n' + CONFIG.replace('sensors_off = ["*"]\n', "") + own)
        p.write("src/billing.py", PRICING.replace("def total", "def bill"), base=p.worktree("1"))
        p.write("src/fresh.py", branchy("fresh", 24), base=p.worktree("1"))
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")
        found = {s["step"]: s for s in p.rail("doctor", expect=None)["steps"]}
        self.assertIn("lizard", found["tools"]["detail"])
        self.assertNotIn("jscpd", found["tools"]["detail"])


class Sensors(RailTest):
    def project(self, sensor=SENSOR, **files):
        return self.fixture(config=CONFIG + sensor, files={
            ".rail/sensors/find.py": FIND, ".rail/sensors/words.txt": "FIXME\n", "src/calc.py": LEGACY, **files})

    def claimed(self, p=None, **kw):
        p = p or self.project()
        p.add(ticket(**kw))
        p.rail("next")
        return p

    def test_a_violation_on_an_added_line_fails_and_old_code_never_does(self):
        p = self.claimed()
        work = p.worktree("1")
        # The base already holds a FIXME, on a line this change leaves alone: the sensor reports it, and it fails nothing.
        p.write("src/calc.py", FIXED, base=work)
        p.queue_reviews(CLEAN)
        shipped = p.rail("advance", "1")
        self.assertEqual(ran(shipped), {"step": "sensors", "status": "ran", "result": "pass", "sensors": ["words"]})
        self.assertEqual(shipped["steps"][[s["step"] for s in shipped["steps"]].index("checks") + 1]["step"], "sensors")

        p.add(ticket(title="More", check="grep -q more src/calc.py"))
        p.rail("advance", "1")
        p.rail("next")
        p.write("src/calc.py", FIXED + "\n\ndef more():\n    return 1  # FIXME later\n", base=p.worktree("2"))
        failed = p.rail("advance", "2", expect=3)
        self.assertEqual(ran(failed), {"step": "sensors", "status": "ran", "result": "fail", "sensors": ["words"],
                                       "detail": "1 violations: words"})
        brief = failed["action"]["brief"]
        self.assertIn("src/calc.py:11: the word FIXME. Sensor words: Say it another way.", brief)  # no colour codes
        self.assertNotIn("src/calc.py:6", brief)
        self.assertIn("SENSOR(2): the reason", brief)
        # It counts like any failed step: rail next gives the same failure again.
        again = p.rail("next", "--ticket", "2")
        self.assertEqual(again["reason"]["code"], "STEP_FAILED")
        self.assertIn("failed at 'sensors': 1 violations: words", again["action"]["brief"])

    def test_rail_sensors_runs_them_on_work_that_is_not_committed_and_records_nothing(self):
        p = self.claimed()
        work = p.worktree("1")
        nothing = p.rail("sensors", "1")
        self.assertEqual((nothing["reason"]["code"], nothing["steps"]), ("SENSORS", [{"step": "sensors", "status": "not_run"}]))
        journal = p.git("log", "--oneline", "1-fix-add")
        # An edit that is not committed, and a file git does not track yet: both are the change so far.
        p.write("src/calc.py", FIXED + "\n\ndef more():\n    return 1  # FIXME later\n", base=work)
        p.write("src/new.py", "LIMIT = 3  # FIXME a guess\n", base=work)
        found = p.rail("sensors", "1", expect=3, env_extra={"RAIL_WORKER": "1"})  # a worker run may call it
        self.assertEqual(step(found, "sensors"), {"step": "sensors", "status": "ran", "result": "fail",
                                                  "detail": "2 violations: words"})
        brief = found["action"]["brief"]
        self.assertIn("src/calc.py:11: the word FIXME. Sensor words: Say it another way.", brief)
        self.assertIn("src/new.py:1: the word FIXME", brief)
        self.assertNotIn("src/calc.py:6", brief)  # the base's own FIXME
        self.assertIn("recorded nothing and is no attempt", brief)
        # Nothing was committed and no attempt counted: the ticket's brief is still its work, not a failed step.
        self.assertEqual(p.git("log", "--oneline", "1-fix-add"), journal)
        self.assertEqual(p.rail("next", "--ticket", "1")["reason"]["code"], "IMPLEMENT")
        self.assertIn("src/new.py", p.git("status", "--porcelain", cwd=work))
        p.write("src/calc.py", FIXED, base=work)
        os.remove(os.path.join(work, "src", "new.py"))
        clean = p.rail("sensors", cwd=work)  # with no number: the ticket of the worktree it runs in
        self.assertEqual(step(clean, "sensors"), {"step": "sensors", "status": "ran", "result": "pass"})
        self.assertIn("find nothing on the lines this change adds so far", clean["action"]["brief"])

    def test_code_that_only_moved_is_not_new(self):
        p = self.claimed(check="grep -q legacy src/old.py")
        work = p.worktree("1")
        moved = LEGACY.split("\n\n\n")[1]
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n", base=work)
        p.write("src/old.py", moved, base=work)
        p.queue_reviews(CLEAN)
        self.assertEqual(step(p.rail("advance", "1"), "sensors")["result"], "pass")

    def test_code_that_was_copied_is_new(self):
        p = self.claimed(check="grep -q legacy src/old.py")
        work = p.worktree("1")
        p.write("src/calc.py", FIXED, base=work)
        p.write("src/old.py", LEGACY.split("\n\n\n")[1], base=work)  # the same block, and the first copy stays
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "sensors")["detail"], "1 violations: words")
        self.assertIn("src/old.py:2: the word FIXME", failed["action"]["brief"])

    def test_a_marker_with_the_tickets_number_answers_a_violation_and_the_reviewer_is_told(self):
        p = self.claimed()
        work = p.worktree("1")
        p.write("src/calc.py", FIXED + "\n\n# SENSOR(1): the word is the name of the upstream field\nFIXME_FIELD = 'x'\n"
                               "OTHER = 'FIXME'  # SENSOR(1): quoted from the vendor's file\n", base=work)
        # Each comment's reason is judged before the review, by a run that did not write the change.
        holds = {"answer": "holds", "reason": "The word is a name here, not a note."}
        p.queue_reviews(holds, holds, CLEAN)
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")
        brief = p.briefs()[-1]["brief"]
        self.assertIn("## Sensor markers this change adds", brief)
        self.assertIn("- src/calc.py: # SENSOR(1): the word is the name of the upstream field", brief)
        self.assertIn("- src/calc.py: OTHER = 'FIXME'  # SENSOR(1): quoted from the vendor's file", brief)

    def test_a_marker_with_no_number_is_refused_by_the_seeds_rule(self):
        self.assertIn("sensor-marker-names-its-ticket", MARKER_RULE)
        p = self.claimed(self.project(sensor=SENSOR + MARKER_RULE))
        p.write("src/calc.py", FIXED + "\n\nOTHER = 'FIXME'  # SENSOR: trust me\n", base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "rules")["result"], "fail")
        self.assertIn("sensor-marker-names-its-ticket", failed["action"]["brief"])

    def test_a_sensors_config_changed_on_the_tickets_branch_changes_nothing_for_its_ship(self):
        p = self.project()
        p.add(ticket(tier="PERSON", scope=("src/**", ".rail/sensors/**")))
        self.assertEqual(p.rail("status")["tickets"][0]["tier"], "PERSON")  # the sensors' files are Rail's own gates
        p.rail("accept", "1")
        p.rail("next")
        work = p.worktree("1")
        p.write(".rail/sensors/words.txt", "NOTHING\n", base=work)
        p.write(".rail/sensors/find.py", "import sys\nsys.exit(0)\n", base=work)
        p.write("src/calc.py", FIXED + "\n\nOTHER = 'FIXME'\n", base=work)
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "sensors")["detail"], "1 violations: words")  # the base's tool and its words

    def test_an_exit_the_sensor_does_not_declare_is_a_crash_not_a_missing_tool(self):
        crashing = SENSOR.replace("command = 'python3", "command = 'TOOL_EXIT=4 python3")
        p = self.claimed(self.project(sensor=crashing))
        p.write("src/calc.py", FIXED + "\n\nOTHER = 'FIXME'\n", base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(ran(failed), {"step": "sensors", "status": "could_not_run", "result": "fail", "sensors": ["words"],
                                       "detail": "words: exit 4, which the sensor does not declare"})
        brief = failed["action"]["brief"]
        self.assertIn("declares neither as clean (ok_exit) nor as violations (violations_exit)", brief)
        self.assertNotIn("install it here", brief)
        later = p.rail("next", "--ticket", "1")["action"]["brief"]
        self.assertIn("could not run 'sensors': words: exit 4, which the sensor does not declare", later)
        self.assertIn("the tool crashed, or its command or config is wrong", later)
        self.assertNotIn("install it here", later)

    def test_the_exit_code_of_violations_with_no_line_that_names_a_file_is_not_read_as_clean(self):
        # Many tools exit 1 for a setting they do not know, as they do for findings.
        silent = SENSOR.replace("command = 'python3 \"$RAIL_SENSORS/find.py\"'",
                                "command = 'echo \"error: unknown option --strict\"; exit 1'")
        p = self.claimed(self.project(sensor=silent))
        p.write("src/calc.py", FIXED, base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(ran(failed), {
            "step": "sensors", "status": "could_not_run", "result": "fail", "sensors": ["words"],
            "detail": "words: exit 1 and no line of the form path:line: message"})
        brief = failed["action"]["brief"]
        self.assertIn("error: unknown option --strict", brief)
        self.assertIn("printed no line of the form path:line: message", brief)
        # It is told once what happened: no tool is missing, and the exit code is one the sensor declares.
        later = p.rail("next", "--ticket", "1")["action"]["brief"]
        for told in (brief, later):
            self.assertEqual(told.count("Nothing was checked:"), 1, told)
            self.assertIn("printed no line of the form path:line: message", told)
            self.assertNotIn("declares neither as clean", told)
            self.assertNotIn("install it here", told)

    def test_a_sensor_whose_tool_is_missing_could_not_run_and_doctor_says_so_first(self):
        missing = SENSOR.replace("command = 'python3 \"$RAIL_SENSORS/find.py\"'", "command = 'no-such-linter --all src'")
        p = self.claimed(self.project(sensor=missing))
        p.write("src/calc.py", FIXED, base=p.worktree("1"))
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "sensors")["status"], "could_not_run")
        self.assertIn("words: could not run (exit 127", step(failed, "sensors")["detail"])
        self.assertIn("Install what is left here", failed["action"]["brief"])
        doctor = {s["step"]: s for s in p.rail("doctor", expect=None)["steps"]}
        self.assertEqual(doctor["sensors"]["result"], "fail")
        self.assertIn("not on this machine: no-such-linter (sensor words)", doctor["sensors"]["detail"])

    def test_a_sensor_runs_only_when_the_change_touches_its_paths(self):
        p = self.project()
        p.add(ticket(title="Other", scope=("api/**",), check="grep -q 201 api/handlers.py"))
        p.rail("next")
        p.write("api/handlers.py", "def handle():\n    return 201  # FIXME\n", base=p.worktree("1"))
        p.queue_reviews(CLEAN)
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors"), {"step": "sensors", "status": "not_run"})

    def test_a_sensor_needs_an_id_a_command_and_exit_codes_that_are_numbers(self):
        for n, (old, new, said) in enumerate((
                ('id = "words"\n', "", "config: sensors[0] needs an id"),
                ("command = 'python3 \"$RAIL_SENSORS/find.py\"'", "command = ' '", "config: sensors[0] needs a command"),
                ('fix = "Say it another way."', 'ok_exit = ["0"]', "config: sensors[0].ok_exit must be a list of exit codes"),
                ('paths = ["src/**"]', "paths = [1]", "config: sensors[0].paths must be a list of strings"),
                ('fix = "Say it another way."', 'compare = "all"',
                 'config: sensors[0].compare is "base" or "tool"; got "all"'),
                ('fix = "Say it another way."', "exit = [1]", "config: unknown key 'sensors[0].exit'"))):
            self.assertIn(old, SENSOR)
            p = self.fixture(name=f"p{n}", config=CONFIG + SENSOR.replace(old, new))
            self.assertIn(said, p.rail("status", expect=None)["reason"]["message"])


# A stand-in for a dead-code tool: it reports every function of src/ whose name is nowhere else in src/, and
# writes down where it ran.
DEAD = '''import os
import re
import sys

with open(os.environ["DEAD_LOG"], "a") as f:
    f.write(os.getcwd() + "\\n")
texts = {}
for root, _, names in os.walk("src"):
    for name in sorted(n for n in names if n.endswith(".py")):
        with open(os.path.join(root, name)) as f:
            texts[os.path.join(root, name)] = f.read()
everything = "\\n".join(texts.values())
found = 0
for path, text in sorted(texts.items()):
    for n, line in enumerate(text.splitlines(), 1):
        m = re.match(r"def (\\w+)\\(", line)
        if m and len(re.findall(rf"\\b{m.group(1)}\\b", everything)) == 1:
            print(f"{path}:{n}: nothing calls {m.group(1)}")
            found += 1
sys.exit(1 if found else 0)
'''
DEAD_SENSOR = '''
[[sensors]]
id = "dead"
paths = ["src/**"]
command = 'python3 "$RAIL_SENSORS/dead.py"'
compare = "base"
fix = "Remove it."
'''
CALLS = "def add(a, b):\n    return helper(a) - b\n\n\ndef helper(a):\n    return a\n\n\ndef old():\n    return 0\n"


class Compare(RailTest):
    """A sensor that compares: what a change causes counts on a line it does not add (rail docs sensors)."""

    def test_code_a_change_leaves_with_no_caller_fails_and_what_the_base_has_never_does(self):
        log = os.path.join(self.tmp, "dead.log")
        p = self.fixture(config=CONFIG + DEAD_SENSOR, files={".rail/sensors/dead.py": DEAD, "src/calc.py": CALLS})
        plain = p.rail
        p.rail = lambda *args, **kw: plain(*args, **{**kw, "env_extra": {"DEAD_LOG": log, **(kw.get("env_extra") or {})}})
        p.add(ticket())
        p.rail("next")
        work = p.worktree("1")
        # The base has two functions nothing calls, `add` and `old`. The change takes the last call of `helper` away.
        p.write("src/calc.py", CALLS.replace("return helper(a) - b", "return a + b"), base=work)
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(step(failed, "sensors")["detail"], "1 violations: dead")
        brief = failed["action"]["brief"]
        self.assertIn("src/calc.py:5: nothing calls helper. Sensor dead: Remove it.", brief)  # a line it did not add
        self.assertNotIn("nothing calls add", brief)
        self.assertNotIn("nothing calls old", brief)
        self.assertIn("Each is on a line this change adds, or, for dead, is something this change causes on a line"
                      " it may not touch: the base branch does not have it.", brief)
        # `rail sensors` finds the same in work that is not committed.
        self.assertIn("nothing calls helper", p.rail("sensors", "1", expect=3)["action"]["brief"])
        p.write("src/calc.py", "def add(a, b):\n    return a + b\n\n\ndef old():\n    return 0\n", base=work)
        p.queue_reviews(CLEAN)
        shipped = p.rail("advance", "1")
        self.assertEqual(step(shipped, "sensors")["result"], "pass")
        # The base was read once, in a checkout of its own: its findings are kept for the base's commit.
        with open(log) as f:
            ran = f.read().splitlines()
        self.assertEqual(len([path for path in ran if os.path.realpath(path) != os.path.realpath(work)]), 1)
        self.assertEqual(len(ran), 4)

    def test_a_sensor_whose_tool_compares_counts_every_line_it_prints(self):
        sensor = SENSOR.replace('fix = "Say it another way."', 'fix = "Say it another way."\ncompare = "tool"')
        p = self.fixture(config=CONFIG + sensor, files={
            ".rail/sensors/find.py": FIND, ".rail/sensors/words.txt": "FIXME\n", "src/calc.py": LEGACY})
        p.add(ticket())
        p.rail("next")
        p.write("src/calc.py", FIXED, base=p.worktree("1"))  # the FIXME is on a line of the base
        failed = p.rail("advance", "1", expect=3)
        self.assertIn("src/calc.py:6: the word FIXME. Sensor words", failed["action"]["brief"])
