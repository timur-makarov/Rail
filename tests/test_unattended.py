"""What keeps a backlog moving and tells a person about waits: intake, the red base and the sweep."""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG, Fixture, RailTest, ticket


def read(path):
    with open(path) as f:
        return f.read()


class Intake(RailTest):
    def test_issues_labelled_rail_become_tickets_once_and_a_drop_releases_the_issue(self):
        a, b, github = self.github_pair()
        github.update(lambda s: s["issues"].append({"number": 12, "title": "Add can't add", "body": "add(2, 3) gives -1.",
                                                    "labels": ["rail"], "state": "open"}))
        taken = a.rail("intake", "github")
        self.assertEqual(taken["created"], ["1"])
        self.assertEqual(a.rail("intake", "github")["skipped"], ["github#12"])
        stub = a.rail("next")
        self.assertEqual(stub["reason"]["code"], "TICKET_LINT")
        self.assertIn("rail amend 1 --file", stub["action"]["brief"])
        self.assertIn("1-github-12-add-can-t-add", a.git("branch", "--list", "1-*"))

        written = os.path.join(self.tmp, "1.md")
        with open(written, "w") as f:
            f.write(ticket(title="Add can't add", front=('external_id = "github#12"',),
                           body="\n## Request\nadd(2, 3) gives -1.\n"))
        a.rail("amend", "1", "--file", written)
        claimed = a.rail("next")
        self.assertEqual((claimed["ticket"], claimed["state"]), ("1", "implementing"))
        a.fix_calc("1")
        a.rail("advance", "1")
        self.assertIn("Closes #12", github.pr(1)["body"])

    def test_two_sessions_that_take_an_issue_in_at_once_make_one_ticket(self):
        # The ID is taken before the ticket's branch is pushed. In that gap a second session sees no ticket for the
        # issue: the counter branch must refuse it, or every run a label starts makes its own copy.
        a, b, github = self.github_pair()
        github.update(lambda s: s["issues"].append({"number": 12, "title": "Add can't add", "body": "add(2, 3) gives -1.",
                                                    "labels": ["rail"], "state": "open"}))
        self.assertEqual(a.rail("intake", "github")["created"], ["1"])
        bare = github.read()["bare"]
        subprocess.run(["git", "--git-dir", bare, "update-ref", "-d", "refs/heads/1-github-12-add-can-t-add"], check=True)
        again = b.rail("intake", "github")  # b sees the counter, and no branch yet
        self.assertEqual((again["created"], again["skipped"]), ([], ["github#12"]))
        self.assertEqual(b.git("ls-remote", "origin", "refs/heads/2-*"), "")

    def test_one_session_writes_a_contract_and_the_others_leave_it(self):
        a, b, github = self.github_pair()
        github.update(lambda s: s["issues"].append({"number": 12, "title": "Add can't add", "body": "add(2, 3) gives -1.",
                                                    "labels": ["rail"], "state": "open"}))
        first = a.rail("next")
        self.assertEqual((first["ticket"], first["reason"]["code"]), ("1", "TICKET_LINT"))
        self.assertEqual(a.rail("next")["reason"]["code"], "TICKET_LINT")  # its own: asked again, it gets it again
        other = b.rail("next", session="b")
        self.assertEqual(other["reason"]["code"], "NO_WORK", other)
        self.assertIn("- 1: Another session is writing the contract of ticket 1. Leave it", other["action"]["brief"])
        taken = b.rail("next", "--ticket", "1", session="b")  # asked for by number: taken over
        self.assertEqual(taken["reason"]["code"], "TICKET_LINT")
        self.assertEqual(a.rail("next")["reason"]["code"], "NO_WORK")

    def test_a_ticket_narrowed_to_the_first_part_of_its_issue_leaves_the_issue_open(self):
        a, b, github = self.github_pair()
        github.update(lambda s: s["issues"].append({"number": 12, "title": "Add can't add", "body": "add(2, 3) gives -1.",
                                                    "labels": ["rail"], "state": "open"}))
        a.rail("intake", "github")
        a.rail("next")
        written = os.path.join(self.tmp, "1.md")
        with open(written, "w") as f:
            f.write(ticket(title="Add can't add", front=('external_id = "github#12"',),
                           body="\n## Request\nadd(2, 3) gives -1.\n\n## Split\nThis is part 1 of 2. Part 2: subtract.\n"))
        a.rail("amend", "1", "--file", written)
        a.rail("next")
        a.fix_calc("1")
        a.rail("advance", "1")
        self.assertIn("Part of #12", github.pr(1)["body"])
        self.assertNotIn("Closes #12", github.pr(1)["body"])

        a.rail("drop", "1", "--reason", "a duplicate")
        issue = github.read()["issues"][0]
        self.assertNotIn("rail", issue["labels"])
        self.assertIn("Reason: a duplicate.", github.read()["comments"]["12"][0]["body"])
        self.assertIn("Label this issue `rail` again to retry", " ".join(github.read()["comments"]["12"][0]["body"].split()))

    def test_a_failed_deploy_names_the_ticket_that_caused_it(self):
        a, b, github = self.github_pair()
        a.add(ticket())
        a.rail("next")
        a.fix_calc("1")
        a.rail("advance", "1")
        github.ci("1-fix-add", "success")
        a.rail("advance", "1")
        a.git("fetch", "--quiet")
        sha = a.git("rev-parse", "origin/main").strip()
        github.update(lambda s: s["issues"].append({"number": 30, "title": "Smoke check failed on dev",
                                                    "body": f"Commit: {sha}\n\nGET /health returned 500.",
                                                    "labels": ["rail"], "state": "open"}))
        revert, nn = a.rail("intake", "github")["created"]  # the revert goes first (test_revert), then the fix
        text = a.git("show", f"{nn}-github-30-smoke-check-failed-on-dev:.rail/tickets/{nn}.md")
        self.assertIn('caused_by = "1"', text)
        self.assertIn(f'after = ["{revert}"]', text)

    def test_any_tracker_comes_in_with_an_external_id(self):
        p = self.fixture()
        brief = os.path.join(self.tmp, "brief.txt")
        with open(brief, "w") as f:
            f.write("Customers see negative totals.\n")
        taken = p.rail("intake", "--external-id", "PROJ-7", "--title", "Fix totals", "--brief", brief)
        self.assertEqual(taken["created"], ["1"])
        self.assertEqual(p.rail("intake", "--external-id", "PROJ-7", "--title", "Fix totals", "--brief", brief)["created"], [])
        self.assertIn("Customers see negative totals.", p.git("show", "1-proj-7-fix-totals:.rail/tickets/1.md"))


