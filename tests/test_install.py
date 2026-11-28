"""Install, rail init, the init task, doctor, the SessionStart hook and rail ci."""

import json
import os
import tomllib
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from railtest import CONFIG, RAIL, Fixture, RailTest, ticket  # noqa: E402

FRAMEWORK = os.path.dirname(os.path.dirname(RAIL))


def read(path):
    with open(path) as f:
        return f.read()


class Init(RailTest):
    def test_a_fresh_repo_gets_a_working_rail_next(self):
        root = os.path.join(self.tmp, "fresh")
        p = Fixture(root, files={}, init=False)
        for path in ("ARCHITECTURE.md", "src/calc.py", "api/handlers.py", ".gitignore"):
            os.remove(p.path(path))
        done = p.rail("init")
        self.assertEqual(done["reason"]["code"], "INITIALISED")
        for path in (".rail/engine/rail/cli.py", ".rail/bin/rail", ".rail/config.toml", ".rail/SOURCE",
                     ".rail/tickets/TEMPLATE.md", ".github/workflows/rail.yml", "AGENTS.md", ".claude/settings.json",
                     ".rail/sources/weekly-review.md"):
            self.assertTrue(os.path.exists(p.path(path)), path)
        self.assertFalse(os.path.exists(p.path("CLAUDE.md")))
        self.assertIn(".claude/worktrees/", read(p.path(".gitignore")))
        self.assertIn(f'commit = "', read(p.path(".rail/SOURCE")))

        task = p.rail("next")
        self.assertEqual((task["reason"]["code"], task["owner"], task["action"]["kind"]), ("INIT_TASK", "agent", "agent_task"))
        self.assertIn("## Areas", task["action"]["brief"])
        self.assertIn("propose each of these to the person", task["action"]["brief"])
        # In a cloud session the agent sets everything up, and the person confirms once, by merging.
        cloud = p.rail("next", cloud=True)["action"]["brief"]
        self.assertIn("Set the project up yourself", cloud)
        for text in ("`provision`", "import .rail/ruleset.json", "Automatically delete head branches",
                     "environment's setup script"):
            self.assertIn(text, cloud)
        ruleset = json.loads(read(p.path(".rail/ruleset.json")))
        self.assertEqual(ruleset["conditions"]["ref_name"]["include"], ["~DEFAULT_BRANCH"])
        self.assertEqual([r["type"] for r in ruleset["rules"]],
                         ["deletion", "non_fast_forward", "pull_request", "required_status_checks"])
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "Set up Rail")
        self.assertEqual(p.rail("next")["reason"]["code"], "NO_WORK")
        self.assertEqual(p.rail("add", p.path(".rail/tickets/TEMPLATE.md"))["ticket"], "1")

    def test_an_existing_repo_keeps_its_files_and_init_runs_again_safely(self):
        settings = {"permissions": {"allow": ["Bash(make test)"]},
                    "hooks": {"SessionStart": [{"hooks": [{"type": "command", "command": "echo mine"}]}]}}
        p = Fixture(os.path.join(self.tmp, "existing"), init=False, files={
            "AGENTS.md": "# Project rules\n\nUse tabs.\n",
            "CLAUDE.md": "# Claude\n\nBe brief.\n",
            ".claude/settings.json": json.dumps(settings),
            ".rail/config.toml": CONFIG,
        })
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "existing project")
        p.git("branch", "-m", "trunk")
        done = p.rail("init")
        ran = {s["step"]: s["status"] for s in done["steps"]}
        self.assertEqual(ran[".rail/config.toml"], "not_run")
        self.assertEqual(read(p.path(".rail/config.toml")), CONFIG)
        agents = read(p.path("AGENTS.md"))
        self.assertTrue(agents.startswith("# Project rules\n\nUse tabs.\n\n## Rail\n"), agents)
        self.assertEqual(read(p.path("CLAUDE.md")), "# Claude\n\nBe brief.\n\n@AGENTS.md\n")
        merged = json.loads(read(p.path(".claude/settings.json")))
        self.assertEqual(merged["permissions"]["allow"][0], "Bash(make test)")  # theirs stays, Rail's are added
        self.assertIn("Bash(rail advance *)", merged["permissions"]["allow"])
        commands = [h["command"] for group in merged["hooks"]["SessionStart"] for h in group["hooks"]]
        self.assertEqual(commands[0], "echo mine")
        self.assertIn('"$CLAUDE_PROJECT_DIR"/.rail/bin/rail hook session-start', commands)
        self.assertTrue(merged["sandbox"]["enabled"])

        again = p.rail("init")
        self.assertEqual({s["status"] for s in again["steps"]}, {"not_run"})
        self.assertEqual(read(p.path("AGENTS.md")), agents)

    def test_the_base_branch_comes_from_the_repo(self):
        p = Fixture(os.path.join(self.tmp, "master"), init=False)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "start")
        p.git("branch", "-m", "master")
        p.rail("init")
        self.assertIn('base_branch = "master"', read(p.path(".rail/config.toml")))

    def test_init_on_a_setup_branch_takes_the_remotes_default_branch_as_the_base(self):
        # A cloud session's clone has no origin/HEAD, and init there runs on a branch made for the setup.
        seed = Fixture(os.path.join(self.tmp, "seed"), init=False)
        seed.git("add", "-A")
        seed.git("commit", "--quiet", "-m", "start")
        bare = os.path.join(self.tmp, "remote.git")
        seed.git("clone", "--quiet", "--bare", seed.root, bare, cwd=self.tmp)
        p = Fixture(os.path.join(self.tmp, "clone"), remote=bare)
        p.git("remote", "set-head", "origin", "--delete")
        p.git("checkout", "--quiet", "-b", "setup-rail")
        p.rail("init")
        self.assertIn('base_branch = "main"', read(p.path(".rail/config.toml")))


