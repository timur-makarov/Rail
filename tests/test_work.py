"""rail work: the engine starts the worker on a ticket's brief, keeps the claim alive while it works, and records the
run. The worker is tests/fake_worker.py, which prints what the test queues in the shape of the CLI's stream."""

import json
import os
import shlex
import subprocess
import sys
import threading
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import APPROVE, CONFIG, FAKE_WORKER, RAIL, RailTest, ticket

MEND = CONFIG + f'\n[worker]\ncommand = "python3 {FAKE_WORKER}"\n'  # the worker, and rail work's own run of the checks
WORK = MEND + "mend_rounds = 0\n"                                   # the worker alone
FIXED = "def add(a, b):\n    return a + b\n"


def events(fx, ref="1-fix-add", name=None, nn="1"):
    text = fx.git("show", f"{ref}:.rail/journal/{nn}-events.jsonl")
    found = [json.loads(line) for line in text.splitlines()]
    return [e for e in found if e["event"] == name] if name else found


def run_log(fx, nn="1"):
    path = fx.path(".git", "rail", "cache", "work", nn)
    if not os.path.exists(path):
        return []
    with open(path) as f:
        return f.read().splitlines()


def rail_in_worker(*args):
    """A rail command the stand-in worker runs, as a worker would from its Bash tool."""
    return " ".join([sys.executable, RAIL, *args, "--json"])