class RedBase(RailTest):
    def test_a_red_base_spends_no_budget_and_gets_one_fix_ticket(self):
        p = self.fixture(config=CONFIG.replace("python3 -m py_compile src/calc.py", "python3 -m compileall -q src"))
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        p.write("src/broken.py", "def broken(:\n")
        p.git("add", "src/broken.py")
        p.git("commit", "--quiet", "-m", "someone breaks main")
        failed = p.rail("advance", "1", expect=3)
        verify = [s for s in failed["steps"] if s["step"] == "verify"][0]
        self.assertEqual(verify["detail"], "red base")
        self.assertIn("verify fails on the base branch too", failed["action"]["brief"])
        journal = [json.loads(l) for l in p.git("show", "1-fix-add:.rail/journal/1-events.jsonl").splitlines()]
        (event,) = [e for e in journal if e.get("step") == "verify" and e.get("result") == "fail"]
        self.assertIs(event["counted"], False)
        # The ship went on after the red verify, and nothing else in it failed.
        self.assertEqual([e["step"] for e in journal if e.get("ship") == event["ship"] and e.get("result") == "fail"],
                         ["verify"])
        fix = p.rail("next")
        self.assertEqual((fix["ticket"], fix["reason"]["code"]), ("2", "TICKET_LINT"))
        self.assertIn("broken.py", p.git("show", "2-red-base-" + p.git("rev-parse", "main").strip()[:12]
                                         + "-make-verify-pass-on-main-again:.rail/tickets/2.md"))
        self.assertEqual(p.rail("next", "--ticket", "1")["reason"]["code"], "RED_BASE")

        # The fix ticket changes the paths ticket 1 holds, and is claimed all the same: ticket 1 waits for it, so
        # each waited for the other and nothing moved.
        written = os.path.join(self.tmp, "2.md")
        with open(written, "w") as f:
            f.write(ticket(title="Make verify pass on main again", check="python3 -m compileall -q src",
                           front=(f'external_id = "red-base#{p.git("rev-parse", "main").strip()[:12]}"',),
                           body="\n## Request\nverify fails on main.\n"))
        p.rail("amend", "2", "--file", written)
        claimed = p.rail("next")
        self.assertEqual((claimed["ticket"], claimed["state"]), ("2", "implementing"))
        p.git("rm", "--quiet", "src/broken.py", cwd=p.worktree("2"))
        self.assertEqual(p.rail("advance", "2")["state"], "merge-ready")
        self.assertEqual(p.rail("advance", "2")["state"], "merged")
        self.assertEqual(p.rail("advance", "1")["state"], "merge-ready")  # the base is green again: ticket 1 goes on
        self.assertEqual(p.rail("advance", "1")["state"], "merged")


