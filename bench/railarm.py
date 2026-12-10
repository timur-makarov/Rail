"""The Rail arm: each part filed as a ticket and taken through Rail's loop until it is merged or given up.

Rail is installed once per chain, before the first part, from a pinned commit of this checkout (`git archive`, so
work in progress in the checkout does not leak in), with `rail init` and no agent; then .rail/config.toml gets the
arm's worker command and ladder. Every rail command runs in the chain's sandbox, so every seat Rail starts (worker,
contract writer, reviewer, triage, refuter, security, consult) runs there too, with the chain's home.

A part: the driver commits the specification on main, files the ticket with `rail add`, then repeats `rail work NN`
and `rail advance NN`, answering a person's wait (approve a contract or an amend, merge a PERSON ticket) with
`rail accept NN` and counting it, until the ticket is merged, dropped or waits on something no stand-in answers. A
ticket the loop split or a size split filed is driven too, in number order.

One more act of a person has a stand-in, once per ticket and counted like the others: a review that ended twice
with no verdict is continued (`rail accept NN`, which is all the wait asks for). A ticket that waits because
verify fails on main (RED_BASE) needs no person: `rail next` files the ticket that fixes main, and the driver
runs it once in a part and drives that ticket first.

A part whose ticket is not merged leaves main as it was. Its work is still to do, so the next part's ticket asks
for its specification too (`owed`), as a team would file it again; the part's record lists the parts it carried."""

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib

from . import tomlw, usage
from .common import FRAMEWORK, BenchError, commit_all, git, read_json, write

CONTRACT_CODES = ("TICKET_LINT", "SWEEP_TICKETS", "AFTER_DROPPED", "STUCK_CONTRACT", "STUCK_SPLIT")
PERSON_WAITS = ("MERGE_BY_PERSON", "APPROVE_CONTRACT", "APPROVE_AMEND")
GO_ON = ("STEP_FAILED", "ANSWER_FINDINGS", "DIAGNOSE", "STUCK_CONTRACT", "STUCK_SPLIT", "TICKET_LINT",
         "AFTER_DROPPED")
MAX_ROUNDS = 8
# In Rail's answers and journal a bare 429 may be a duration: only the words count.
RAIL_LIMIT = re.compile(r"rate[ _-]?limit|usage limit|hit your limit|limit reached|overloaded|API Error: [45]29",
                        re.I)
RAIL_MINUTES = 180   # one rail command, wall clock


def source(layout, rev="HEAD"):
    """Rail at commit `rev` of this checkout, unpacked once under the results. Returns (folder, commit)."""
    commit = git(["rev-parse", rev], FRAMEWORK).strip()
    folder = os.path.join(layout.results, "rail", commit)
    if not os.path.exists(folder):
        # Two chains may start at once: each unpacks into a folder of its own, and the first rename wins.
        os.makedirs(os.path.dirname(folder), exist_ok=True)
        tmp = tempfile.mkdtemp(prefix=commit[:12] + ".unpacking-", dir=os.path.dirname(folder))
        archive = subprocess.run(["git", "archive", "--format=tar", commit], cwd=FRAMEWORK, capture_output=True,
                                 check=True)
        subprocess.run(["tar", "-x", "-C", tmp], input=archive.stdout, check=True)
        try:
            os.rename(tmp, folder)
        except OSError:
            if not os.path.isdir(folder):
                raise
            shutil.rmtree(tmp, ignore_errors=True)  # another chain unpacked the same commit first
    return folder, commit