class Work(RailTest):
    def test_a_run_does_the_brief_and_records_a_worked_event(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        told = p.rail("next")
        self.assertEqual(told["reason"]["code"], "IMPLEMENT")
        p.queue_work({"write": {"src/calc.py": FIXED}, "session": "s-1",
                      "result": {"total_cost_usd": 0.42, "num_turns": 7, "result": "Fixed add.",
                                 "usage": {"input_tokens": 120, "output_tokens": 30, "cache_read_input_tokens": 5000,
                                           "cache_creation_input_tokens": 800}}})
        done = p.rail("work", "1")
        self.assertEqual(events(p, name="worked")[0]["tokens"],
                         {"in": 120, "out": 30, "cache_read": 5000, "cache_write": 800})
        self.assertEqual((done["reason"]["code"], done["owner"], done["action"]["kind"], done["action"]["command"]),
                         ("WORKED", "agent", "script", "rail advance 1"))
        self.assertEqual(done["reply"], "Fixed add.")
        self.assertEqual(done["steps"][-1]["step"], "worker")
        ran = p.work_log()[0]
        self.assertEqual(ran["cwd"], p.worktree("1"))
        self.assertTrue(ran["brief"].startswith(told["action"]["brief"]))  # the brief next gives, word for word
        self.assertTrue(ran["brief"].rstrip().endswith(
            "reply in one line. Don't run `rail advance`: the runner runs it after you exit."))
        self.assertEqual(ran["env"], {"RAIL_TICKET": "1", "RAIL_MODEL": "claude-sonnet-5-5", "RAIL_EFFORT": "medium",
                                      "RAIL_SESSION": "", "ANTHROPIC_MODEL": "claude-sonnet-5-5", "RAIL_WORKER": "1"})
        worked = events(p, name="worked")
        self.assertEqual(len(worked), 1)
        e = worked[0]
        self.assertEqual((e["code"], e["model"], e["effort"], e["cost_usd"], e["turns"], e["session"], e["end"],
                          e["resumed"]), ("IMPLEMENT", "claude-sonnet-5-5", "medium", 0.42, 7, "s-1", "done", False))
        self.assertIn("minutes", e)
        self.assertEqual(done["worked"]["session"], "s-1")
        shipped = p.rail("advance", "1")  # the runner's next move ships what the worker left
        self.assertNotEqual(shipped["state"], "implementing", shipped)

    def test_the_squash_commit_names_the_agent_and_each_model_that_answered(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        # The first run's models come from the stream, once each in the order they answered; the second run's stream
        # names none, so the model the engine asked for stands in.
        p.queue_work({"write": {"src/calc.py": "def add(a, b):\n    return a\n"}, "served": ["model-a", "model-b", "model-a"]})
        p.rail("work", "1")
        self.assertEqual(events(p, name="worked")[0]["served"], ["model-a", "model-b"])
        self.assertEqual(events(p, name="worked")[0]["agent"], "python3")  # the program [worker] command runs
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(failed["reason"]["code"], "STEP_FAILED", failed)
        p.queue_work({"write": {"src/calc.py": FIXED}, "served": []})
        p.rail("work", "1")
        asked = p.work_log()[-1]["env"]["RAIL_MODEL"]
        self.assertNotIn("served", events(p, name="worked")[-1])
        p.rail("advance", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        body = p.git("log", "-1", "--format=%b", "main")
        self.assertIn(f"Review: reviewer\nAssisted-by: python3:model-a\nAssisted-by: python3:model-b\n"
                      f"Assisted-by: python3:{asked}", body)

    def test_it_runs_only_for_a_tickets_agent_work(self):
        p = self.fixture(config=APPROVE + WORK.replace("timeout_secs = 60", 'setup = "exit 1"\ntimeout_secs = 60'))
        p.add(ticket())
        failed = p.rail("next", expect=3)
        self.assertEqual(failed["reason"]["code"], "SETUP_FAILED")
        again = p.rail("work", "1")
        self.assertEqual((again["reason"]["code"], again["action"]["brief"]),
                         ("SETUP_FAILED", p.rail("next")["action"]["brief"]))  # untouched
        p.add(ticket(title="Person work", tier="PERSON", scope=("api/**",)))
        self.assertEqual(p.rail("work", "2")["reason"]["code"], "APPROVE_CONTRACT")
        self.assertEqual(p.work_log(), [])  # no worker started
        self.assertEqual(p.rail("work", expect=2)["reason"]["message"], "which ticket? Run rail work NN")

    def test_a_contract_is_written_from_the_projects_root_on_the_contract_model(self):
        p = self.fixture(config=WORK)
        request = os.path.join(self.tmp, "request.md")
        with open(request, "w") as f:
            f.write("Make add add.\n")
        p.rail("intake", "--external-id", "jira#1", "--title", "Fix add", "--brief", request)
        self.assertEqual(p.rail("work", "1")["reason"]["code"], "WORKED")
        ran = p.work_log()[0]
        self.assertEqual((ran["cwd"], ran["env"]["RAIL_MODEL"], ran["env"]["RAIL_EFFORT"]),
                         (p.root, "claude-opus-5-5", "high"))
        self.assertIn("isn't complete", ran["brief"])
        self.assertEqual(events(p, ref="1-jira-1-fix-add", name="worked")[0]["code"], "TICKET_LINT")

    def test_a_command_the_worker_runs_acts_for_the_session_that_ran_rail_work(self):
        # The worker's CLI is a session of its own, with an id of its own. The claim is the runner's, and the worker
        # works on it: an amend it makes is answered as the runner's own would be, not as another session's ticket.
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        p.queue_work({"write": {".rail/tickets/1.md": ticket(scope=("src/**", "api/**"))},
                      "run": ["CLAUDE_CODE_SESSION_ID=worker-session "
                              + rail_in_worker("amend", "1", shlex.quote("the handler changes too"))]})
        p.rail("work", "1")
        ran = p.work_log()[0]["ran"][0]
        self.assertEqual(ran["code"], 0, ran["output"])
        self.assertEqual(json.loads(ran["output"])["reason"]["code"], "IMPLEMENT")
        self.assertEqual(len(events(p, name="amended")), 1)
        self.assertEqual(events(p, name="claimed")[-1]["session"], "session-a")  # and the claim stays the runner's

    def test_inside_a_run_the_engines_moves_refuse(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        p.queue_work({"write": {"src/calc.py": FIXED},
                      "run": [rail_in_worker(verb, "1") for verb in ("advance", "next", "work", "save")]
                      + [rail_in_worker("status")]})
        p.rail("work", "1")
        ran = p.work_log()[0]["ran"]
        for refused in ran[:4]:
            answer = json.loads(refused["output"])
            self.assertEqual((refused["code"], answer["reason"]["code"]), (2, "WORKER_RUN"), refused["command"])
            self.assertIn("is the runner's to run after you exit", answer["reason"]["message"])
        self.assertEqual(ran[4]["code"], 0)  # the other verbs work
        self.assertEqual(events(p, name="shipped"), [])  # nothing shipped inside the run
        # The worker's own save hooks do nothing: the claim and its saves are the runner's.
        before = events(p)
        hook = subprocess.run([p.path(".rail", "bin", "rail"), "hook", "stop"], cwd=p.worktree("1"), text=True,
                              input=json.dumps({"session_id": "worker-session", "cwd": p.worktree("1")}),
                              capture_output=True, env=dict(os.environ, RAIL_WORKER="1", CLAUDE_CODE_REMOTE="true",
                                                            CLAUDE_CODE_SESSION_ID="session-a"))
        self.assertEqual((hook.returncode, hook.stdout), (0, ""))
        self.assertEqual(events(p), before)

    def test_a_run_longer_than_stale_minutes_keeps_its_claim(self):
        a, b = self.remote_pair(config=WORK + "\n[claim]\nsave_minutes = 0\n")  # 0: save at every chance
        a.add(ticket())
        a.rail("next")
        # The ticket's journal says nothing happened for two hours: another session would take it over now.
        tree = a.worktree("1")
        journal = os.path.join(tree, ".rail", "journal", "1-events.jsonl")
        with open(journal) as f:
            old = [dict(json.loads(line), at="2020-01-01T00:00:00Z") for line in f]
        with open(journal, "w") as f:
            f.write("".join(json.dumps(e) + "\n" for e in old))
        a.git("commit", "--quiet", "-am", "1: two hours ago", cwd=tree)
        a.git("push", "--quiet", "origin", "1-fix-add", cwd=tree)
        b.git("fetch", "--quiet")
        self.assertEqual(b.rail("status", session="session-b")["tickets"][0]["note"],
                         "left by an ended session: rail next resumes it")
        a.queue_work({"write": {"src/calc.py": FIXED}, "sleep": 8})
        worker = threading.Thread(target=lambda: a.rail("work", "1"))
        worker.start()
        bare = os.path.join(self.tmp, "remote.git")
        for _ in range(100):  # until the run has saved once
            text = subprocess.run(["git", "--git-dir", bare, "show", "1-fix-add:.rail/journal/1-events.jsonl"],
                                  capture_output=True, text=True).stdout
            if '"via":"work"' in text:
                break
            time.sleep(0.1)
        other = b.rail("next", session="session-b")
        self.assertNotEqual(other["ticket"], "1", other)  # the ticket is left alone
        self.assertIn("1", [h["ticket"] for h in other["held"]])
        worker.join()
        a.git("fetch", "--quiet")
        saves = [e for e in events(a, ref="origin/1-fix-add", name="saved") if e["via"] == "work"]
        self.assertTrue(saves)
        claims = events(a, ref="origin/1-fix-add", name="claimed")
        self.assertEqual(claims[-1]["session"], "session-a")
        self.assertEqual(a.git("show", "origin/1-fix-add:src/calc.py"), FIXED)  # the save pushed the work too

    def test_a_run_past_timeout_minutes_is_ended_and_recorded(self):
        # timeout_minutes is whole minutes in the config: the engine is called here with a few seconds instead.
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        p.queue_work({"sleep": 60, "detach": 40})
        script = "\n".join([
            "import argparse, json, sys",
            f"sys.path.insert(0, {p.path('.rail', 'engine')!r})",
            "from rail import cli",
            "from rail.project import Project",
            f"project = Project({p.root!r})",
            'project.config["worker"]["timeout_minutes"] = 0.03',
            'print(json.dumps(cli.cmd_work(project, argparse.Namespace(ticket="1"))))'])
        env = dict(os.environ, CLAUDE_CODE_SESSION_ID="session-a", CLAUDE_CODE_REMOTE="true", RAIL_FAKE_WORKER=p.root + ".worker.json",
                   RAIL_FAKE_WORKER_LOG=p.root + ".worker.log")
        env.pop("RAIL_TICKET", None)
        began = time.monotonic()
        done = subprocess.run([sys.executable, "-c", script], cwd=p.root, env=env, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr)
        self.assertLess(time.monotonic() - began, 30)
        worked = events(p, name="worked")[-1]
        self.assertEqual(worked["end"], "timeout")
        self.assertNotIn("cost_usd", worked)
        self.assertEqual(json.loads(done.stdout)["steps"][-1]["result"], "fail")

    def test_after_a_failed_ship_the_workers_brief_has_the_failures_output(self):
        p = self.fixture(config=WORK)
        check = ("python3 -c \"import sys; sys.path.insert(0, 'src'); import calc;"
                 " assert calc.add(2, 3) == 5, 'known-' + 'failure-line-7'\"")  # the line is only in its output
        p.add(ticket(check=check))
        p.rail("next")
        p.queue_work({}, {})
        p.rail("work", "1")  # the worker changes nothing
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(failed["reason"]["code"], "STEP_FAILED")
        self.assertIn("known-failure-line-7", failed["action"]["brief"])
        self.assertIn("known-failure-line-7", p.rail("next")["action"]["brief"])
        p.rail("work", "1")
        brief = p.work_log()[-1]["brief"]
        self.assertIn("The last ship of ticket 1 failed at 'checks'", brief)
        self.assertIn("known-failure-line-7", brief)  # what advance's answer showed, though the journal keeps less
        self.assertNotIn("known-failure-line-7", p.git("show", "1-fix-add:.rail/journal/1-events.jsonl"))

    def test_a_save_steps_aside_while_the_worker_holds_the_index_lock(self):
        p = self.fixture(config=WORK + "\n[claim]\nsave_minutes = 0\n")  # 0: save at every chance
        p.add(ticket())
        p.rail("next")
        hold = ('L=$(git rev-parse --path-format=absolute --git-path index.lock); touch "$L"; sleep 4;'
                ' rm -f "$L"')
        p.queue_work({"write": {"src/calc.py": FIXED}, "run": [hold]})
        p.rail("work", "1")
        self.assertEqual([e for e in events(p, name="saved") if e["via"] == "work"], [])  # every tick skipped
        self.assertIn("src/calc.py", p.git("status", "--porcelain", cwd=p.worktree("1")))  # left for the ship

    def test_the_same_worker_goes_on_while_the_rung_stays_and_its_run_ended_done(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        p.queue_work({"session": "s-1"}, {"result": {"subtype": "error_max_budget_usd", "is_error": True}},
                     {"session": "s-3"}, {"resume_fails": True}, {})
        p.rail("work", "1")
        second = p.rail("work", "1", expect=3)  # the budget ended it: a failed step
        self.assertEqual(second["worked"]["end"], "budget")
        p.rail("work", "1")
        p.rail("work", "1")
        sessions = [run["env"]["RAIL_SESSION"] for run in p.work_log()]
        # The second run resumes the first; the third starts fresh after the budget end; the fourth resumes the third,
        # the resume fails as on a new machine, and it runs once more fresh.
        self.assertEqual(sessions[:4], ["", "s-1", "", "s-3"])
        self.assertEqual(sessions[4], "")
        worked = events(p, name="worked")
        self.assertEqual([e["resumed"] for e in worked], [False, True, False, False])
        self.assertEqual([e.get("resume_failed", False) for e in worked], [False, False, False, True])
        self.assertEqual([e["end"] for e in worked], ["done", "budget", "done", "done"])

    def test_a_run_that_goes_on_in_a_session_records_its_own_share_of_the_sessions_cost(self):
        # claude -p --resume reports the whole session's cost and tokens so far, not the run's.
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")

        def said(usd, out):
            return {"total_cost_usd": usd, "usage": {"input_tokens": 10, "output_tokens": out,
                                                    "cache_read_input_tokens": out * 100,
                                                    "cache_creation_input_tokens": 0}}
        p.queue_work({"session": "s-1", "result": said(0.4, 40)}, {"result": said(0.7, 70)}, {"result": said(1.0, 95)})
        for _ in range(3):
            p.rail("work", "1")
        worked = events(p, name="worked")
        self.assertEqual([e["resumed"] for e in worked], [False, True, True])
        self.assertEqual([e["cost_usd"] for e in worked], [0.4, 0.3, 0.3])
        self.assertEqual([e["tokens"]["out"] for e in worked], [40, 30, 25])
        self.assertEqual([e["tokens"]["cache_read"] for e in worked], [4000, 3000, 2500])

    def test_a_command_with_no_json_gives_an_event_with_no_cost(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        p.queue_work({"raw": "I fixed it."})
        done = p.rail("work", "1")
        worked = events(p, name="worked")[0]
        self.assertEqual(worked["end"], "done")
        for key in ("cost_usd", "turns", "session"):
            self.assertNotIn(key, worked)
        self.assertEqual(done["reply"], "I fixed it.")

    def test_a_stream_with_tool_calls_gives_a_run_log_and_counts(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        calls = [
            ["Bash", {"command": "FOO=1 uv run pytest -x"}, "failed", "Exit code 1\nE   assert 1 == 5"],
            ["Bash", {"command": "cd app && pytest"}, "ok", "1 passed"],
            ["Bash", {"command": "pytest -k add"}, "failed", "Exit code 1"],  # after a pass: no relearning
            ["Bash", {"command": "make test"}, "failed", "Exit code 127\n(eval):1: command not found: make"],
            ["Bash", {"command": "git push --force origin main"}, "denied", "Rail guard: force pushes are denied"],
            ["Bash", {"command": "TOKEN=sk-secret-123 curl https://example.com"}, "ok", ""],
            *[["Read", {"file_path": "src/calc.py"}, "ok", "def add"] for _ in range(3)],
            ["Grep", {"pattern": "x" * 300}, "ok", ""],
            *[["Glob", {"pattern": f"src/{n}/*.py"}, "ok", ""] for n in range(600)],
        ]
        p.queue_work({"calls": calls}, {"calls": calls[:2]})
        p.rail("work", "1")
        worked = events(p, name="worked")[0]
        self.assertEqual(worked["counts"], {"failed": 1, "not_found": 1, "denied": 1, "reread": 1})
        self.assertEqual(worked["keys"], {"failed": ["pytest"], "not_found": ["make"],
                                          "denied": ["git: Rail guard: force pushes are denied"],
                                          "reread": ["src/calc.py"]})
        log = run_log(p)
        self.assertEqual(len(log), 501)  # its header, then 500 lines of a run's 609 calls
        self.assertTrue(log[0].startswith("# ") and "IMPLEMENT" in log[0])
        self.assertEqual(log[1], "Bash failed: FOO=1 uv run pytest -x")
        self.assertEqual(log[5], "Bash denied: git push --force origin main")
        self.assertEqual(len(log[10]), 200)  # the Grep's long pattern, cut
        p.rail("work", "1")
        log = run_log(p)
        self.assertEqual((len(log), sum(line.startswith("# ") for line in log)), (504, 2))  # the second run appends
        found = subprocess.run("git grep -I sk-secret-123 $(git rev-list --all) -- . || true", shell=True, cwd=p.root,
                               capture_output=True, text=True).stdout
        self.assertEqual(found, "")  # the log is never committed

    def test_a_run_that_ends_inside_a_rebase_writes_its_event_once_the_rebase_ends(self):
        a, b = self.remote_pair(config=WORK)
        a.add(ticket())
        a.rail("next")
        tree = a.worktree("1")
        a.write("src/calc.py", FIXED, base=tree)
        a.git("commit", "--quiet", "-am", "1: mine", cwd=tree)
        b.git("pull", "--quiet")
        b.write("src/calc.py", "def add(a, b):\n    return b + a  # theirs\n")
        b.git("commit", "--quiet", "-am", "theirs")
        b.git("push", "--quiet", "origin", "main")
        a.git("fetch", "--quiet")
        subprocess.run(["git", "rebase", "origin/main"], cwd=tree, capture_output=True, text=True)
        self.assertEqual(a.rail("next")["reason"]["code"], "REBASING")
        tip = a.git("rev-parse", "1-fix-add")
        a.queue_work({"calls": [["Bash", {"command": "make"}, "failed", "Exit code 127"]]})  # it doesn't finish the rebase
        done = a.rail("work", "1")
        self.assertEqual(done["worked"]["code"], "REBASING")
        self.assertIn("git rebase --continue", a.work_log()[0]["brief"])
        self.assertEqual(a.git("rev-parse", "1-fix-add"), tip)  # nothing was written to the branch
        self.assertEqual(events(a, name="worked"), [])
        self.assertEqual(len(run_log(a)), 2)  # the log is there already
        self.assertEqual(a.rail("advance", "1")["reason"]["code"], "REBASING")  # still held back
        self.assertEqual(events(a, name="worked"), [])
        a.write("src/calc.py", FIXED, base=tree)
        a.git("add", "src/calc.py", cwd=tree)
        subprocess.run(["git", "-c", "core.editor=true", "rebase", "--continue"], cwd=tree, check=True,
                       capture_output=True)
        a.rail("advance", "1")
        worked = events(a, name="worked")
        self.assertEqual(len(worked), 1)
        self.assertEqual((worked[0]["code"], worked[0]["counts"]["not_found"], worked[0]["keys"]["not_found"]),
                         ("REBASING", 1, ["make"]))
        self.assertFalse(os.path.exists(a.path(".git", "rail", "cache", "worked", "1")))  # written, so gone


class Sweep(RailTest):
    def test_a_due_sweeps_task_runs_through_rail_work_on_the_contract_model(self):
        # A script that drives Rail with next, work and advance only, as an unattended runner would.
        p = self.fixture(config=WORK + "\n[sweep]\nevery = 2\n")
        parked = {"severity": "parked", "file": "src/calc.py", "claim": "calc has no subtract, and callers negate add."}
        for nn, title, scope, check, path, text in (
                ("1", "Fix add", ("src/**",), None, "src/calc.py", FIXED),
                ("2", "Add a status code", ("api/**",), "grep -q 201 api/handlers.py", "api/handlers.py",
                 "def handle():\n    return 201\n")):
            p.add(ticket(title=title, scope=scope, **({"check": check} if check else {})))
            p.rail("next")
            p.queue_work({"write": {path: text}})
            p.rail("work", nn)
            if nn == "1":
                p.queue_reviews({"summary": "Read it.", "findings": [parked]})
            p.rail("advance", nn)
            self.assertEqual(p.rail("advance", nn)["state"], "merged")
        offer = p.rail("next")
        self.assertEqual((offer["reason"]["code"], offer["action"]["command"]), ("SWEEP", "rail sweep"))
        swept = p.rail(*offer["action"]["command"].split()[1:])
        self.assertEqual((swept["ticket"], swept["reason"]["code"], swept["action"]["model"], swept["action"]["effort"]),
                         ("3", "SWEEP_TICKETS", "claude-opus-5-5", "high"))
        filed = os.path.join(self.tmp, "subtract.md")
        p.queue_work({"write": {filed: ticket(title="Add subtract", check="grep -q sub src/calc.py")},
                      "run": [rail_in_worker("add", filed)]})
        done = p.rail("work", "3")
        self.assertEqual((done["reason"]["code"], done["action"]["command"]), ("WORKED", "rail advance 3"))
        ran = p.work_log()[-1]
        self.assertEqual((ran["cwd"], ran["env"]["RAIL_MODEL"], ran["env"]["RAIL_EFFORT"]),
                         (p.worktree("3"), "claude-opus-5-5", "high"))
        self.assertIn("read .rail/journal/3-summary.md", ran["brief"])
        self.assertEqual(ran["ran"][0]["code"], 0, ran["ran"][0]["output"])  # the worker filed its ticket
        branch = next(t["branch"] for t in p.rail("status")["tickets"] if t["ticket"] == "3")
        worked = events(p, ref=branch, name="worked", nn="3")
        self.assertEqual((worked[0]["code"], worked[0]["model"], worked[0]["effort"]),
                         ("SWEEP_TICKETS", "claude-opus-5-5", "high"))
        p.rail("advance", "3")
        self.assertEqual(p.rail("advance", "3")["state"], "merged")
        self.assertIn("Sweep: since", p.git("log", "-1", "--format=%b", "main"))
        self.assertEqual([t["title"] for t in p.rail("status")["tickets"]][-1], "Add subtract")

    def test_a_dead_end_in_three_tickets_worker_runs_gives_the_sweep_a_task(self):
        p = self.fixture(config=WORK + "\n[sweep]\nevery = 3\n")
        lost = [["Bash", {"command": "uv run pytest -x"}, "failed", "Exit code 1\nno tests ran"],
                ["Bash", {"command": "make test"}, "failed", "Exit code 127\ncommand not found: make"]]
        for nn, scope, path in (("1", "src/**", "src/calc.py"), ("2", "src/**", "src/calc.py"), ("3", "src/**", "src/calc.py")):
            text = FIXED + f"# {nn}\n"
            p.add(ticket(title=f"Fix add {nn}", scope=(scope,), check=f"grep -q '# {nn}' {path}"))
            p.rail("next")
            # Only the first two runs miss make: twice is no pattern.
            p.queue_work({"write": {path: text}, "calls": lost if nn != "3" else lost[:1]})
            p.rail("work", nn)
            p.rail("advance", nn)
            self.assertEqual(p.rail("advance", nn)["state"], "merged")
        self.assertEqual(p.rail("next")["reason"]["code"], "SWEEP")
        swept = p.rail("sweep")
        self.assertEqual(swept["reason"]["code"], "SWEEP_TICKETS")  # every change was reviewed, and still there is a task
        self.assertIn("Open one ticket for each pattern in the worker runs", swept["action"]["brief"])
        # The sweep's pass read the area and found nothing: the pattern alone is the task.
        self.assertEqual(swept["steps"][-1]["detail"], "run 1: 0 blocking, 0 findings")
        with open(os.path.join(p.worktree("4"), ".rail", "journal", "4-summary.md")) as f:
            summary = f.read()
        self.assertIn("## Patterns in the worker runs\n- `pytest` failed before it first passed, in 3 tickets (1, 2, 3)",
                      summary)
        self.assertNotIn("make", summary)


class AfterDropped(RailTest):
    """Ticket 2 comes after ticket 1, and ticket 1 is dropped: on AUTO the decision is the contract writer's, and a
    script that drives Rail with next, work and advance goes through it."""

    def chain(self, p=None):
        p = p or self.fixture(config=WORK)
        p.add(ticket(title="Add a status code", scope=("api/**",), check="grep -q 201 api/handlers.py"))
        p.add(ticket(front=('after = ["1"]',)))
        p.rail("drop", "1", "--reason", "not needed")
        task = p.rail("next")
        self.assertEqual((task["ticket"], task["reason"]["code"]), ("2", "AFTER_DROPPED"))
        return p

    def test_the_worker_keeps_the_ticket_and_the_chain_goes_on_to_merge(self):
        p = self.chain()
        written = os.path.join(self.tmp, "2.md")
        p.queue_work({"write": {written: ticket()}, "run": [rail_in_worker("amend", "2", shlex.quote("add stands alone"),
                                                                            "--file", written)]})
        done = p.rail("work", "2")
        self.assertEqual((done["reason"]["code"], done["action"]["command"]), ("WORKED", "rail advance 2"))
        ran = p.work_log()[-1]
        self.assertEqual((ran["cwd"], ran["env"]["RAIL_MODEL"], ran["env"]["RAIL_EFFORT"]),
                         (p.root, "claude-opus-5-5", "high"))
        self.assertIn("rail amend 2", ran["brief"])
        self.assertEqual(ran["ran"][0]["code"], 0, ran["ran"][0]["output"])
        worked = events(p, ref="2-fix-add", name="worked", nn="2")
        self.assertEqual((worked[0]["code"], worked[0]["model"]), ("AFTER_DROPPED", "claude-opus-5-5"))
        after = p.rail("advance", "2")
        self.assertNotEqual(after["reason"]["code"], "AFTER_DROPPED")
        told = p.rail("next")
        self.assertEqual(told["reason"]["code"], "IMPLEMENT")
        p.queue_work({"write": {"src/calc.py": FIXED}})
        p.rail("work", "2")
        p.rail("advance", "2")
        self.assertEqual(p.rail("advance", "2")["state"], "merged")

    def test_the_worker_drops_the_ticket_and_the_chain_ends(self):
        p = self.chain()
        p.queue_work({"run": [rail_in_worker("drop", "2", "--reason", shlex.quote("it only made sense with the status code"))]})
        done = p.rail("work", "2")
        self.assertEqual(done["reason"]["code"], "WORKED")
        self.assertEqual(p.work_log()[-1]["ran"][0]["code"], 0, p.work_log()[-1]["ran"][0]["output"])
        # The ticket's journal went with its branch, and the drop mark keeps what the run cost.
        self.assertEqual(p.git("for-each-ref", "--format=%(refname)", "refs/heads/2-*"), "")
        with open(p.path(".git", "rail", "ids", "2.dropped")) as f:
            self.assertEqual(json.load(f)["dropped"]["cost_usd"], 0.25)
        after = p.rail("advance", "2")
        self.assertEqual(after["state"], "dropped")
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")

    def test_with_a_remote_the_runs_cost_goes_into_the_mark_on_the_counter_branch(self):
        p = self.chain(self.remote_pair(config=WORK)[0])
        p.queue_work({"run": [rail_in_worker("drop", "2", "--reason", shlex.quote("it only made sense with the status code"))]})
        self.assertEqual(p.rail("work", "2")["reason"]["code"], "WORKED")
        # The remote branch stays: a cloud session's git access can't delete one, and GitHub deletes it.
        self.assertEqual(p.git("for-each-ref", "--format=%(refname)", "refs/heads/2-*"), "")
        p.git("fetch", "--quiet", "origin", "+refs/heads/rail/ids:refs/remotes/origin/rail/ids")
        log = p.git("log", "--format=%s%x1f%b%x1e", "origin/rail/ids").split("\x1e")
        newest = next(body for subject, _, body in (e.strip().partition("\x1f") for e in log) if subject == "rail drop 2")
        self.assertEqual(json.loads(newest)["dropped"]["cost_usd"], 0.25)
        self.assertEqual(p.rail("stats")["stats"]["drops"]["cost_usd"], 0.25)


def budget(**caps):
    return WORK + "".join(f"{key} = {value}\n" for key, value in caps.items())


BROKEN = {"write": {"src/calc.py": "def add(a, b):\n    return a * b\n"}, "result": {"total_cost_usd": 1.5}}


class Budget(RailTest):
    def test_a_ticket_over_ticket_usd_waits_for_a_person_and_accept_starts_the_count_again(self):
        p = self.fixture(config=budget(ticket_usd=1))
        p.add(ticket())
        p.rail("next")
        p.queue_work(BROKEN)
        self.assertEqual(p.rail("work", "1")["reason"]["code"], "WORKED")
        waiting = p.rail("next", "--ticket", "1", expect=None)
        self.assertEqual((waiting["owner"], waiting["reason"]["code"], waiting["action"]["kind"]),
                         ("person", "BUDGET", "person_wait"))
        self.assertIn("Ticket 1 has spent $1.50 since a person last acted, over [worker] ticket_usd ($1): worker"
                      " claude-sonnet-5-5 $1.50.", waiting["action"]["brief"])
        self.assertEqual(p.rail("work", "1", expect=None)["reason"]["code"], "BUDGET")  # and no worker starts
        self.assertEqual(len(p.work_log()), 1)
        p.rail("accept", "1")
        continued = events(p, name="continued")
        self.assertEqual([(e["via"], e["wait"]) for e in continued], [("accept", "BUDGET")])
        self.assertEqual(p.rail("next")["reason"]["code"], "IMPLEMENT")  # the count starts again

    def test_a_ticket_with_no_contract_yet_stops_too(self):
        p = self.fixture(config=budget(ticket_usd=1))
        request = os.path.join(self.tmp, "request.md")
        with open(request, "w") as f:
            f.write("add(2, 3) gives -1.\n")
        p.rail("intake", "--external-id", "PROJ-7", "--title", "Fix add", "--brief", request)
        self.assertEqual(p.rail("next")["reason"]["code"], "TICKET_LINT")
        p.queue_work({"result": {"total_cost_usd": 1.5}})  # it spent the money and wrote no contract
        p.rail("work", "1")
        waiting = p.rail("next", "--ticket", "1", expect=None)
        self.assertEqual((waiting["state"], waiting["reason"]["code"]), ("new", "BUDGET"))
        p.rail("accept", "1")
        after = p.rail("next", "--ticket", "1")
        self.assertEqual((after["state"], after["reason"]["code"]), ("new", "TICKET_LINT"))  # it approved no contract

    def test_going_on_past_the_budget_is_no_approval_of_the_merge(self):
        p = self.fixture(config=budget(ticket_usd=0.005))
        p.add(ticket(tier="PERSON"))
        p.rail("accept", "1")
        p.rail("next")
        p.fix_calc("1")
        p.queue_reviews({"summary": "Clean.", "findings": []})
        stopped = p.rail("advance", "1", expect=None)  # the review: $0.01
        self.assertEqual(stopped["reason"]["code"], "BUDGET")
        self.assertIn("review $0.01", stopped["action"]["brief"])
        self.assertEqual(p.rail("accept", "1", expect=None)["reason"]["code"], "MERGE_BY_PERSON")
        p.rail("accept", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")

    def test_rail_go_continues_a_budget_wait(self):
        a, b, github = self.github_pair(config=budget(ticket_usd=1))
        a.add(ticket())
        a.rail("next")
        a.queue_work(BROKEN)
        a.rail("work", "1")
        self.assertEqual(a.rail("next", "--ticket", "1", expect=None)["reason"]["code"], "BUDGET")
        self.assertIn("rail:needs-you", github.pr(1)["labels"])
        github.label(1, "rail:go")
        self.assertEqual(a.rail("next")["reason"]["code"], "IMPLEMENT")
        self.assertEqual([(e["via"], e["wait"]) for e in events(a, name="continued")], [("label", "BUDGET")])

    def test_over_daily_usd_next_rests_and_work_refuses_until_the_runs_are_a_day_old(self):
        p = self.fixture(config=budget(daily_usd=1))
        p.add(ticket())
        p.rail("next")
        p.queue_work(BROKEN, BROKEN)
        p.rail("work", "1")
        rest = p.rail("next")
        self.assertEqual((rest["owner"], rest["reason"]["code"], rest["action"]["kind"], rest["spent_usd"]),
                         ("none", "BUDGET_DAY", "rest", 1.5))
        self.assertIn("The runs of the last 24 hours reported $1.50, over [worker] daily_usd ($1). No ticket changed.",
                      rest["action"]["brief"])
        self.assertTrue(86000 < rest["wait_secs"] <= 86401)
        self.assertEqual(p.rail("next", "--ticket", "1")["reason"]["code"], "BUDGET_DAY")
        self.assertEqual(p.rail("work", "1")["reason"]["code"], "BUDGET_DAY")
        self.assertEqual(len(p.work_log()), 1)
        self.assertEqual(p.rail("status")["tickets"][0]["state"], "implementing")

    def test_a_dropped_tickets_cost_stays_in_its_drop_mark_and_in_the_days_sum(self):
        from test_stuck import mark
        a, b, github = self.github_pair(config=budget(daily_usd=1))
        a.add(ticket())
        a.rail("next")
        a.queue_work(BROKEN)
        a.rail("work", "1")
        a.rail("drop", "1", "--reason", "not needed")
        note = mark(a)["dropped"]
        self.assertEqual((note["by"], note["cost_usd"]), ("agent", 1.5))
        b.rail("status")  # a clone that never had the ticket's branch: the mark is all it has
        self.assertEqual(b.rail("next")["reason"]["code"], "BUDGET_DAY")


WRONG = "def add(a, b):\n    return a * b\n"


class Mend(RailTest):
    """After the worker stops, rail work runs the ship's checks and the same worker goes on with what failed."""

    def claimed(self, config=MEND, **kw):
        p = self.fixture(config=config, **kw)
        p.add(ticket())
        p.rail("next")
        return p

    def test_a_failed_check_goes_back_to_the_same_worker_and_is_no_attempt(self):
        p = self.claimed()
        p.queue_work({"write": {"src/calc.py": WRONG}, "session": "s-1"}, {"write": {"src/calc.py": FIXED}})
        done = p.rail("work", "1")  # exit 0: the last run of the checks passed
        self.assertEqual((done["reason"]["code"], done["action"]["command"]), ("WORKED", "rail advance 1"))
        self.assertEqual([(s["step"], s["result"]) for s in done["steps"][-3:]],
                         [("worker", "pass"), ("worker", "pass"), ("precheck", "pass")])
        self.assertEqual(done["steps"][-1]["detail"], "after 1 more run of the worker, checks failed first")
        first, second = p.work_log()
        self.assertEqual((first["env"]["RAIL_SESSION"], second["env"]["RAIL_SESSION"]), ("", "s-1"))
        self.assertTrue(second["brief"].startswith(
            "You stopped, and the checks a ship runs were run on your work as it stands. 'checks' failed.\n$ python3"))
        self.assertIn("AssertionError", second["brief"])  # the failure's output
        self.assertIn("Nothing was recorded and this is no attempt. Mend it in the worktree of ticket 1.",
                      second["brief"])
        self.assertTrue(second["brief"].rstrip().endswith("the runner runs it after you exit."))
        worked = events(p, name="worked")
        self.assertEqual([(e["code"], e.get("checked"), e.get("mends"), e["resumed"]) for e in worked],
                         [("IMPLEMENT", "checks", None, False), ("IMPLEMENT", "pass", "checks", True)])
        # Which check failed is on the event too: the step's name says only its family.
        self.assertTrue(worked[0]["checked_detail"].endswith("assert calc.add(2, 3) == 5\": exit 1"), worked[0])
        self.assertNotIn("checked_detail", worked[1])
        self.assertEqual(events(p, name="step"), [])  # nothing a ship counts: no attempt
        shipped = p.rail("advance", "1")
        self.assertNotEqual(shipped["state"], "implementing", shipped)
        self.assertEqual(events(p, name="worked")[0]["model"], "claude-sonnet-5-5")

    def test_the_fix_step_runs_before_the_checks_and_the_worker_is_told_which_files_it_changed(self):
        fix = """for f in {files}; do sed "s/[[:space:]]*$//" "$f" > "$f.t" && mv "$f.t" "$f"; done"""
        p = self.claimed(config=MEND + f"\n[[projects]]\nname = \"sums\"\npaths = [\"src/**\"]\nfix = '{fix}'\n")
        spaced = WRONG.replace(":\n", ":   \n", 1)
        self.assertNotEqual(spaced, WRONG)
        p.queue_work({"write": {"src/calc.py": spaced}, "session": "s-1"}, {"write": {"src/calc.py": FIXED}})
        done = p.rail("work", "1")
        self.assertEqual(done["steps"][-1]["detail"], "after 1 more run of the worker, checks failed first")
        _, second = p.work_log()
        self.assertIn("'checks' failed.", second["brief"])
        self.assertIn("\nRail's fix step ran the formatter and the safe fixes on the files you changed, and committed"
                      " what they changed: src/calc.py. Read a file again before you edit it.", second["brief"])
        # Its commit may be pushed by a save before the ship, so it starts no CI run.
        subjects = p.git("log", "--format=%s", "main..1-fix-add").splitlines()
        self.assertIn("1: formatter and safe fixes [skip ci]", subjects)
        self.assertEqual(events(p, name="step"), [])
        self.assertNotEqual(p.rail("advance", "1")["state"], "implementing")

    def test_the_rounds_end_at_mend_rounds_and_the_ship_is_what_counts_the_attempt(self):
        p = self.claimed(config=MEND + "mend_rounds = 1\n")
        p.queue_work({"write": {"src/calc.py": WRONG}}, {}, {})
        left = p.rail("work", "1", expect=3)
        self.assertEqual(len(p.work_log()), 2)  # one run, and one more
        self.assertEqual((left["steps"][-1]["step"], left["steps"][-1]["result"], left["steps"][-1]["detail"]),
                         ("precheck", "fail", "checks fails, after 1 more run of the worker"))
        self.assertEqual(left["action"]["command"], "rail advance 1")
        self.assertEqual([e.get("checked") for e in events(p, name="worked")], ["checks", "checks"])
        self.assertEqual(events(p, name="step"), [])
        failed = p.rail("advance", "1", expect=3)
        self.assertEqual(failed["reason"]["code"], "STEP_FAILED")
        self.assertEqual([(e["step"], e["result"]) for e in events(p, name="step") if e["result"] == "fail"],
                         [("checks", "fail")])

    def test_a_change_outside_scope_goes_back_too_and_nothing_is_committed_until_it_is_undone(self):
        p = self.claimed()
        p.queue_work({"write": {"src/calc.py": FIXED, "notes.txt": "a note\n"}}, {"run": ["rm notes.txt"]})
        done = p.rail("work", "1")
        self.assertIn("'scope' failed.\nThese changes are outside scope_paths (src/**):\nnotes.txt", p.work_log()[1]["brief"])
        self.assertEqual(done["steps"][-1]["detail"], "after 1 more run of the worker, scope failed first")
        self.assertNotEqual(p.rail("advance", "1")["state"], "implementing")

    def test_a_sensors_finding_goes_back_to_the_worker(self):
        from test_sensors import FIND, LEGACY, SENSOR
        p = self.claimed(config=MEND + SENSOR, files={
            ".rail/sensors/find.py": FIND, ".rail/sensors/words.txt": "FIXME\n", "src/calc.py": LEGACY})
        fixed = LEGACY.replace("return a - b", "return a + b")
        p.queue_work({"write": {"src/calc.py": fixed.replace("def add", "# FIXME: later\ndef add")}},
                     {"write": {"src/calc.py": fixed}})
        done = p.rail("work", "1")
        brief = p.work_log()[1]["brief"]
        self.assertIn("'sensors' failed.", brief)
        self.assertIn("src/calc.py:1", brief)
        self.assertIn("Say it another way.", brief)  # the sensor's own fix line
        self.assertEqual(done["steps"][-1]["detail"], "after 1 more run of the worker, sensors failed first")
        self.assertEqual(events(p, name="step"), [])

    def test_a_check_the_machine_cannot_start_is_not_the_workers_to_mend(self):
        p = self.fixture(config=MEND)
        p.add(ticket(check="no-such-program-of-rails-tests --version"))
        p.rail("next")
        p.queue_work({"write": {"src/calc.py": FIXED}})
        left = p.rail("work", "1", expect=3)
        self.assertEqual(len(p.work_log()), 1)
        self.assertEqual(left["steps"][-1]["detail"],
                         "checks fails, not the worker's to mend: the machine could not start it")

    def test_a_verify_that_fails_on_the_base_too_is_not_the_workers_to_mend(self):
        # What breaks verify is outside the repository, so it fails in the ticket's worktree and on the base alike.
        p = self.claimed(config=MEND.replace("python3 -m py_compile src/calc.py", "test -z \\\"$RAIL_TEST_BROKEN\\\""))
        p.queue_work({"write": {"src/calc.py": FIXED}})
        left = p.rail("work", "1", expect=3, env_extra={"RAIL_TEST_BROKEN": "1"})
        self.assertEqual(len(p.work_log()), 1)
        self.assertIn("not the worker's to mend: it fails on the base branch too", left["steps"][-1]["detail"])

    def test_a_ticket_over_its_budget_gets_no_further_run(self):
        p = self.claimed(config=MEND + "ticket_usd = 1\n")
        p.queue_work({"write": {"src/calc.py": WRONG}, "result": {"total_cost_usd": 1.5}}, {})
        p.rail("work", "1", expect=3)
        self.assertEqual(len(p.work_log()), 1)
        self.assertEqual(p.rail("work", "1")["reason"]["code"], "BUDGET")

    def test_the_runs_share_one_wall_clock(self):
        # Under a minute is left of timeout_minutes after the first run and the checks: no further run starts.
        p = self.claimed(config=MEND + "timeout_minutes = 1\n")
        p.queue_work({"write": {"src/calc.py": WRONG}, "sleep": 2}, {})
        p.rail("work", "1", expect=3)
        self.assertEqual(len(p.work_log()), 1)

    def test_work_that_no_ship_comes_after_is_not_checked(self):
        p = self.fixture(config=MEND)
        p.add(ticket(body="\n## Assumptions\n- ASSUMED: add takes two numbers\n"))
        told = p.rail("next")
        self.assertEqual(told["reason"]["code"], "VERIFY_ASSUMPTIONS")
        done = p.rail("work", "1")
        self.assertEqual(done["steps"][-1]["step"], "worker")
        self.assertNotIn("checked", events(p, name="worked")[0])

    def test_stats_say_how_often_the_checks_failed_after_a_run(self):
        p = self.claimed()
        p.queue_work({"write": {"src/calc.py": WRONG}}, {"write": {"src/calc.py": FIXED}})
        p.rail("work", "1")
        p.queue_reviews({"summary": "Clean.", "findings": []})
        p.rail("advance", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        answer = p.rail("stats")
        w = answer["stats"]["worker"]["runs"]["claude-sonnet-5-5:medium"]
        self.assertEqual((w["runs"], w["checked"], w["check_failed"], w["mending"]), (2, 2, 1, 1))
        self.assertIn("Runs after which rail work ran the ship's checks: 2. One failed after 1 of them, and 1 runs went"
                      " on with what failed.", answer["text"])


class WorkerStats(RailTest):
    def test_stats_count_worker_runs_by_rung_and_how_they_ended(self):
        p = self.fixture(config=WORK)
        p.add(ticket())
        p.rail("next")
        p.queue_work({"write": {"src/calc.py": "def add(a, b):\n    return a * b\n"},
                      "result": {"subtype": "error_max_turns", "is_error": True, "total_cost_usd": 0.5}},
                     {"write": {"src/calc.py": FIXED}, "result": {"total_cost_usd": 0.25}})
        p.rail("work", "1", expect=None)
        p.rail("advance", "1", expect=3)
        p.rail("work", "1", expect=None)
        p.queue_reviews({"summary": "Clean.", "findings": []})
        p.rail("advance", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        answer = p.rail("stats")
        runs = answer["stats"]["worker"]["runs"]  # the failed ship moved the second run one rung up
        self.assertEqual({rung: (w["runs"], w["cost_usd"], w["turns"], w["budget"], w["timeout"]) for rung, w in runs.items()},
                         {"claude-sonnet-5-5:medium": (1, 0.5, 1, 0, 0), "claude-sonnet-5-5:high": (1, 0.25, 0, 0, 0)})
        auto = answer["stats"]["outcomes"]["tiers"]["AUTO"]
        self.assertEqual((auto["worker_usd"], auto["review_usd"], auto["cost_per_ticket"]), (0.75, 0.01, 0.76))
        self.assertIn("WORKER", answer["text"])
        self.assertRegex(answer["text"], r"claude-sonnet-5-5:medium +1 +\$0\.50 +0m +1 +0 +0 +0 +0\n")