class Sweep(RailTest):
    def test_a_merge_commit_counts_once_and_setup_commits_inside_it_are_not_swept(self):
        # A setup pull request merged with a merge commit: its own commits are not swept. What counts is what
        # landed on the base branch.
        p = Fixture(os.path.join(self.tmp, "merged-setup"), init=False)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "start")
        p.git("checkout", "--quiet", "-b", "setup-rail")
        p.rail("init")
        p.write(".rail/config.toml", CONFIG + "\n[sweep]\nafter = 2\n")
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "Set the project up for Rail")
        for n in (1, 2, 3):
            p.write("notes.md", f"setup follow-up {n}\n")
            p.git("add", "-A")
            p.git("commit", "--quiet", "-m", f"Setup follow-up {n}")
        p.git("checkout", "--quiet", "main")
        p.git("merge", "--quiet", "--no-ff", "-m", "Merge pull request #3 from setup-rail", "setup-rail")
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")

        # A person's own merge commit afterwards is one unreviewed change, however many commits it holds.
        p.git("checkout", "--quiet", "-b", "hotfix")
        for n in (1, 2, 3):
            p.write("notes.md", f"hotfix {n}\n")
            p.git("add", "-A")
            p.git("commit", "--quiet", "-m", f"Hotfix {n}")
        p.git("checkout", "--quiet", "main")
        p.git("merge", "--quiet", "--no-ff", "-m", "Merge the hotfix", "hotfix")
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")
        p.write("notes.md", "one more\n")
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "A second change by hand")
        offer = p.rail("next")
        self.assertEqual((offer["reason"]["code"], offer["unreviewed"]), ("SWEEP", 2))
        p.queue_reviews({"summary": "Swept.", "findings": []})
        p.rail("sweep")
        self.assertIn("hotfix 3", p.briefs()[-1]["brief"])  # the merge's whole change is in the sweep's brief

    def test_a_change_the_reviewer_checked_is_not_swept(self):
        p = self.fixture(config=CONFIG + "\n[sweep]\nafter = 1\n")
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        p.rail("advance", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        self.assertIn("Review: reviewer", p.git("log", "-1", "--format=%b", "main"))
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")  # [sweep] every (20) is far off

    def test_after_enough_unreviewed_work_a_sweep_turns_findings_into_tickets(self):
        # Both tickets change only paths in skip_paths, so they merge with no reviewer: the sweep reads them afterwards.
        skip = CONFIG.replace("[review]", '[review]\nskip_paths = ["src/**", "api/**"]')
        p = self.fixture(config=skip + "\n[sweep]\nafter = 2\n")
        for title, scope, check, path, text in (
                ("Fix add", ("src/**",), None, None, None),
                ("Add a status code", ("api/**",), "grep -q 201 api/handlers.py", "api/handlers.py",
                 "def handle():\n    return 201\n")):
            nn = p.add(ticket(title=title, scope=scope, **({"check": check} if check else {})))["ticket"]
            p.rail("next")
            if path:
                p.write(path, text, base=p.worktree(nn))
            else:
                p.fix_calc(nn)
            p.rail("advance", nn)
            p.rail("advance", nn)
        offer = p.rail("next")
        self.assertEqual((offer["reason"]["code"], offer["action"]["command"], offer["unreviewed"]), ("SWEEP", "rail sweep", 2))

        dup = {"severity": "advisory", "file": "src/calc.py", "claim": "add and handle both lack tests.",
               "check": "a test per public function"}
        p.queue_reviews({"summary": "Swept two unreviewed tickets.", "findings": [dup]})
        swept = p.rail("sweep")
        self.assertEqual((swept["ticket"], swept["reason"]["code"]), ("3", "SWEEP_TICKETS"))
        summary = read(os.path.join(p.worktree("3"), ".rail", "journal", "3-summary.md"))
        self.assertIn("2 commits merged without a review", summary)
        self.assertIn("F1 (advisory) src/calc.py: add and handle both lack tests.", summary)
        self.assertIn("Sweep brief", p.briefs()[-1]["brief"])
        self.assertIn("return 201", p.briefs()[-1]["brief"])

        # The sweep's own ticket changes no product file, so it merges with no reviewer of its own.
        self.assertEqual(p.rail("advance", "3")["state"], "merge-ready")
        self.assertEqual(len(p.briefs()), 1)
        self.assertEqual(p.rail("advance", "3")["state"], "merged")
        body = p.git("log", "-1", "--format=%b", "main")
        self.assertIn("Sweep: since", body)
        self.assertIn("| review | not needed: no product file changed |", body)
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")

    def test_merged_tickets_make_a_sweep_due_and_its_pass_reads_the_areas_they_changed(self):
        # Every ticket is reviewed, as with the default config: only [sweep] every makes a sweep due. Each review saw
        # one change, so the sweep's pass reads the areas the tickets changed, as they are now.
        p = self.fixture(config=CONFIG + "\n[sweep]\nevery = 2\n")
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        parked = {"severity": "parked", "file": "src/calc.py", "claim": "calc has no subtract, and callers negate add."}
        checked = {"severity": "advisory", "file": "src/calc.py", "claim": "add has no test.",
                   "check": "a test per public function"}
        left = {"severity": "advisory", "file": "api/handlers.py", "claim": "handle has no docstring."}
        p.queue_reviews({"summary": "Read it.", "findings": [parked, checked]}, {"summary": "Read it.", "findings": [left]})
        p.rail("advance", "1")
        p.rail("answer", "1", "F2", "fixed", "Added a test.")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")
        p.add(ticket(title="Add a status code", scope=("api/**",), check="grep -q 201 api/handlers.py"))
        p.rail("next")
        p.write("api/handlers.py", "def handle():\n    return 201\n", base=p.worktree("2"))
        self.assertEqual(p.rail("advance", "2")["state"], "merge-ready")  # an open advisory finding holds nothing
        self.assertEqual(p.rail("advance", "2")["state"], "merged")

        offer = p.rail("next")
        self.assertEqual((offer["reason"]["code"], offer["unreviewed"], offer["merged"]), ("SWEEP", 0, 2))
        twice = {"severity": "advisory", "file": "api/handlers.py", "claim": "handle adds by hand what calc.add does."}
        p.queue_reviews({"summary": "Read both areas.", "findings": [twice]})
        swept = p.rail("sweep")
        self.assertEqual((swept["ticket"], swept["reason"]["code"]), ("3", "SWEEP_TICKETS"))
        self.assertEqual(len(p.briefs()), 3)  # the two tickets' reviews, and the sweep's pass
        self.assertNotIn("harvest", [s["step"] for s in swept["steps"]])
        brief = p.briefs()[-1]["brief"]
        self.assertIn("This run's job: sweep the areas below, which the tickets merged since the last sweep changed.", brief)
        self.assertIn("## Areas the merged tickets changed\nTickets merged since the last sweep: 1, 2.", brief)
        self.assertIn("| calc | src/** | the calculator | 1 |\n| api | api/** | public HTTP handlers | 2 |", brief)
        self.assertIn("Read the code of those areas as it is now, in this directory. Look for:\n- duplication across"
                      " tickets;", brief)
        self.assertNotIn("## The changes", brief)  # nothing merged without a review, so the brief holds no diff
        self.assertNotIn("return 201", brief)
        summary = read(os.path.join(p.worktree("3"), ".rail", "journal", "3-summary.md"))
        self.assertIn("2 tickets merged; 0 commits merged without a review", summary)
        self.assertIn("## Review\nRead: calc (tickets 1); api (tickets 2).\nRead both areas.\n", summary)
        self.assertIn("- F1 (advisory) api/handlers.py: handle adds by hand what calc.add does.", summary)
        self.assertIn("ticket 1 F1: calc has no subtract, and callers negate add.", summary)
        self.assertIn("ticket 2 F1 (advisory, left open): handle has no docstring.", summary)
        self.assertIn("- a test per public function (1/F2)", summary)
        self.assertEqual(p.rail("advance", "3")["state"], "merge-ready")
        self.assertEqual(p.rail("advance", "3")["state"], "merged")
        self.assertIn("Sweep: since", p.git("log", "-1", "--format=%b", "main"))
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")

    def test_a_sweep_names_a_file_a_reviewer_named_a_kind_on_that_no_kind_path_matches(self):
        p = self.fixture(config=CONFIG + "\n[sweep]\nevery = 1\n")
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        shape = {"kind": "data-shape", "file": "src/calc.py", "line": 2, "why": "It changes what add returns to callers."}
        clean = {"summary": "Read it.", "findings": []}
        p.queue_reviews(clean | {"kinds": [shape]}, clean, clean)
        self.assertEqual(p.rail("advance", "1")["reason"]["code"], "MERGE_BY_PERSON")
        p.rail("accept", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        swept = p.rail("sweep")
        self.assertEqual(swept["reason"]["code"], "SWEEP_TICKETS")  # something to file, so the agent gets the task
        summary = read(os.path.join(p.worktree("2"), ".rail", "journal", "2-summary.md"))
        self.assertIn("## Kind paths reviewers found\n- `data-shape`: a reviewer named this kind on `src/calc.py` (ticket 1),"
                      " and no path of that kind in `.rail/config.toml` matches the file", summary)

        # With the path under its kind, the next sweep has nothing to say about it.
        q = self.fixture("listed", config=CONFIG + '\n[sweep]\nevery = 1\n\n[kinds]\ndata-shape = ["src/**"]\n')
        q.add(ticket(tier="PERSON"))
        q.rail("next")
        q.fix_calc("1")
        q.queue_reviews(clean | {"kinds": [shape]}, clean, clean)
        q.rail("advance", "1")
        q.rail("accept", "1")
        self.assertEqual(q.rail("advance", "1")["state"], "merged")
        self.assertEqual(q.rail("sweep")["reason"]["code"], "SWEEP_EMPTY")

    def test_a_sweep_before_every_tickets_merged_reads_no_area(self):
        # A person runs it by hand after one reviewed ticket: [sweep] every (20) is far off, so no pass reads the
        # areas, and what the ticket left behind is still gathered.
        p = self.fixture()
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        parked = {"severity": "parked", "file": "src/calc.py", "claim": "calc has no subtract, and callers negate add."}
        p.queue_reviews({"summary": "Read it.", "findings": [parked]})
        p.rail("advance", "1")
        self.assertEqual(p.rail("advance", "1")["state"], "merged")
        swept = p.rail("sweep")
        self.assertEqual(swept["reason"]["code"], "SWEEP_TICKETS")
        self.assertEqual(len(p.briefs()), 1)  # the ticket's own review
        self.assertEqual(swept["steps"][-1]["detail"],
                         "no review run: 1 parked findings, 0 proposed checks, 0 patterns in the worker runs, 0 flaky checks")
        summary = read(os.path.join(p.worktree("2"), ".rail", "journal", "2-summary.md"))
        self.assertIn("## Review\n(no review run: nothing merged without a review, and the areas the merged tickets"
                      " changed are read once [sweep] every tickets merged)", summary)

        # With nothing left behind either, there is no task.
        q = self.fixture("quiet")
        q.add(ticket())
        q.rail("next")
        q.fix_calc("1")
        q.rail("advance", "1")
        q.rail("advance", "1")
        self.assertEqual(q.rail("sweep")["reason"]["code"], "SWEEP_EMPTY")
        self.assertEqual(len(q.briefs()), 1)

    def test_a_sweep_that_finds_nothing_merges_with_no_task(self):
        p = self.fixture(config=CONFIG + "\n[sweep]\nevery = 1\n")
        self.assertIn("Nothing merged since the last sweep", p.rail("sweep")["action"]["brief"])
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        p.rail("advance", "1")
        p.rail("advance", "1")
        self.assertEqual(p.rail("next")["reason"]["code"], "SWEEP")
        swept = p.rail("sweep")
        self.assertEqual((swept["reason"]["code"], swept["action"]["command"]), ("SWEEP_EMPTY", "rail advance 2"))
        self.assertEqual(len(p.briefs()), 2)  # the pass read the area ticket 1 changed and found nothing
        self.assertEqual([(s["step"], s.get("detail")) for s in swept["steps"]][-1], ("harvest", "nothing to file"))
        p.rail("advance", "2")
        self.assertEqual(p.rail("advance", "2")["state"], "merged")
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")
        self.assertIn("Nothing merged since the last sweep", p.rail("sweep")["action"]["brief"])