def install(chain):
    """rail init in the chain's repository, the arm's settings, one commit."""
    folder, commit = source(chain.layout, os.environ.get("BENCH_RAIL_REV", "HEAD"))
    env = dict(os.environ, CLAUDE_CODE_REMOTE="true")
    for key in ("RAIL_TICKET", "RAIL_WORKER", "GITHUB_ACTIONS"):
        env.pop(key, None)
    done = subprocess.run([sys.executable, os.path.join(folder, "bin", "rail"), "init", "--json"], cwd=chain.repo,
                          env=env, capture_output=True, text=True)
    try:
        ok = json.loads(done.stdout).get("ok")
    except ValueError:
        ok = False
    if done.returncode != 0 or not ok:
        raise BenchError(f"rail init failed: {done.stdout[-1500:]}{done.stderr[-1500:]}")
    path = os.path.join(chain.repo, ".rail", "config.toml")
    with open(path, "rb") as f:
        config = tomllib.load(f)
    worker = config.setdefault("worker", {})
    worker["command"] = chain.arm.command()
    ladder = chain.arm.ladder()
    if ladder:
        worker["ladder"] = ladder
        # a ticket the reviewer raises to a person would otherwise move to the seed's person ladder
        worker["person_ladder"] = ladder[1:]
    if chain.arm.fake:
        for table in ("review", "consult"):
            config.setdefault(table, {})["command"] = f"python3 /mnt/bench/fake_agent.py --{table}"
        worker.pop("contract", None)
    chain.arm.switch_off(config)
    write(path, tomlw.dumps(config))
    # .rail/SOURCE names the folder Rail was installed from, which is under the results: the agent gets the commit.
    write(os.path.join(chain.repo, ".rail", "SOURCE"), f'url = ""\ncommit = "{commit}"\n')
    write(os.path.join(chain.dir, "rail.json"), json.dumps({"commit": commit, "folder": folder}) + "\n")
    commit_all(chain.repo, "Install Rail")
    provision(chain.repo, commit)


TOOLS_ROOT = "/opt/rail-bench"
ENSURE = ("import os, sys; sys.path.insert(0, os.path.join('.rail', 'engine')); from rail import toolbox;"
          " from rail.project import Project; done, failed = toolbox.ensure(Project(os.getcwd()), None, 1800);"
          " print('installed', done); print('failed', failed); sys.exit(1 if failed else 0)")


def tools_dir(commit):
    """Where the tools Rail's commands name are installed for a pinned Rail, on the machine, outside the results: the
    sandbox shows /opt as it is, and the tools' own scripts name their folder by its absolute path."""
    return os.path.join(TOOLS_ROOT, f"tools-{commit[:12]}")