class Skills(RailTest):
    SKILLS = ["rail-blast-radius", "rail-debug", "rail-grill", "rail-slice", "rail-tool", "rail-verify"]

    def folder(self, p, *parts):
        return sorted(os.listdir(p.path(*parts))) if os.path.isdir(p.path(*parts)) else None

    def test_by_default_the_skills_go_to_claudes_folder_only(self):
        p = self.fixture()
        self.assertEqual(self.folder(p, ".claude", "skills"), self.SKILLS)
        self.assertIsNone(self.folder(p, ".agents"))

    def test_init_writes_each_skill_to_every_folder_named_and_the_guides_read_the_first(self):
        p = self.fixture(init=False)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "first")
        p.rail("init", "--skills", ".agents/skills/", "--skills", ".claude/skills")
        for parts in ((".agents", "skills"), (".claude", "skills")):
            self.assertEqual(self.folder(p, *parts), self.SKILLS)
        with open(p.path(".rail", "config.toml"), "rb") as f:
            config = tomllib.load(f)
        self.assertEqual(config["init"]["skill_dirs"], [".agents/skills", ".claude/skills"])
        self.assertEqual(config["guides"]["stuck"], ".agents/skills/rail-debug/SKILL.md")
        self.assertEqual(config["guides"]["start"], ".rail/engine/guides/build.md")  # no skill: it stays
        # The init task's guide is a skill: its text comes from the first folder.
        task = p.rail("next")
        self.assertEqual(task["guide"]["path"], ".agents/skills/rail-verify/SKILL.md")
        self.assertEqual([s["step"] for s in p.rail("doctor", expect=None)["steps"] if s["step"].startswith("guide")
                          and s.get("result") == "fail"], [])

    def test_a_folder_added_to_the_config_is_filled_by_the_next_init(self):
        p = self.fixture()
        with open(p.path(".rail", "config.toml")) as f:
            text = f.read()
        p.write(".rail/config.toml", text + '\n[init]\nskill_dirs = [".claude/skills", ".codex/skills"]\n')
        again = p.rail("init")
        self.assertEqual(self.folder(p, ".codex", "skills"), self.SKILLS)
        added = [s["step"] for s in again["steps"] if s["status"] == "ran"]
        self.assertEqual([s for s in added if "skills" in s],
                         [f".codex/skills/{name}/SKILL.md" for name in self.SKILLS])

    def test_a_folder_outside_the_repository_is_refused(self):
        p = self.fixture(init=False)
        p.git("add", "-A")
        p.git("commit", "--quiet", "-m", "first")
        refused = p.rail("init", "--skills", "../elsewhere", expect=None)
        self.assertIn("a skill folder is a path inside the repository", refused["reason"]["message"])