def provision(repo, commit):
    """Install, with the machine's network, every tool the project's Rail commands name, once per pinned Rail: inside
    the sandbox the tools' sources (a forge among them) are out of reach. A lock keeps parallel chains to one install."""
    import fcntl
    os.makedirs(TOOLS_ROOT, exist_ok=True)
    with open(os.path.join(TOOLS_ROOT, f".lock-{commit[:12]}"), "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        env = dict(os.environ, RAIL_TOOLS_DIR=tools_dir(commit))
        done = subprocess.run([sys.executable, "-c", ENSURE], cwd=repo, env=env, capture_output=True, text=True)
        if done.returncode != 0:
            raise BenchError(f"Rail's tools could not be installed: {done.stdout[-1500:]}{done.stderr[-1500:]}")


def ticket_text(problem, n, owed=()):
    """Part n's ticket. `owed` is the parts before it whose tickets did not merge: the ticket asks for them too."""
    e = problem.entry
    late = ", ".join(f"`specs/checkpoint_{k}.md`" for k in owed)
    if n == 1:
        why = f"The repository holds no tool yet. `specs/checkpoint_1.md` specifies the command-line tool `{e}.py`."
    else:
        why = (f"The specification has grown: `specs/checkpoint_{n}.md` says what `{e}.py` must do from now on. The"
               f" earlier parts in `specs/` still hold wherever the new part does not change them.")
    one = len(owed) == 1
    if owed:
        why += (f" The ticket for {late} did not merge, so `{e}.py` does not do what {'it says' if one else 'they say'}"
                " yet: this ticket builds that too.")
    contract = (f"`{e}.py` at the repository's root, run as `python {e}.py ...`, behaves as `specs/checkpoint_{n}.md`"
                " specifies" + (f", as {late} {'specifies' if one else 'specify'}" if owed else "")
                + ("" if n == 1 else ", and as the earlier parts specify where "
                   f"{'these do' if owed else 'this part does'} not change them")
                + ". The tests under `tests/` cover the behaviour "
                + ("these parts specify." if owed else "this part specifies."))
    scope = [f"{e}.py", "lib/**", "tests/**", "pyproject.toml", "uv.lock", "ARCHITECTURE.md", "requirements.txt"]
    return (f'+++\ntitle = "{e}: part {n} of the specification"\ntier = "AUTO"\nscope_paths = {json.dumps(scope)}\n'
            f"+++\n\n## Why\n{why}\n\n## Done Contract\n{contract}\n- Check: `uv run pytest -q`\n")


def owed(chain, n):
    """The parts directly before part n whose tickets did not merge, lowest first. A part that merged carried what
    was owed before it, so the search stops there."""
    left = []
    for k in range(n - 1, 0, -1):
        record = read_json(chain.part_path(k, ".agent"))
        if not record or record.get("merged", True):
            break
        left.insert(0, k)
    return left


class Rail:
    def __init__(self, chain, sandbox, n):
        self.chain, self.sandbox, self.n = chain, sandbox, n
        self.log = os.path.join(chain.logs(n), "rail.jsonl")
        commit = json.load(open(os.path.join(chain.dir, "rail.json")))["commit"]
        self.env = dict(chain.env(), CLAUDE_CODE_REMOTE="true", RAIL_TOOLS_DIR=tools_dir(commit),
                        CLAUDE_CODE_SESSION_ID=f"bench-{chain.problem.name}-{chain.arm.label}-{chain.run}")

    def __call__(self, *args):
        began = time.time()
        code, out = self.sandbox.run(["python3", ".rail/bin/rail", *args, "--json"], self.chain.binds(),
                                     "/mnt/work/repo", env=self.env, timeout=RAIL_MINUTES * 60)
        try:
            answer = json.loads(out[out.index("{"):]) if "{" in out else {}
        except ValueError:
            answer = {}
        if not answer:
            answer = {"error": out[-3000:], "reason": {"code": "NO_JSON"}}
        self.keep_journals()
        with open(self.log, "a") as f:
            f.write(json.dumps({"args": list(args), "exit": code, "seconds": round(time.time() - began, 1),
                                "code": (answer.get("reason") or {}).get("code"), "state": answer.get("state"),
                                "owner": answer.get("owner"), "answer": answer if code != 0 else None}) + "\n")
        return answer


    def keep_journals(self):
        """Copy each ticket branch's journal into the part's logs, the longest seen: a dropped ticket's branch goes, and
        its journal with it (the drop mark keeps one record), so the costs of its seats are read from the copy."""
        repo = self.chain.repo
        for ref in git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], repo).split():
            m = re.match(r"(\d+)-", ref)
            if not m:
                continue
            text = git(["show", f"{ref}:.rail/journal/{m.group(1)}-events.jsonl"], repo, check=False)
            path = os.path.join(self.chain.logs(self.n), f"journal-{m.group(1)}.jsonl")
            old = open(path).read() if os.path.exists(path) else ""
            if len(text) > len(old):
                write(path, text)


def code_of(answer):
    return (answer.get("reason") or {}).get("code")


def drive(rail, nn):
    """Work one ticket until it is merged, dropped, or waits on what no stand-in answers."""
    rounds, person, last, continued = 0, 0, {}, False
    while rounds < MAX_ROUNDS:
        rounds += 1
        rail("work", nn)
        last = rail("advance", nn)
        for _ in range(40):
            code = code_of(last)
            if last.get("owner") == "person" and code in PERSON_WAITS:
                person += 1
                rail("accept", nn)
            elif last.get("owner") == "person" and code == "STUCK_REVIEW" and not continued:
                continued = True  # once: a review that ends with no verdict again is the part's outcome
                person += 1
                rail("accept", nn)
            elif not (last.get("owner") == "agent" and last.get("state") not in ("new", "implementing", "merged", None)
                      and code not in GO_ON):
                break  # nothing for advance to do: a ticket whose contract was just written is claimed by the next work
            last = rail("advance", nn)
        if last.get("state") in ("merged", "dropped") or last.get("owner") == "person":
            break
        if code_of(last) in ("WAITING_AFTER", "RED_BASE"):
            break  # a ticket that waits for another has nothing to do until that one merged
    return rounds, person, last


def tickets(repo):
    """The ticket numbers that have a branch, or a journal on main."""
    found = set()
    for ref in git(["for-each-ref", "--format=%(refname:short)", "refs/heads"], repo).split():
        m = re.match(r"(\d+)-", ref)
        if m:
            found.add(int(m.group(1)))
    for path in git(["ls-tree", "--name-only", "main", ".rail/journal/"], repo, check=False).split():
        m = re.match(r".*/(\d+)-events\.jsonl$", path)
        if m:
            found.add(int(m.group(1)))
    return found


def merged(repo, nn):
    return any(e.get("event") == "merged" for e in events(repo, nn)) or bool(
        git(["log", "--oneline", "--grep", f"^{nn}: ", "main"], repo, check=False).strip())


def events(repo, nn, kept=None):
    """A ticket's journal: the longest of main's, its branch's, and the copy in `kept` (a part's logs folder)."""
    found = []
    if kept and os.path.exists(os.path.join(kept, f"journal-{nn}.jsonl")):
        with open(os.path.join(kept, f"journal-{nn}.jsonl")) as f:
            found = [json.loads(x) for x in f if x.strip().startswith("{")]
    refs = ["main", *git(["for-each-ref", "--format=%(refname:short)", f"refs/heads/{nn}-*"], repo).split()]
    for ref in refs:
        text = git(["show", f"{ref}:.rail/journal/{nn}-events.jsonl"], repo, check=False)
        lines = [json.loads(x) for x in text.splitlines() if x.strip().startswith("{")]
        if len(lines) > len(found):
            found = lines
    return found


def seat_of(event):
    if event.get("event") == "worked":
        return "contract" if event.get("code") in CONTRACT_CODES else "worker"
    if event.get("event") == "consulted":
        return "consult"  # its `step` is the step it was asked about
    return event.get("step") or event.get("event")


def costs(repo, numbers, home, since, kept=None):
    """Dollars per seat from the journals of `numbers`; tokens per seat where the journal records them, and the
    tokens of every session file the part's runs wrote."""
    seats = {}
    journal_tokens = True
    for nn in numbers:
        for e in events(repo, str(nn), kept):
            if e.get("event") not in ("worked", "step", "consulted"):
                continue
            if not (e.get("cost_usd") or e.get("event") == "worked"):
                continue
            s = seats.setdefault(seat_of(e), {"runs": 0, "usd": 0.0, "tokens": usage.zero()})
            s["runs"] += 1
            s["usd"] = round(s["usd"] + float(e.get("cost_usd") or 0), 4)
            t = usage.journal_tokens(e)
            if t is None:
                journal_tokens = False
                s["runs_without_tokens"] = s.get("runs_without_tokens", 0) + 1
            else:
                s["tokens"] = usage.add(s["tokens"], t)
    sessions = usage.sessions_usage(home, since)
    total = round(sum(s["usd"] for s in seats.values()), 4)
    tokens = usage.zero()
    for s in seats.values():
        tokens = usage.add(tokens, s["tokens"])
    return {"seats": seats, "usd": total,
            "tokens": tokens if journal_tokens and seats else sessions["tokens"],
            "tokens_from": "journal" if journal_tokens and seats else "session files",
            "session_tokens": sessions}


def drive_all(drive_one, first, still_open, most=8, fix_base=None):
    """Drive a part's ticket and every ticket filed while it was worked, lowest id first: (the ids driven, rounds,
    person acts, the last answer). A stuck diagnosis may split the ticket (it is dropped, a ticket is filed for each
    part), or the worker took the size split (it merged a first part and filed the rest): the part is done only when
    those are merged too. A ticket that waits for one no drive has reached yet (a later split filed it) is driven
    again once the others were: at most twice more. A ticket that waits because verify fails on main (RED_BASE) is
    driven again after the fix ticket that `fix_base()` has Rail file, once in a part.
    `still_open()` is the part's tickets that are not merged."""
    driven, todo, again, rounds, person, last, fixed = [], [first], {}, 0, 0, {}, False
    while todo and (todo[0] in driven or len(driven) < most):
        k = todo.pop(0)
        if k not in driven:
            driven.append(k)
        r, p, last = drive_one(k)
        rounds, person = rounds + r, person + p
        if code_of(last) == "RED_BASE" and fix_base and not fixed:
            fixed = True
            fix_base()
            fresh = sorted(x for x in still_open() if x not in driven)
            todo = fresh + [x for x in todo if x in driven and x != k] + [k]
            continue
        fresh = sorted(x for x in still_open() if x not in driven)
        if last.get("state") in ("merged", "dropped"):
            todo = fresh + [x for x in todo if x in driven]
        elif code_of(last) == "WAITING_AFTER" and (fresh or todo) and again.get(k, 0) < 2:
            again[k] = again.get(k, 0) + 1
            todo = fresh + [x for x in todo if x in driven and x != k] + [k]
        else:
            break
    return driven, rounds, person, last