class Launcher(RailTest):
    def test_inside_a_project_rail_runs_the_projects_own_engine(self):
        p = self.fixture()
        p.write(".rail/bin/rail", "#!/usr/bin/env python3\nprint('{\"schema_version\": 2, \"ok\": true, \"marker\": \"project\"}')\n")
        self.assertEqual(json.loads(p.rail("next", raw=True).stdout)["marker"], "project")

    def test_outside_a_project_only_init_is_offered(self):
        empty = os.path.join(self.tmp, "empty")
        subprocess.run(["git", "init", "--quiet", empty], check=True)
        result = subprocess.run([sys.executable, RAIL, "status"], cwd=empty, capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn("rail init", result.stdout)

    def test_docs_can_be_read_before_init_and_no_bytecode_is_left_in_a_project(self):
        empty = os.path.join(self.tmp, "nowhere")
        os.makedirs(empty)
        result = subprocess.run([sys.executable, RAIL, "docs", "loop"], cwd=empty, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout)
        self.assertIn("# The loop", result.stdout)
        p = self.fixture()
        p.add(ticket())
        p.rail("next")
        self.assertEqual(p.git("status", "--porcelain", "--ignored", "--", ".rail"), "")

    def test_install_links_rail_into_local_bin(self):
        home = os.path.join(self.tmp, "home2")
        os.makedirs(home)
        result = subprocess.run([os.path.join(FRAMEWORK, "install")], capture_output=True, text=True,
                                env={**os.environ, "HOME": home, "PATH": "/usr/bin:/bin"})
        self.assertEqual(result.returncode, 0, result.stderr)
        link = os.path.join(home, ".local", "bin", "rail")
        self.assertEqual(os.path.realpath(link), os.path.realpath(RAIL))
        self.assertIn('export PATH="$HOME/.local/bin:$PATH"', result.stdout)


class Hooks(RailTest):
    def hook(self, p, session, env_file):
        env = dict(os.environ, CLAUDE_ENV_FILE=env_file)
        env.pop("CLAUDE_CODE_SESSION_ID", None)
        payload = json.dumps({"session_id": session, "cwd": p.root, "hook_event_name": "SessionStart", "source": "compact"})
        return subprocess.run([p.path(".rail", "bin", "rail"), "hook", "session-start"], input=payload,
                              capture_output=True, text=True, env=env, cwd=p.root)

    def test_session_start_puts_rail_on_path_and_shows_this_sessions_ticket(self):
        p = self.fixture()
        p.add(ticket())
        p.rail("next", session="a")
        env_file = os.path.join(self.tmp, "env")
        mine = self.hook(p, "a", env_file)
        self.assertEqual(mine.returncode, 0, mine.stderr)
        self.assertIn("Your ticket 1: Fix add (AUTO, implementing), in .claude/worktrees/1.", mine.stdout)
        self.assertIn("- Check: `python3 -c", mine.stdout)
        self.assertIn("scope_paths: src/**", mine.stdout)
        self.assertEqual(read(env_file), f'export PATH="{p.path(".rail", "bin")}:$PATH"\n')
        other = self.hook(p, "b", env_file)
        self.assertIn("No ticket is claimed by this session", other.stdout)
        self.assertIn("Other sessions are at work on: 1.", other.stdout)

    def test_a_hook_never_fails_the_session(self):
        empty = os.path.join(self.tmp, "plain")
        subprocess.run(["git", "init", "--quiet", empty], check=True)
        p = self.fixture()
        result = subprocess.run([p.path(".rail", "bin", "rail"), "hook", "session-start"], input="not json",
                                capture_output=True, text=True, cwd=empty)
        self.assertEqual(result.returncode, 0)


class Doctor(RailTest):
    def test_doctor_reports_what_is_missing(self):
        p = self.fixture()
        found = {s["step"]: s for s in p.rail("doctor", expect=None)["steps"]}
        for name in ("python", "git", "hooks", "AGENTS.md", "config"):
            self.assertEqual(found[name]["result"], "pass", found[name])
        p.write("CLAUDE.local.md", "local notes\n")
        failed = p.rail("doctor", expect=3)
        self.assertEqual({s["step"]: s.get("result") for s in failed["steps"]}["CLAUDE.local.md"], "fail")
        self.assertEqual(failed["owner"], "person")

    def test_doctor_names_a_clone_that_fetches_one_branch_and_the_fix(self):
        a, _ = self.remote_pair()
        found = {s["step"]: s for s in a.rail("doctor", expect=None)["steps"]}
        self.assertEqual(found["remote branches"]["result"], "pass", found["remote branches"])
        # What `git clone --single-branch` (and so `--depth 1`) leaves in the clone's settings.
        a.git("config", "remote.origin.fetch", "+refs/heads/main:refs/remotes/origin/main")
        told = {s["step"]: s for s in a.rail("doctor", expect=3)["steps"]}["remote branches"]
        self.assertEqual(told["result"], "fail")
        self.assertIn("fetches only +refs/heads/main:refs/remotes/origin/main from origin", told["detail"])
        self.assertIn("git config remote.origin.fetch '+refs/heads/*:refs/remotes/origin/*' && git fetch origin",
                      told["detail"])


class CI(RailTest):
    def checkout(self, p, ref):
        """What the workflow does: a full clone, the PR head checked out by its SHA."""
        ci = os.path.join(self.tmp, "ci")
        subprocess.run(["git", "clone", "--quiet", p.root, ci], check=True)
        sha = p.git("rev-parse", ref).strip()
        subprocess.run(["git", "checkout", "--quiet", "--detach", sha], cwd=ci, check=True)
        return ci

    def ci(self, cwd, branch, expect):
        env = dict(os.environ, RAIL_BRANCH=branch)
        result = subprocess.run([os.path.join(cwd, ".rail", "bin", "rail"), "ci", "--json"], cwd=cwd,
                                capture_output=True, text=True, env=env)
        self.assertEqual(result.returncode, expect, result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_ci_repeats_the_ship_checks_and_fails_before_ship(self):
        p = self.fixture()
        p.add(ticket())
        p.rail("next")
        p.fix_calc("1")
        p.git("add", "-A", cwd=p.worktree("1"))
        p.git("commit", "--quiet", "-m", "1: fix", cwd=p.worktree("1"))
        early = self.ci(self.checkout(p, "1-fix-add"), "1-fix-add", expect=3)
        self.assertEqual(early["steps"][0]["detail"], "not shipped yet")
        subprocess.run(["rm", "-rf", os.path.join(self.tmp, "ci")], check=True)

        p.rail("advance", "1")
        passed = self.ci(self.checkout(p, "1-fix-add"), "1-fix-add", expect=0)
        self.assertEqual(passed["reason"]["code"], "CI_PASS")
        # CI also checks that the change has its review: the reviewer's run for this patch is in the journal.
        self.assertEqual([s["step"] for s in passed["steps"]],
                         ["shipped", "ticket-lint", "assumptions", "scope", "rules", "size", "doc-lint", "verify", "checks",
                          "review"])

    def test_a_pr_with_no_ticket_gets_verify_and_its_tier(self):
        p = self.fixture()
        p.git("checkout", "--quiet", "-b", "dependabot/bump")
        p.write(".claude/settings.json", "{}\n")
        p.git("commit", "--quiet", "-am", "bump")
        result = self.ci(self.checkout(p, "dependabot/bump"), "dependabot/bump", expect=0)
        self.assertEqual((result["reason"]["code"], result["tier"]), ("CI_NO_TICKET", "PERSON"))
        self.assertEqual(result["steps"][0]["step"], "verify")