def drop_left_open(chain, sandbox, n):
    """Drop every ticket an earlier part left open (not merged, waiting on what no stand-in answers): Rail refuses to
    claim a new ticket while an open one changes the same paths, and the next part goes on from main as it is. Rail's
    answers and the journals go to logs/part-N-drops/, so they count toward no part's cost."""
    left = sorted(k for k in tickets(chain.repo) if not merged(chain.repo, k))
    if not left:
        return []
    rail = Rail(chain, sandbox, f"{n}-drops")
    for k in left:
        answer = rail("drop", str(k), "--reason", "the bench gave this part up; the next part goes on from main")
        if (answer.get("state") or "") != "dropped":
            raise BenchError(f"rail drop {k} did not drop the ticket: {json.dumps(answer)[:1500]}")
    git(["checkout", "--quiet", "main"], chain.repo, check=False)
    return left


def part(chain, n, sandbox):
    dropped = drop_left_open(chain, sandbox, n)
    rail = Rail(chain, sandbox, n)
    since = time.time()
    carried = owed(chain, n)
    path = os.path.join(chain.home, "tickets", f"part-{n}.md")
    write(path, ticket_text(chain.problem, n, carried))
    write(os.path.join(chain.logs(n), "ticket.md"), ticket_text(chain.problem, n, carried))
    before = tickets(chain.repo)
    added = rail("add", f"/mnt/home/tickets/part-{n}.md")
    if code_of(added) != "CLAIM":
        raise BenchError(f"rail add did not file the ticket: {json.dumps(added)[:1500]}")
    new = sorted(tickets(chain.repo) - before)
    nn = str(added.get("ticket") or (new[0] if new else ""))
    if not nn:
        raise BenchError("rail add filed a ticket the driver cannot find")
    driven, rounds, person, last = drive_all(
        lambda k: drive(rail, str(k)), int(nn),
        lambda: {k for k in tickets(chain.repo) - before if not merged(chain.repo, k)},
        fix_base=lambda: rail("next"))  # with main red, `rail next` files the ticket that fixes it
    all_merged = all(merged(chain.repo, k) or any(e.get("event") == "dropped" and "split" in json.dumps(e)
                                                    for e in events(chain.repo, str(k))) for k in driven)
    git(["checkout", "--quiet", "main"], chain.repo, check=False)
    numbers = sorted((tickets(chain.repo) | kept_tickets(chain.logs(n))) - before)
    cost = costs(chain.repo, numbers, chain.home, since, chain.logs(n))
    record = {"ticket": nn, "tickets": driven, "dropped_before": dropped, "owed": carried, "rounds": rounds,
              "person_acts": person,
              "state": last.get("state"),
              "last_code": code_of(last), "merged": bool(merged(chain.repo, int(nn)) and all_merged), **cost}
    record["not_run"] = None if record["merged"] else limit_reason(rail.log, chain.repo, driven, chain.logs(n))
    return record


def kept_tickets(folder):
    return {int(m.group(1)) for name in os.listdir(folder) for m in [re.match(r"journal-(\d+)\.jsonl$", name)] if m}


def limit_reason(log, repo, numbers, kept=None):
    """Whether a ticket that did not merge ended on a limit of the machine, from Rail's answers and the journal."""
    texts = []
    try:
        with open(log) as f:
            texts += [line for line in f]
    except OSError:
        pass
    for nn in numbers:
        texts += [json.dumps(e) for e in events(repo, str(nn), kept) if e.get("event") in ("worked", "step", "dropped")]
    for text in texts[-60:]:
        for regex in (usage.SIGN_IN, RAIL_LIMIT):
            m = regex.search(text)
            if m:
                return f"limit ({m.group(0)})"
    return None
