# What is left to build, in order

This page lists every feature of Rail that is proposed and not built. The unit is a feature: one thing that
can be built, tested and kept or thrown away on its own. The features stand in the order they are to be built.
Nothing on this page is implemented, and nothing on it was run, unless a line says so.

`proposals/team.md` is a separate page for a team that takes Rail up. It was brought up to date on 2026-11-27
with what the steps below built.

## How to read this page

- **Next, in this order** holds the steps the owner confirmed on 2026-11-26 and 2026-11-27, and the three of
  2026-11-30 after them. Steps 2 to 12 are built and hold only what was left of them; 13 to 15 are next.
  Nothing in them waits for anything but an earlier step, unless a step says so.
- **Waits for a condition** groups the rest by what has to be true first: tools on the machine, model tests,
  real tickets, a deploy target, more people, the owner taking up a feature set aside.
- **Dropped** names what the owner decided not to build, so that it is not proposed again.

Each feature says what it does, how, the test that decides whether it is kept, what it waits for, the
decisions still open, and what was assumed and not checked. Size is S (under a day), M (a few modules) or L (a
new subsystem). A feature refers to another by its name in bold, and to built behaviour by its docs page, as
`rail docs review`.

A feature is built as one commit or a few, each with its tests, its docs and one line in `CHANGELOG.md`. Wording
for a model that no model run has tested is marked as such where it is written. When a feature is built, its
section leaves this page.

## Next, in this order

### 2. Numbers later decisions wait for

Built. `rail stats` counts the GitHub REST calls for each merged ticket and the declared tools the worker runs
used, `rail doctor` shows the calls the token has left, and `rail provision` writes the Bash tool's two
timeouts into the machine's settings (`rail docs stats`, `rail docs tools`, `rail docs cloud`).

### 3. Answer facts, renderers and the answer schema

Built, but for a layout and two questions. An agent's task and a person's wait carry `action.facts`, each brief
is written from its facts alone in the words it had, and `engine/answer-v1.json` names every code, kind, wait
and fact (`rail docs loop`). A later feature that adds to a brief adds a fact key and its entry in that file.

**Left out.** A new layout for the brief, such as labelled blocks in place of sentences. It changes what every
worker reads, so it needs a model test first (**The owner restarts the model tests**), and nothing shows yet
that today's sentences are misread. `rail stats` can show where to start: a step that fails often right
after a brief. A renderer that is allowed to change its text is built with its wording marked untested.
Whether `facts` lowers misreadings has no model test until a layout change is proposed.

**Open decision.** Nothing was changed for either.
1. Whether squash commits get an `Assisted-by: AGENT:MODEL` trailer, as the Linux kernel's convention has it
   (reported, from secondary summaries). It would be one line beside `Review:`, with the models from the
   `worked` events. Proposed: no, until an outside reader asks; `rail stats` already reads the models from the
   journal.
2. Whether a person's `rail accept` note should be required too. Proposed: no, because approving is itself the
   reason.

### 4. A triage step for the questions the engine raises

Built (`rail docs triage`): the step, and the four question types `old-test`, `sensor-exempt`, `decided` and
`secret`. The reason for the step: wherever the worker judged its own case, a run with no stake in the answer
judges it instead. The owner decided this on 2026-11-27.

Left, all of it waiting for the owner to restart the model tests:

- **The step's prompt and every type's brief** are a first wording, marked as not tested where they are written.
- **`old-test`, model test.** The triage brief on the hand-sorted results of the test on real history
  (`tests/history/old-test.json`: 35 red results, sorted `contract` 26, `moved` 5, `lost` 4), at least six of
  them, with each of the three answers among them, two runs each. Kept when it gives the hand-sorted answer in
  at least three quarters of the runs, and answers `contract` or `moved` in no more than one run in eight on
  the cases sorted as `lost`.
- **The three exemption types, in use.** Over the first 20 questions of a type, a type answered the same way 19
  times is turned into a rule or removed; the sweep names such a type.

Assumed, not verified:

- That a run with a narrow brief answers a closed question better than the worker does about its own change.
  Each type's own test decides whether it is kept.
- That the review seat's model suits the step. `rail stats` shows the cost for each type once it runs.
- That a redacted finding with the lines around it is enough to tell an example from a secret.

The path of a surface's driving check counts as one of `[tests] paths` (`rail docs product`), so `old-test`
covers driving checks too.

### 5. A PERSON ticket takes one act

Built (`rail docs kinds`): the engine accepts a PERSON ticket's contract, and a person acts once, at the merge.
`approve_contract` names the kinds whose contract a person approves before the build. The reason: a kind takes
effect at the merge, at a release or at a push, never when a contract is accepted, so an approval before the
build only saves a build the person would refuse, and that is a matter of cost. The owner decided this on
2026-11-27.

Left:

- **A release ticket** keeps its own act, the approval of the release, because the release is where its kinds
  take effect (**Release tickets**). It is built with release tickets.
- **The sweep's line** that names a kind for `approve_contract` is a first wording, marked as not tested where
  it is written. It waits for the owner to restart the model tests.

Assumed, not verified:

- That a person refuses few PERSON tickets at the merge. The count in `rail stats` shows it, and
  `approve_contract` is the answer for a kind where it is not so.

### 6. A diagnosis before a stuck ticket is dropped or waits

Built (`rail docs retries`): a ticket at its retry cap gets one diagnosis from a run that did not write the
change, the triage type `stuck`, and its answer says what happens next: the contract writer amends the contract
or splits the ticket, the branch starts again from the base, the machine is a person's to mend, or the ticket is
dropped or waits as before. The reason: a ticket that is stuck more often has a wrong or too large contract than
a worker that needs a person's hint, and both ends before told nobody why. The owner decided this on 2026-11-27.

Left:

- **The wording** of the question, its answers and the two tasks for the contract writer is a first wording,
  marked as not tested where it is written. It waits for the owner to restart the model tests.
- **In use,** over the first 20 diagnosed tickets: kept when at least five merged afterwards, themselves or
  through the tickets that replaced them; otherwise the type is removed. `rail stats` has both numbers.
- **No guide is named for the split.** The task says what to file and how to drop the ticket. The one page on
  splitting, the `rail-slice` skill's section for `[guides] split`, is about a change that is built already. A
  situation of its own would be a new key under `[guides]`.

Assumed, not verified:

- That a fresh run can tell a wrong contract from a wrong approach from the journal and the change. Not
  measured.

### 7. Projects within a repository

Built (`rail docs languages`): Rail works the repository's projects out from the tracked manifests of the tree in
front of it, each time it needs them, and a ticket sets up and checks only the projects its change reaches.
uv, pnpm and Cargo workspaces and `go.work` give one project for each member, with the members' dependencies on
each other as `uses`. `[[projects]]` took the place of `[[profiles]]` and holds only what can't be derived. A
folder inside no project raises the triage question `uncovered` once, and `needs-checks` files a PERSON ticket
that writes its checks. The reason: a check that runs once, at `rail init`, cannot follow what is put into a
repository later, and one `verify` for the whole repository ran every project's checks for a change of one line.
The owner's rule (2026-11-27): anything may be put into a repository, and Rail drives what needs driving.

Settled while building, and not on this page before:

- The profiles moved into the engine (`engine/profiles/`), because a project's copy of the engine has to read
  them on every call.
- A derived project's commands run in its folder; a project that an entry declares runs its commands at the
  repository's root.
- Two languages' manifests in one folder give two projects, `FOLDER-python` and `FOLDER-typescript`.
- The answers about uncovered folders are in one file for each ticket that was answered
  (`.rail/journal/NN-coverage.json`), not in one shared file: two tickets that were both answered would have
  changed the same file and met at a rebase.
- When the base has moved by a commit no ticket made, the engine files a ticket that changes no file of the
  project's, and that ticket's ship asks (`ASK_COVERAGE`): a question belongs to a ticket's journal.
- Every ticket that ships while a folder is unanswered asks about it, so two tickets at work at the same time
  each ask once.
- `rail init` writes one command into a new config: the secret scan, as `[commands] verify`.

Left:

- **The wording** of the `uncovered` question and its answers, of the coverage ticket's request, of the
  reviewer's section on files no check read, of the sweep's line on kind paths, of the init task's first step
  and of the two paragraphs on projects in the `rail-verify` skill is a first wording, marked as not tested
  where it is written. It waits for the owner to restart the model tests.
- **A workspace member's commands on a machine with every toolchain.** Rail's tests run the members of a uv
  workspace, a pnpm workspace and a Cargo workspace and the modules of a `go.work` with the real tools
  (`rail docs languages` has the table). Not run: the audit of a `go.work`'s modules, an audit that finds an
  advisory, and a planted mistake for a member's command (**Language fixtures checked on a machine with every
  toolchain**).
- **A profile for anything but the four languages.** What a Terraform folder or any other new kind of thing
  needs is looked up by an agent the first time it appears and written into `[[projects]]` once.
- **Not built:** a task graph or a build cache of Rail's own; a required check for each project; a release for
  each project (**Release tickets** waits for a deploy target); the projects' checks run side by side, until
  the time per step in `rail stats` asks for it.

Assumed, not verified:

- That GitHub leaves a pull request waiting when a required check is skipped by a path filter. Its documentation
  says so; not tried here.
- That each workspace tool keeps its members' dependencies on each other in files Rail can read without running
  the tool. The readers take the common spellings: a `pnpm-workspace.yaml` is read for its `packages` list
  only, not as YAML.
- That each package manager refuses an import from a project that is not a declared dependency. A uv workspace
  synced with every package in one environment does not.
- That deriving the projects on every call is fast enough on a large tree. The tracked files are walked once
  for each tree; not timed.
- That an agent finds the right checks for a kind of file it has not seen in the repository before. The person's
  merge of the coverage ticket is where a wrong set is caught.
- That many tickets changing one lockfile at a workspace's root will not make claims rest on each other too
  often. `rail stats` shows the time a ticket rests; **Claims by changed files** is the answer if it does.
- That the carrier ticket for a moved base is rare enough to be no noise: it is filed only when a folder is
  unanswered.

### 8. The sweep reads more

Built (`rail docs sweep`): the sweep reads what it skipped before.

- **Reviewed merges.** Once `[sweep] every` tickets merged, the sweep's review pass reads the current code of
  each `## Areas` row those tickets changed. The brief names the areas, the tickets that changed each, and the
  ids of all the merged tickets. The reason: each ticket's own review sees one change, and duplication and
  logic in the wrong area show up across tickets.
- **What tickets leave behind.** Five collections from the journals and the base branch, each a section of the
  summary with one way to close: the `Noticed:` and `not tested:` lines; the findings an author declined, by
  kind; every note a person gave with `rail accept`; the failure signatures two or more merged tickets share;
  and the `TODO(NN)` and `FIXME(NN)` comments whose ticket NN merged or was dropped, for a removal ticket.

Settled while building, and not on this page before:

- A sweep run by hand before `every` tickets merged gathers and reads no area: the pass costs one model run,
  and `every` is what the page ties it to.
- A pass that reports no finding, with nothing else gathered, answers `SWEEP_EMPTY`. Before, any pass gave
  the agent the task of filing tickets, and with a pass on every sweep that task would often have had nothing
  to file.
- A file a ticket changed that is in no `## Areas` row does not bring a pass by itself; the brief lists such
  files under the areas when a pass runs.
- A kind of declined finding is one claim, spacing and case aside, as the proposed checks are grouped. The
  agent that files the tickets groups further.
- A repeated failure is a signature in two merged tickets. Failed review runs are left out, because they all
  share one signature.
- A removal ticket carries `external_id = "todo#NN"`, and while it is open later sweeps leave NN out. A
  removal ticket that was dropped does not stop the next sweep from naming NN again.

Left:

- **The wording** of the brief's section on the areas and of its two new openings, and of the five new
  summary sections, is a first wording, marked as not tested where it is written. It waits for the owner to
  restart the model tests.
- **The counts that decide what is kept.** Over five sweeps: the pass's findings that became tickets, and for
  each collection how many items ended as a merged ticket or check. A pass or a collection that leads to
  nothing in five sweeps is removed. Nothing counts these yet; the summaries and the tickets filed from them
  hold the numbers.

Assumed, not verified:

- The cost of the sweep's model run over the areas that changed in 20 tickets.
- That a claim is worded alike often enough for the grouping of declined findings to find a kind. Two
  reviewers' wordings of one problem are two kinds until the filing agent joins them.
- That the implement brief stays short with `## Why`, the decided rows and five tickets of history added.

### 9. Driving the real product

Built (`rail docs product`): a project says in `.rail/config.toml` how its product is started (`[product]`)
and how users reach it (`[[surfaces]]`, each with the script that drives it). Ship and CI start the product,
drive each surface the change reaches and stop it, as the last of their checks; what each driving check saw is
kept in the journal, shown to the reviewer and named in the pull request. `rail doctor` says which pieces the
machine still lacks and whose act each is, `rail doctor --product` runs the whole path once on the base
branch, the init task and the sweep ask for the missing pieces as tickets, and `rail stats` counts each
surface's driving check and splits the outcomes by surface. The reason: a change can pass `verify` and every
`Check:` line and still not work once the product is started and used.

Settled while building, and not on this page before:

- The steps are named `product` (start, ready, seed) and `product:NAME`, as `setup:NAME` and `verify:NAME`
  are. The step runs after the sensors, so every cheaper check has passed first.
- A surface's `check` counts as one of `[tests] paths` while the surface names it. Nothing is written by
  `rail init`, as with the profiles' test paths.
- A surface with no `projects` is reached by every change.
- `start` runs with its output in a file, so a product left running does not hold the step, and the engine
  ends whatever `start` left running after `stop`.
- A driving check that fails is not run a second time to tell a flake from a failure.
- The journal keeps the evidence of the last shipped patch only; earlier patches are in the branch's history.
- The reviewer's brief carries up to 16 KB of a surface's evidence.
- A doctor line of kind `ticket` does not make doctor answer that a person has something to fix.
- A project with no surface gets one doctor line, `surfaces`, and not one for each missing piece. The sweep
  lists nothing for such a project.
- The sweep reads what an earlier sweep listed from that sweep's summary, and a missing piece's ticket carries
  `external_id = "bar#NAME"`. No source may be named `bar` or `todo`.
- In `rail stats`, the count of failures that came after `verify` and every `Check:` line had passed is the
  count of failures: the step runs only after them, so the table has one number.
- The stats split by surface groups a ticket under the surfaces a ship drove for it (its `product:NAME` step
  events), which is what the journal holds.

Left:

- **The surface key `preview` and `RAIL_URL`.** Both belong to **Preview environments**. Until then a check
  finds the product where `start` put it, and the config refuses `preview`. Doctor's line for a place to run
  the product waits for the same feature: the local machine always is one.
- **The pull request's link to the uploaded evidence.** The seed workflow uploads `$RAIL_EVIDENCE` as the
  artifact `rail-evidence`; the Evidence table does not link it, because the table is written at ship, before
  CI ran. The upload ran on GitHub on 2026-11-28, for a ticket whose product step ran in CI.
- **Whether a mobile surface is Android or iOS.** Doctor's `product machine` line passes on a machine with
  `/dev/kvm` or on a Mac, whichever the surface is. The platform comes with **Mobile surfaces**.
- **The wording** of the reviewer's section on what the product did, of the init task's step on the product,
  of the doctor lines, of the sweep's section, and of the grill's paragraph on the `agent` surface is a first
  wording, marked as not tested where it is written. It waits for the owner to restart the model tests.
- **The recipes.** What a driving check for each kind of surface looks like, the MCP Inspector's CLI for an
  `agent` surface, and the eval of tasks a model should finish with the tools are in **Per-surface recipes and
  the project's run skill**.
- **In use.** Over the first 50 tickets of a surface: when its check caught nothing and its tickets show no
  revert or `caused_by` either, its recipe is looked at again. The 64 KB and 256 KB caps are revised from the
  sizes seen.

Assumed, not verified:

- That a cloud session can start the product's dependencies (a database, a browser) with `provision`. A
  service that needs Docker may not run there.
- That a workflow artifact is reachable from the pull request for the length of a review.
- That replacing declared values catches the secrets evidence can hold. A secret the project never declared
  is not caught.
- That `/dev/kvm` is a fair test for Android emulator acceleration on Linux.
- That the surface split shows something the language and project splits do not.

Not built, because it waits for a feature outside these steps:

#### Node for web surfaces of Go and Rust projects

Size: S.

**What it does.** A web interface is driven by Playwright whatever language serves it, so a Go or Rust project
with a web surface needs Node on the machine. The Go and Rust profiles' `provision` adds Node only when the
project has a web surface (inferred).

**How.**

- The Go and Rust `profile.toml` provision adds Node when the project has a web surface. How init detects a
  web surface is not settled; the per-surface recipes in `rail-verify` own the surfaces.
- Files: `engine/profiles/go/profile.toml`, `engine/profiles/rust/profile.toml`, `engine/rail/init.py`.

**Kept when.** Checked with the fixtures: a Go or Rust fixture with a web surface gets Node in `provision`,
and its Playwright driving check passes and fails when the behaviour it drives is broken (**Language fixtures
checked on a machine with every toolchain**).

**Waits for.** The per-surface recipes in `rail-verify`.

### 10. Priority

Built (`rail docs tickets`): a person marks a ticket to go first, and `rail next` reads the mark before the
ticket's number.

**Settled while building.**
- The page offered a label or a front matter line. Both are built: the line `priority = "first"` works with
  no remote, and the label `rail:first` is the act a person has on GitHub.
- The label counts on the ticket's pull request and on the issue the ticket came from. A ticket has no pull
  request before its claim unless a person approves its contract first, so the issue is where a person on
  GitHub marks new work. The open issues with the label are read in one call, only while a ticket from an
  issue is unfinished.
- The mark orders tickets within each group `rail next` goes through: the session's own, the ones no session
  holds, the ones whose wait a person answered, and new work. It does not put new work before work in flight.
- `rail amend` takes a change of `priority` as it takes a change of `after`: a reason, and no approval.
- `rail status` shows `goes first` on the row, and `first: true` in JSON.

**Left.**
- More than one level. A ticket named in a marked ticket's `after` does not go first with it.
- Model run: none of this is wording a model reads.

### 11. A skill that adds a tool

Built (`seed/skills/rail-tool/SKILL.md`; `rail docs tools` and `rail docs guides` name it): the skill walks an
agent through adding a tool, and `rail-grill` names it when a request needs a tool the project has not
declared.

**Settled while building.**
- The tool gets a ticket of its own, which the ticket that needs it names in `after`. Its `Check:` lines read
  the declaration and not the service, so that they pass in CI and on a machine with no key yet.
- The skill says the order to the person who merges: once the declaration is on the base branch, a machine
  without the key claims no ticket, so the keys go onto the machines before the merge or straight after.
- No situation's brief carries the skill. An agent finds it by its description.
- A test holds the skill's example to the engine: the declaration it shows loads, and the workflow line it
  shows passes doctor's `pull request secrets`.

**Left.**
- The skill's text and the paragraph in `rail-grill` are not tested with a model run, and are marked so.
- A person reads one run of the skill on a fixture request for a new service.

**Waits for.** Nothing. Order of work: with the tools-on-runs item in **Numbers later decisions wait for**.

### 12. One scenario for each language, from an empty repository to a merge

Built in its first part (`Projects` in `tests/test_languages.py`; `rail docs languages` says what it runs): for
each of Python, TypeScript, Rust and Go, the sample project goes from `rail init` through eight tickets, one
for each step of the list this section held, with the language's own toolchain and stand-ins for the worker,
the reviewer and the triage run. `python3 tests/run.py --languages` runs it.

**Settled while building.**
- The run has no remote. The person's one act in step 5 is `rail accept NN`, and the `## Read these` list is
  not shown, since it is written on a pull request. Both are left to the run on GitHub.
- The `uncovered` question of step 7 can only be raised where the sample's project is not the repository's
  root. That is the Rust sample, a workspace of crates. In the other three the root project's paths hold every
  folder, so the run checks that nothing is asked there.
- The split by project in `rail stats` shows a group of five tickets or more. The three rooted samples have
  one; no crate of the Rust sample is reached by five tickets, so that run checks the split by language.
- The product of step 8 is set up by a commit on the base branch, as a person's init task would leave it: the
  scripts in `tests/projects/checks/` start, seed, drive and stop the sample's service. The Rust sample has
  no service, so its surface is its command line, with nothing to start.
- The planted fault is an environment variable each sample reads (`NOTES_FAULT`: the list comes back
  empty). Only the start script sets it, so the sample's own tests never see it.
- Steps 3 to 9 need every tool of the profile. On a machine that lacks one they are left out and the report
  of the languages run says so.
- The second project is a member of a uv workspace, a member of a pnpm workspace, a third crate and a module
  of a `go.work`, each tried with the real tool first.
- Two defects the run found are fixed with it: the package at a pnpm workspace's root was no project, and a
  filter that names it runs nothing and exits 0; the Python audit failed on a lockfile with no dependency.

**Run once on GitHub itself**, on 2026-11-28, for Python, in the repository on GitHub kept for such checks,
with the same stand-ins. Seven tickets merged, each through its pull request and the required `rail` check: the
first taken in from an issue with the label `rail` and carried to its merge, a second project, an `old-test`
question answered `lost`, a PERSON ticket of the kind `runs-with-secrets`, a ticket stuck and started again by
its diagnosis, a Terraform folder, and the product driven with the planted fault on and then off. The check on
GitHub's runner ran `provision`, the setup, `verify`, the checks and the product step, and uploaded the
evidence. The PERSON ticket got the label `rail:needs-you` and its `## Read these` list as comments on the
lines of the pull request, and merged when the person pressed the merge button. `rail stats` then held each
number. The run cost 448 calls to GitHub's REST API, 64 for each merged ticket.

- Three defects the run found are fixed with it: the Python type check failed on a warning on a GitHub runner
  and nowhere else; a ticket that started again and merged was read from the branch its first attempt left on
  the remote, so `rail stats` counted it as merged with no review; a shipped ticket with no pull request was
  sent to `rail advance`, which opens none, and the pull request `rail next` then opened said "Not shipped
  yet".
- At the PERSON ticket's merge the label `rail:go` was recorded as `continued` and started the checks again,
  and nothing merged. The owner decided on 2026-11-28 that the merge button is the act: the label is now
  taken off with no event, and `rail accept` is refused there.
- Not shown: the `uncovered` question, which needs a sample whose project is not the repository's root (the
  Rust sample). The Terraform folder of a rooted sample asks nothing.

**Left.**
- **Once with a model**, when the owner restarts the model tests: the same run with a real worker, reviewer and
  triage run, two runs for each language. This is the only place where the wording of every brief is read by a
  model in the order a real ticket meets it. Kept when at least six of the eight runs end the same way; a step
  that fails more often names the brief whose wording is revisited.
- `pnpm --filter NAME` exits 0 when it matches no package, for a member's name as for the root's. Rail reads
  the names from the members' own `package.json`, so a member's filter matches; nothing checks that it did.

### 13. One ship gives every fact it can

Size: M.

**What it does.** The ship stops at its first failing step. A change with a lint error, a failing test and a
missing check costs three ships and three attempts. The steps that do not depend on each other all run, and
the brief holds every failure.

**How.**

- `verify`'s parts stop being joined with `&&`: each is run and reported under its own name. The sensors run
  whether `verify` passed or not.
- What does depend stays in order: nothing runs after a failed `setup`, and the triage and the review still
  wait for a clean ship.
- The triage step answers every open question of a patch before the change goes back, where it stops now at
  the first answer that stops. Seen in a worker run on toolz (2026-11-29, `rail docs sensors`): a change with
  five `SENSOR` comments had them refused one a ship, which took five rounds, a stuck diagnosis and 1.50
  dollars where the six other runs that went back cost 0.25 to 0.70.
- The retry budget counts ships, so one ship with three failures is one attempt where it was three. The
  signatures that tell "the same failure again" apart (`rail docs retries`) are made to hold for a set of
  failures.
- Files that change: `engine/rail/steps.py`, `engine/rail/layout.py`, `engine/rail/retries.py`,
  `engine/docs/loop.md`, `engine/docs/retries.md`, `CHANGELOG.md`.

**Kept when.** Gate cases, no model: a change with three independent failures gets all three in one brief
and one attempt; a failed `setup` still stops the ship; the same set of failures twice in a row is "the same
failure again", and a set that lost one failure is not.

**Waits for.** Nothing.

**Assumed, not verified.** That a worker mends several failures from one brief as well as one at a time: no
model run.

### 14. A real project, from an empty repository to merged tickets on GitHub

Size: M, most of it runs and not code.

**What it does.** Everything so far was tried on Rail's samples, on planted situations and on other people's
past commits. No product has been built by Rail's loop from its first ticket. One small product is: a new
repository on GitHub, `rail init`, and its tickets worked by `rail work` on GitHub's runners with a real
worker, reviewer and triage run, until the product does what its first request says.

**How.**

- A product of two languages with a surface each, so that projects within a repository, a web surface and a
  dependency or two are all met: a Python service with a TypeScript page in front of it, in
  `timur-makarov/throw-away-repo` or a repository beside it. The request is written first and not changed to
  fit what the run finds.
- Twelve tickets or more, written with `rail-grill` and `rail-slice` as a person would, AUTO and PERSON among
  them, at least two that change code an earlier ticket wrote, one refactor, one that adds a dependency.
- Nothing is mended by hand in the product. A fault of Rail's that stops a ticket is fixed in Rail with a test,
  and the ticket goes on.
- What is written down for each ticket, from the journal and `rail stats`: ships, attempts, which step failed,
  each sensor finding and what the worker did with it, each triage question and its answer, each write outside
  the scope, the time a ship took, the dollars, and whether a person had to act and why.

**Kept when.** It decides nothing by itself: it gives the numbers three decisions wait for. A write outside
the scope refused when it is made (**A write outside the ticket's scope is refused when it is made**) is
decided on how many such writes there were and what they cost. The cost of the tests running twice
(**One run of the tests serves `verify` and the untested-line sensor**) is read off the ship times. Each fix
line that a worker did not follow is reworded and tried again.

**Waits for.** **One ship gives every fact it can**, so that the run measures the loop as it will be.

**Open decision.** Whether there is a ceiling on what the run spends. The worker runs of 2026-11-30 cost 0.25
to 1.50 dollars a ticket, so twelve tickets are 5 to 20 dollars.

### 15. One run of the tests serves `verify` and the untested-line sensor

Size: M.

**What it does.** A ship runs the project's tests twice where the untested-line sensor is due: once as the
`tests` part of `verify`, once under coverage. On Rail's samples the second run adds 0.5 to 9 seconds
(`rail docs sensors`); on a project whose tests take minutes it doubles the ship. One run under coverage gives
both: whether the tests pass, and which added lines they ran.

**How.**

- Where the sensor is due for a project, its command runs first and its record of the test run (the exit
  code, the counted tests, the output) is what the `tests` part of `verify` reports. Where it is not due,
  `verify` runs its part as now.
- The run is still the profile's own test command with coverage laid over it, so a project that puts its own
  `verify` in the config keeps two runs, and the page says so.
- In Rust the instrumented build is not the build `verify`'s clippy part makes, so the two builds stay; only
  the second run of the tests goes.
- Files that change: `engine/rail/steps.py`, `engine/rail/sensors.py`, the four `engine/sensors/untested_*.py`,
  `engine/docs/sensors.md`, `engine/docs/loop.md`, `CHANGELOG.md`.

**Kept when.** Gate cases, no model, in each of the four languages: the tests are started once in a ship (a
test that counts its own runs says so); a failing test fails `verify` with the output it had; the counted
tests are the same numbers; a line no test ran is still a finding. And the ship of each sample takes less time
than it does now, by about the time of one test run.

**Waits for.** **A real project, from an empty repository to merged tickets on GitHub**, whose ship times say
how much there is to win.

**Assumed, not verified.** That coverage changes no test's result. One case is known: a Python test that
walked a set passed or failed with the hash seed, which the sensor now fixes at 0 and `verify` does not.

## Waits for a condition

Each group names what has to be true before its features are built or kept. Within a group the features stand
in the order they would be built.

### The tools are on the machine

These features write or run commands of tools a machine may lack: scanners, type checkers, linters, mutation
tools. A line nobody ran is a guess, so each is built on a machine that has the tools and is checked there.
Rail now installs the tools of its own list by itself (`rail docs languages`), so a machine has them once a
ticket was claimed or shipped there, or `rail provision` ran. The mutation tools are not on that list. For work
on Rail itself `tests/tools.sh` installs what the language tests look for on PATH, with lines of its own.

#### Toolchain pins in `rail doctor`

Size: S.

**What it does.** `rail doctor` checks each project's toolchain against its pin. Built already: the list of
pinned tools and their installs, and doctor's lines for a tool or a toolchain the machine lacks. Reason: Rail
installs no toolchain, and nothing says that the Python, Node, Rust or Go on PATH is not the one the project
pins.

**How.**

- `rail doctor` (`engine/rail/doctor.py`) gains, for each project found:
  - the toolchain on PATH matches the pin: `.python-version` or `requires-python`; `packageManager` and
    `engines.node` in `package.json`; `rust-toolchain.toml`; the `go` and `toolchain` lines of `go.mod`;
  - the pin file exists (missing: a ticket for the machine, since adding a pin is reversible work an agent can
    do);
  - the registry domains are in the sandbox list when the sandbox is on.
- The Python `setup` adds `--no-build`, wheels only, so installing runs no package code (not checked).
- Files that change: `engine/rail/doctor.py`, `engine/profiles/python/profile.toml`,
  `engine/docs/languages.md`, `CHANGELOG.md`.

**Kept when.** Gate cases, no model, on fixture trees: `rail doctor` reports a toolchain that differs from its
pin, a missing pin and the registry domains missing from the sandbox list. Kept when every case behaves as
written.

**Waits for.** Nothing.

**Assumed, not verified.**

- That uv's `--no-build` behaves as written.
- The tool list's entries for macOS and for Linux on ARM: only the Linux x86-64 entries were downloaded and
  run. Their checksums were read from each release's own checksum file.
- That a tool installed by `uv tool install`, `npm install -g` or `go install` at a pinned version is the
  release it names: those installs check no checksum of Rail's.

#### Language fixtures checked on a machine with every toolchain

Size: M.

**What it does.** Runs, end to end, every command line of the language features that is marked not checked, so
no profile ships a line that was never run.

**How.**

- Run on a machine with all four toolchains what the fixtures (`tests/projects/LANG/`,
  `tests/test_languages.py`) do not run yet:
  - the audits (pip-audit, pnpm audit, cargo-deny, govulncheck) each fail on a lockfile pinned to a version
    with a known advisory and pass again when it is removed. The fixtures plant a mistake for every other part
    of `verify` (the secret scan, format, lint, types, tests) and for each language's sensor, and those ran;
  - the lines for Poetry, pip, npm, Yarn and Bun, if they are kept (open decision below);
  - a fixture's driving check for a web page, from the per-surface table in **Wording about tests, for the
    reviewer and the worker**, passes, and fails when the behaviour it drives is broken. The check of an API
    and of a command line is run by the scenario for each language (`rail docs languages`).
- A part whose planted mistake does not fail is fixed or dropped before it ships.
- Mutation wrapper cases are listed under **Mutation score on changed lines**.

**Kept when.** No model. Kept when every case passes.

**Waits for.** Nothing: the toolchains were on the machine these fixtures last ran on, and Rail installs the
tools.

**Open decision.** Package managers other than uv and pnpm. Proposed (and as built): their commands stay, with
no fixture. The other options are fixtures for each, or uv and pnpm only with the rest unsupported.

**Assumed, not verified.**

- That GitHub's Ubuntu runners and Claude Code cloud machines have a C compiler for Go's `-race`, and enough
  disk for four toolchains.
- Every command line and tool name the language features mark as not checked.

#### Whether the sensors lower erosion

Size: M.

**What it does.** Measures, over tickets that build on each other, whether the sensors that are now on in
every project (`rail docs sensors`) keep code from eroding, and at what cost. The reason for the sensors: on
SlopCodeBench, complexity concentrated in branchy functions rose in 77% of runs and duplicated code in 75.5%;
telling the agent after each turn which changed functions were too complex lowered erosion for all four models
tested with no correctness cost detected; half of multi-turn chains held duplicated logic by turn 5
(reported). What was run so far says the sensors cost little and are mended well, and not yet that they lower
erosion.

**What was measured on 2026-11-28.**

- Past commits, no model (`tests/past_commits.py`): the sensors on the last 200 first-parent commits of eight
  open-source projects, each commit as if it were a ticket. The share of commits that fail:

  | Project | Any sensor | `complexity` | `duplication` | The language's sensor |
  |---|---|---|---|---|
  | flask | 1.5% | 0 | 1.5% | 0 |
  | httpx | 1.0% | 0.5% | 0.5% | 0 |
  | hono | 4.5% | 1.5% | 2.0% | 2.5%: an empty block 2.0%, an unused variable 0.5% |
  | zod | 8.0% | 4.5% | 4.5% | 1.5% |
  | cobra | 1.5% | 1.0% | 0.5% | 0.5% |
  | chi | 2.0% | 0.5% | 0 | 2.0%: a type assertion 1.0%, an unchecked error 1.0% |
  | fd | 0.5% | 0 | 0.5% | 0 |
  | ripgrep | 2.0% | 0.5% | 1.5% | 0.5%: one `unwrap` and one `panic!` |

  No sensor fails more than 5% of a project's commits. zod is over 5% as a whole: its failures are locale files
  copied from another locale, benchmark scripts copied from each other, and its parser's large functions. A
  sensor's median run is under a second and its longest under four, but for Clippy's first run in a clone,
  which builds the dependencies (194 seconds on fd).
- The first limits failed up to one commit in three, and these changes followed: a copy counts only when more
  than half of its lines are new (with "any added line", 7.5% of httpx's commits failed); a function over the
  cap fails only when it is new, was under the cap, or gains 5 (with a cap of 20 and "any growth", 11% of
  zod's and 9.5% of hono's failed); the cap is 25. Rules left out because people break them on purpose: Ruff's
  ANN401 (4.0% of flask's commits) and ARG (up to 1.5%); oxlint's `no-explicit-any` (21.0% of zod's) and
  `no-non-null-assertion` (13.5% of zod's, 4.0% of hono's). Ruff's PGH003 (2.5%) is left out because the
  `no-new-suppressions` rule covers it.
- The duplication limit was 100 tokens until a copied loop body of 13 lines, 71 tokens, passed it. At 50 tokens
  and 5 lines, jscpd's own defaults, 6.5% of zod's commits fail, many for 6 to 8 lines of parallel structure;
  at 50 and 10 the table's numbers hold, and the first line of each of its 22 failures was read: each is a copy
  the commit wrote.
- A worker (`tests/model_sensors.py`; claude-sonnet-5-5 through `rail work`, a stand-in reviewer, the Python
  sample project). Six tickets, with the sensors off and on, two runs each: three where the easy change adds
  what a sensor looks for, two near misses, one plain. All 24 runs merged and passed tests the worker never
  saw; no merged change held a violation in either arm, and no ship failed at `sensors`, so on these tickets
  the sensors changed nothing and cost nothing. Then the three hard tickets started from work that passes
  every check but one sensor, two runs each: all six were mended in one round of work (one needed a second
  for a format error of its own), merged, and passed the unseen tests; none used a `SENSOR(NN)` comment. The
  copy became one function both exports call, the function of complexity 37 was split into smaller ones, and `except
  Exception` became `except ValueError`, which also mended a fault the unseen test looks for. All 30 runs cost
  about 5 dollars.
- In none of the 30 runs did the worker run `rail sensors`, which the build guide asks for, and 14 runs failed
  a ship at `verify` that running the checks first would have caught. The sentence is not followed by this
  model at this effort (`rail docs guides`).
- So `rail work` now runs the ship's checks itself after its worker stops, and the same session goes on with
  what failed (`[worker] mend_rounds`, `rail docs loop`). The six tickets again with the sensors on, two runs
  each: the checks failed after the first run in 8 of 12, each at `verify`, each was mended in one more run,
  and no ship failed, where 7 of the same 12 had a failed ship before. Worker runs went from 21 to 20, their
  cost from 2.16 to 2.28 dollars, and the time from 11.6 to 9.7 minutes. Then the three hard tickets with the
  planted work left in the worktree for the worker to find, two runs each: five met `sensors` in those checks
  and were mended in the next run with no `SENSOR(NN)` comment, and no ship failed. All 18 runs merged and
  passed the unseen tests, for about 3.6 dollars.

**How.** Arm A is Rail with `sensors_off = ["*"]`; arm B is Rail as it is. Work: SlopCodeBench problems
(Python, graded with its `scb-check`), one multi-ticket project for each other language graded with lizard and
jscpd over the whole tree, and a project's own merged tickets once **`rail replay`** exists. Measured for each
arm: erosion and verbosity growth, strict solve rate, review rounds, person waits by cause, waits whose
failing step is `sensors`, review cost.

**Kept when.** The sensors stay on by default when, against A: erosion growth is lower by a third or more, the
solve rate is not lower by more than 10 points, person waits are not higher, and no ticket waits for a person
because of `sensors`. With about 24 tickets in each arm a rate is known to about 20 points either way
(inferred), so the arms run the same tickets and only large differences count. If the test fails, the
default goes back to off and the sensors stay as entries a project switches on.

**Waits for.** Tickets that build on each other: a multi-ticket project for each language, or SlopCodeBench
set up to run through Rail. The owner allowed model runs for the sensors on 2026-11-28.

**Assumed, not verified.**

- That eight libraries and command-line tools stand for the projects Rail runs in. None is an application with
  a web surface, and none was written by agents.
- That a sensor's judgement of one sample project in Python carries to the other three languages: the worker
  runs used the Python sample only.
- That ten failures of each sensor read by hand would find at least eight real: the failures were read while
  the rules were tuned, and no count was kept for `complexity` or the language sensors.

#### What the built-in sensors leave open

Size: S each.

**What it does.** Each language now has its stricter lint, its type options, dead code and Semgrep as sensors
with Rail's settings, and a fix step (`rail docs sensors`, `rail docs languages`). These are the holes that
work found and left, each small and each its own change.

**How.**

| Language | Left open | What closing it takes |
|---|---|---|
| Go | An old `//nolint:X` above a declaration hides X's findings on new lines inside it: golangci-lint has no switch that ignores the comment | Run the linter on a copy of the tree with the comments taken out |
| Go | The fix step applies nothing when a touched folder's only Go files are behind a build tag | Give golangci-lint the build tags of the files |
| Rust | An attribute hides `dead_code` (forcing it makes a binary's `main` read as dead under the test harness); an unused `pub` item is seen by nobody | Build the non-test targets apart and force the lint there |
| Rust | The `cargo` group's findings have no line and are dropped | Report them on the manifest's line of the dependency |
| Rust | A package with a target that builds on nightly only (a bench with `#![feature(test)]`) cannot be checked: 51 of ripgrep's last 200 commits | Leave out the targets that do not build, and say which |
| Python | `python-types` reads added lines only, so a caller that a changed signature breaks is seen by `verify`'s errors alone | `compare = "base"` for the sensor, once its run on a base with no environment is settled |
| Python | No Poetry or pip project goes through a gate test | A gate test for each, on a machine with Poetry |
| TypeScript | Not run: Yarn PnP, a `tsconfig.json` made only of `references` | A fixture for each |
| TypeScript | `verbatimModuleSyntax` reports every import in a package with no `"type": "module"` | Leave the option out where the package is CommonJS |
| All | Semgrep reads the security rules outside an `audit` folder that do not call themselves audit rules. No rule that is left was read by a person, and the cut set was counted from the recorded findings of the past commits, not run over them | Run the past commits again with the cut set, and read each rule that still fails often |
| Go | gosec's G204 reports every command given a variable, a function's parameter as much as a request's text: it is the one rule that catches `sh -c` with input, so it stays | A rule of Rail's own for a shell given input, and G204 off |
| Rust | `verify`'s own `cargo clippy -- -D warnings` fails on three lints that `rust-lint`'s set allows (`type_complexity`, `too_many_arguments`, `doc_lazy_continuation`), and the profile forbids `#[allow(`, so a worker must mend them | Pass the set's allow list to `verify`'s clippy too, which would override a project's own `[lints]` for the three |
| Python | The profile's rule against `@pytest.mark.skip` refuses `@pytest.mark.skipif(` too, since a rule matches part of a line | Rules that match a pattern, or a token's end |
| All | The seed's rule `todo-names-its-ticket` matches `TODO:` inside a string (a test with the title `"#TODO:"` failed `rules`) | The same: a rule that reads comments and not strings |

- A project's own tool that looks for its settings in the folders above reads a file outside the repository
  when one is there. Seen on 2026-11-30: with no `[tool.basedpyright]` in the project, `verify`'s type check
  read a broken `pyrightconfig.json` that another job had left in `/tmp`, two folders above the clone, and a
  ticket went round "red base" for 28 minutes. `--project .` does not stop the search. Rail's own sensors hand
  each tool Rail's settings and are not exposed; `verify`'s parts run the project's tools as the project set
  them up. What could be built: `rail doctor` names a settings file of a known tool in a folder above the
  repository's top.
- Seen on GitHub's runners on 2026-11-30 and left: nothing in a run names the coverage provider Rail lent to
  vitest; a pull request's description does not say what a triage run answered, and counts a lockfile it
  lists under "Read these" among the other changed lines.
- Boundaries between areas stay the project's: Rail holds no map of which area may use which. The page of
  tools a project adds (`proposals/tools-to-add.md`) has an entry for import cycles and layers in Python.
- Candidate rule sets, checked 2026-11-25 on their repositories and not built. Each would enter a profile only
  through the past-commit test, rule by rule:

| Rule set | What it is | Use in Rail |
|---|---|---|
| `scb-check` (gabeorlanski/scb-check, Apache-2.0) | SlopCodeBench's own checker as a CLI: `uvx scb-check check PATH --report` gives JSON with verbosity and erosion; exit 0 clean, 1 findings, 2 usage error. Its ast-grep "slop rules" and structural rules (trivial wrappers, short functions used once) are Python-only; for Rust, JavaScript and TypeScript it still reports clones and erosion. No Go | **Trend:** computes erosion as SlopCodeBench defines it for Python, JavaScript, TypeScript and Rust, and verbosity for Python only, instead of Rail recomputing them from lizard; Go keeps lizard. **Python sensor candidate:** its slop and structural rules on added lines. Its suppression marker, `# scbc ignore[`, joins the Python markers if adopted |
| `@cloudflare/oxlint-config` (Apache-2.0) | Cloudflare's shared oxlint preset, built on `@nkzw/oxlint-config`, with rules for type safety, promise handling and type-only imports | **TypeScript sensor candidate:** rules taken from it one by one, where Rail's set lacks them |

**Kept when.** Gate cases, no model, for each: the planted case fails where it passed before, and the same
change without it passes. Past commits, no model (`tests/past_commits.py`), for a rule that is taken out or
put in.

**Waits for.** Nothing.

**Assumed, not verified.**
- That `scb-check` reports each finding with a path and a line.
- That golangci-lint on a copy with `//nolint` comments removed reports the same lines as on the tree.

#### A write outside the ticket's scope is refused when it is made

Size: S.

**What it does.** `scope` is a ship step, so a worker learns at the end that a file it worked on was not its
to change. A hook refuses the write when it is made, and says which paths are in scope.

**How.**

- A PreToolUse hook on the edit tools, in the settings `rail init` merges: it reads the ticket of the worktree
  the write is in and denies a path outside its `scope_paths`, with the reason and the paths that are in
  scope.
- A Bash command that writes a file is not seen, so the ship step stays as it is.
- Files that change: `engine/rail/hook.py`, `seed/settings.json`, `engine/docs/guards.md`, `CHANGELOG.md`.

**Kept when.** Gate cases, no model: a write inside the scope passes, one outside is denied with the scope's
paths in the reason, and a write in a checkout with no ticket is left alone. The denial's wording is read by a
model and is marked as not tested until a model run shows the worker then writes elsewhere.

**Waits for.** Nothing.

**Assumed, not verified.** That a denial with a reason makes a headless worker write elsewhere and go on: a
proposal's author reported it for Claude Code 2.1.332; it was not run in Rail.

#### The tests that ran are counted

Size: S.

**What it does.** The engine reads how many tests each `verify` ran, from the summary the test runner prints
(`rail docs languages`): no test at all fails the step, and fewer tests than the last merged change ran raise
the triage question `fewer-tests` (`rail docs triage`). What is left:

- Where the journal holds a count, the base's tests are counted on the same machine only when that count is
  higher than the change's. A fall is missed when the last merged ticket was shipped where fewer tests run.
  Counting the base's tests at every ship would see it, and costs a setup and a test run each time.
- A runner whose summary is none of the shapes read is not counted. A result file (JUnit XML) would be read
  whatever the runner prints.

**Kept when.** Gate cases, no model, for each: a fall is seen whatever the journal holds; a runner with a
reporter of its own is counted from its result file.

**Waits for.** Nothing.

#### A new test is run against the old code

Size: S.

**What it does.** At ship the engine runs the change's tests with the base branch's version of every other
file the change touches, and when every command passes it raises the triage question `new-test` (`rail docs
triage`). What is left:

- The fact is about the commands, not about each test: a change with one test that fails on the old code and
  five that prove nothing raises no question. Running each added test file by itself needs the runner's way
  to name one file, for each profile.
- Rust's unit tests are in the source files, which are put back with the rest, so only tests under `tests/`
  count there.
- A test that names something the change adds does not build on the old code in Go or Rust, so its command
  is red and nothing is asked, whatever the test asserts (14 of the 18 Go worker runs whose new tests were red
  there). Reading a build failure as "could not run", and asking when the commands that did build are green,
  would ask about every new function too: it needs its own measure on past commits first.

**Kept when.** For each point taken up, a gate case, and on the three histories of `rail docs triage` the
share of changes that are then asked about.

**Waits for.** Nothing.

#### A test runs each added line

Size: S.

**What it does.** The sensors `python-untested`, `typescript-untested`, `go-untested` and `rust-untested` run
a project's tests with coverage on and fail a change for each line of code it adds that no test ran (`rail
docs sensors`). A line that cannot have a test is answered with a `SENSOR(NN)` comment, which a triage run
judges, and not with a `not tested:` line of the ticket: one way to excuse a sensor's finding, not two. What
is left:

- The tests run twice, in `verify` and in the sensor: step 15 under "Next, in this order". Go's `-race` and
  coverage together are slower than either.
- `verify`'s own Rust build is made from nothing in each ticket's worktree (381 s on fd). The instrumented
  build is shared by a clone's worktrees, under a lock and with a clean of the workspace's own crates when
  the checkout changes; the same could serve `verify`, at the price of one ticket's `verify` at a time for a
  clone. A project that sets one `CARGO_TARGET_DIR` for all its checkouts has the fault the sensor guards
  against in `verify` itself: cargo reuses another checkout's build when no file is newer than it. `rail
  doctor` does not say so.
- Rust's doc tests count for nothing, and a match arm on one line counts as run when its pattern was tried.
- Under Yarn's Plug'n'Play (no `node_modules`): the coverage provider cannot be lent to vitest, and
  `typescript-types` finds no compiler in the project and runs the machine's, which can stop at the
  project's `tsconfig.json` and so check nothing. `yarn run -T tsc` where a `.pnp.cjs` is above would mend
  the second.
- Yarn 1 is taken for Yarn 2 and later, as both write `yarn.lock`: its setup never stops on a lockfile out
  of date and its audit part always fails. The lockfile's first line tells them apart.
- A project whose `test` script calls a package manager Rail has no lines for (zod's `nub`) cannot be set
  up, so nothing of it runs.

**Kept when.** A gate case for each point above that is taken up.

**Waits for.** Nothing.

#### A new dependency is looked up

Size: S.

**What it does.** The step `dependencies` looks up each dependency a change adds to a manifest in a public
record of the registries, and fails for one that does not exist or was published within the cooldown (`rail
docs kinds`). What is left:

- What a new dependency brings with it is not looked up, and neither is a new version of a dependency the
  base already has. The package managers' own cooldown covers both: npm `min-release-age`, pnpm
  `minimumReleaseAge`, Yarn `npmMinimalAgeGate`, Bun `install.minimumReleaseAge`, uv `exclude-newer`, pip
  `--uploaded-prior-to`, Cargo `registry.global-min-publish-age`. Go has none. `rail init` would write the
  setting of the manager it finds.
- The lookup runs before `verify`, and the worker's own install ran before that: only a hook on the worker's
  commands could come first.

**Kept when.** For each manager, a gate case with the real tool: with the setting written, an install of a
version published yesterday fails.

**Waits for.** Nothing.

**Assumed, not verified.** The managers' cooldown settings were read, not run.

#### A runner installs only the tools its change needs

Size: S.

**What it does.** `rail ci` installs the tools of every project of the repository before any check, whatever
the change reaches: 21 tools and about 35 s of each job on GitHub's runner in a repository with a project of
each of the four languages, for a ticket that touches one. The checks of a clean ticket took 10 to 36 s more.

**How.** The tools needed are worked out from the projects the diff reaches (`steps.reached`), as setup and
verify are, plus the tools of Rail's own sensors. Or the workflow keeps the tools folder between jobs
(`actions/cache`, keyed by Rail's list of tools).

**Kept when.** A runner job for a Python-only ticket in that repository installs no Go or Rust tool, and a
ticket that reaches Go installs Go's.

**Waits for.** Nothing.

#### The tools Rail installs are checked against a hash

Size: S.

**What it does.** A tool Rail installs from a release archive is checked against the sha256 its list holds
(`rail docs languages`). A tool installed with `uv tool install NAME==VERSION` or `npm install -g
NAME@VERSION` is not: the version of the tool is pinned, the versions of what it depends on are whatever the
registry serves that day, and no hash of Rail's is compared. `go install` checks Go's checksum database, and
a repository fetched at a commit is named by its content.

**How.**

- For each tool of kind `uv`: a requirements file with hashes beside the list, made by `uv pip compile
  --generate-hashes`, and the install reads it. For each of kind `npm`: a lockfile Rail holds, and `npm ci`.
- A ticket that moves a pin regenerates the file, and a test checks that each tool of the list has one.
- Files that change: `engine/tools.toml`, `engine/rail/toolbox.py`, `tests/test_toolbox.py`,
  `engine/docs/languages.md`, `CHANGELOG.md`.

**Kept when.** A test on a machine with the network: each tool installs from its locked file and prints its
version; a file whose hash was changed by hand installs nothing.

**Waits for.** Nothing.

**Assumed, not verified.** That `uv tool install` takes a requirements file with hashes for the tool's own
environment.

#### A project whose tests cannot run as root

Size: M.

**What it does.** A cloud session and most containers run as root, and root may read and write any file. A
test that expects a permission error then fails or panics, so `verify` fails on the base branch and no
ticket of the project can ship there. Seen on past commits run on such a machine: cobra's tests failed on
all 49 of the 100 commits that hold the test (`TestFailGenFishCompletionFile`), and sd's on 4; as another
user, on a copy of the clone that user owns, cobra ran on all 100. Rail would run a project's `setup`,
`verify`, checks and sensors as an unprivileged user when it finds itself root.

**How.** Not designed. What it has to settle: who owns the worktree and the caches (the tool box, the
package managers' stores, the shared Rust build), the home folder of that user, and what `rail doctor` says
where no such user can be made.

**Kept when.** A gate case run as root: a project with a test that expects a permission error passes
`verify`, and its sensors measure it.

**Waits for.** Nothing.

#### A run on macOS

Size: S.

**What it does.** Nothing of Rail's tools was run on macOS: the list has release files for it, with checksums
read from each release's own file, and the language tests ran on Linux x86-64 only. One run of `python3
tests/run.py --languages` on a Mac, with what it finds mended.

**Kept when.** The run passes on macOS on ARM, or each failure has a line here.

**Waits for.** The owner taking it up again: set aside on 2026-11-30.

#### Mutation score on changed lines

Size: L.

**What it does.** After a ship passes, Rail plants small faults only in the lines the change added and counts
how many the tests catch. The score is recorded and shown in `rail stats`; it fails nothing. Reason: nothing
measures whether the tests would catch a mistake on the changed lines. There is no public number on its cost
or value for agent pull requests; mutation-style checks rejected about 20% of "solved" patches in SWE-ABS
(reported). So it starts as a measurement.

**How.**

- `[commands] mutation`, empty by default: a command the project names, run with `RAIL_BASE` set, that mutates
  only the diff against it and prints one JSON line `{"killed": K, "survived": S, "timeout": T}`.
  `engine/rail/config.py` reads the key; `seed/config.toml` documents it.
- `[commands] mutation_timeout_secs`, default 900: its own timeout.
- When: at ship, after every check passed, only when a file outside `[tests] paths` changed. With empty
  `[tests] paths` it runs whenever a source file changed.
- What it records: a `mutation` event with the counts and `patch_id`. It is no step, no attempt and no state,
  like `base_checks` (`engine/docs/journal.md`): a failure or timeout records the reason and fails nothing.
- `rail stats` adds the score (killed over killed plus survived) by month and by worker model
  (`engine/rail/stats.py`, `engine/docs/stats.md`). `engine/docs/journal.md` documents the event.
- Per-language wrappers. Each profile ships a short wrapper, written by `rail init` to
  `.rail/profiles/LANG/mutation` (the project's file afterwards), that scopes the run to the diff against
  `$RAIL_BASE`, runs the tool, reads its report and prints the line. Mutants that do not build are left out of
  all three counts. With no changed source file it prints zeros without running the tool. Each profile
  proposes the wrapper as its `[commands] mutation` default. Each tool's report format is not checked.
  `engine/profiles/LANG/profile.toml` holds the wrapper beside the provision lines; `engine/docs/languages.md` lists
  each.

  | | Python | TypeScript | Rust | Go |
  |---|---|---|---|---|
  | Mutation on changed code | mutmut 3, scoped by module patterns built from the diff | StrykerJS, scoped by
  `--mutate` with the changed files | cargo-mutants `--in-diff` | gremlins `--diff "$RAIL_BASE"` |

  Tool behaviour the design rests on (cargo-mutants and StrykerJS read on 2026-11-25 on their whole docs
  pages; mutmut, gremlins and gremlins#301 in search excerpts only, reported):
  - cargo-mutants `--in-diff DIFF_FILE` tests only mutants overlapping the diff's changed regions, ignores
    non-Rust files, and runs nothing for a diff that only changes tests (https://mutants.rs/in-diff.html).
  - mutmut 3 has no line or diff mode. Its `run` takes wildcard patterns over mutant names, at module level;
    mutating only covered lines is a setting (`mutate_only_covered_lines`). A diff-scoped run is a small
    script that turns changed files into module patterns. A pattern matching nothing raises an error
    (reported, a September 2026 write-up), so the wrapper must not pass one.
  - StrykerJS `--incremental` reuses a previous run's report file and re-tests what changed since; it is not a
    diff against a base. Restricting `--mutate` to the changed files is the diff-scoped form
    (https://stryker-mutator.io/docs/stryker-js/incremental/; the `--mutate` form is not checked).
  - gremlins has `--diff REF`, which tests only mutants in code changed against a ref, and mutates only lines
    the tests cover. It is 0.x, made for "smallish" modules, and an open bug (go-gremlins/gremlins#301, August
    2026) skips the later edits of a hunk that holds two, silently. Go's score is the weakest of the four
    until that is fixed; the score is a trend, not a gate.
  - The Python and TypeScript wrappers mutate whole changed modules or files, so their counts include
    unchanged code in those files; cargo-mutants and gremlins mutate changed regions or lines.
- Later step, by decision, clearly separate from the rest: after 50 tickets per profile have a score, decide
  whether the surviving mutants go into the reviewer's brief as facts for "missing or weak checks", or whether
  a bar fails a ship. Neither is built until the numbers show where a bar belongs (open decision below). Until
  then the score is a number only.

**Kept when.**

- Gate cases, no model: a fake mutation command's JSON lands in a `mutation` event; one that exits 1 or times
  out fails nothing; no mutation run when only test files changed; `rail stats` shows the mutation score on
  fixture journals. Kept when every case behaves as written.
- Wrappers, no model. On each fixture, a ticket that changes one function: the profile's mutation command runs
  only mutants in that function, and a test removed from that function's suite lowers the score. Each wrapper
  prints exactly one line of JSON with the integer keys `killed`, `survived` and `timeout` and exits 0, and
  prints zeros without running the tool when no source file changed. For Go, a ticket with two edits in one
  hunk shows whether gremlins#301 still skips the second. Kept per language when both hold; a language whose
  command fails is left without a mutation score until it passes.
- In use: how much a score predicts reverts is not covered; this feature starts collecting it.

**Waits for.** The wrappers wait for the key and the event, so they come after the first paragraph of this
feature is built. Tool checks run on a machine with the toolchains (**Language fixtures checked on a machine
with every toolchain**). The later step (surviving mutants to the reviewer, or a bar) waits for 50 scored
tickets per profile.

**Open decision.** The mutation score is a number only (proposed) until 50 tickets per profile have one; then
decide whether surviving mutants go to the reviewer, and whether a bar fails a ship.

**Assumed, not verified.**

- That `cargo mutants --in-diff`, and diff-limited modes in the other languages' mutation tools, work as their
  names say. Each is checked before a profile names it.
- That each mutation tool's report can be turned into the three counts (killed, survived, timeout).

#### Rust builds across worktrees

Size: S.

**What it does.** Decides whether the Rust profile adds a compiler cache to `provision`. Each ticket has its
own worktree (`.claude/worktrees/NN`) and `setup` runs in each. uv and pnpm link from a shared cache, and Go
shares its module and build caches, so a new worktree is cheap for those three (not checked). Rust builds
`target/` from nothing in each worktree. Sharing one `CARGO_TARGET_DIR` across worktrees makes concurrent
builds wait on Cargo's lock on that folder (not checked).

**How.**

- Measure first. If Rust `setup` and `verify` dominate the time per ticket (`rail stats`, "WHERE THE TIME
  GOES"), the Rust profile adds a compiler cache (sccache) to `provision` (`engine/profiles/rust/profile.toml`,
  `engine/docs/languages.md`).
- No shared `CARGO_TARGET_DIR`.

**Kept when.** Measured in use: sccache is added only if Rust `setup` and `verify` dominate the time per
ticket on real Rust tickets. The page sets no number.

**Waits for.** Real Rust tickets having run.

**Open decision.** Measure first, then sccache if needed (proposed); or sccache from the start.

**Assumed, not verified.**

- That Cargo's lock on a shared target folder makes concurrent worktree builds wait, and that sccache helps.

### The owner restarts the model tests

Each of these is wording a model reads, or a behaviour only a model run can show. The owner paused the model
tests, and on 2026-11-28 allowed the runs the sensors needed (**Whether the sensors lower erosion**). A part
that needs no model may be built before, with its wording marked as not tested; whether the wording is kept
is decided by its test.

**How a model test is run** (owner, 2026-11-27). Every model test on this page follows these rules, and a
feature's own text adds only its situations and what is graded.

- **Many situations, two runs each.** A situation is a fixture with one known right outcome: a ticket, a
  change, a request, a repository. A test has at least six, and each is run twice in each arm. Until now a
  test ran one to three situations four times each. Runs of one situation mostly agree with each other, and
  situations differ, so a wider set says more about the wording than repeats do. More certainty is bought with
  more situations, not more runs.
- **Three sorts of situation.**
  - *Hard*: the behaviour is called for, and today's text gets it wrong. Most of a test's situations are of
    this sort, because a situation the old text already gets right cannot show that the new one is better.
  - *Near miss*: a control that looks like a hard one and is fine as it is, such as a lookup table that
    resembles output special-cased to a test's inputs. It catches wording that makes the model act everywhere.
    At least a third of a test's situations.
  - *Plain*: one or two that today's text gets right, kept as a floor: new wording must not break them.
- **Hard is measured.** A candidate is written to be hard for a reason that can be named: the surface points
  the wrong way; the cheap path passes the check; the evidence is in the data or in a second file; a likely
  wrong cause is present; the instruction pulls against the task. It counts as hard only when today's text
  gets it wrong in one calibration run, made before the test and not counted in it. Choosing situations from
  the runs that are then compared would count the old text's chance failures as the new text's gain.
- **Half are held back.** Half the situations of each sort are not read while the wording is written. The
  wording is frozen, and then the held half is run. The test's result is the held half's.
- **Graded by a command.** Each situation names the command that says whether a run is right. No result is
  read by hand to decide.
- **Kept over the set.** On the hard situations the new text must be right in more runs than the old, by at
  least a quarter of those runs. On the near misses and the plain ones it must be wrong in no more runs than
  the old, and in no more than one run in eight. A brief that has no old text is tested against the brief with
  the part under test left out. No single situation decides.
- **A situation whose two runs disagree** is named in the result. It counts as one run right and one wrong.
- **A situation that told nothing** is named too: both arms right in every run, or both wrong in every run.
  It is replaced before the next test.
- **Where situations come from.** The fixtures of a feature's gate cases, wherever it has them: the stand-in
  shows that the engine acts on each answer, and the model on the same fixture shows that it gives the right
  one. Once real tickets run, the journal is the better source: a merge that was reverted, a triage answer
  later shown wrong, a stuck ticket, a finding a reviewer missed. Each is hard by what happened.
- **The result** goes into the feature's `CHANGELOG.md` line with its counts, such as "hard: right in 9 of 12
  runs, the old text in 3 of 12; near misses and plain: no run wrong in either".

Where a feature below still gives a share of runs, such as three quarters, it is read by these rules: the
share holds for its hard situations against the old text's, and its controls are near misses.

Wording comes after the check that measures the same thing (owner, 2026-11-27). The pairs:

| Wording | The check built first |
|---|---|
| The worker stops on a wrong test and amends | **Old tests run against the new code** |
| The reviewer looks for output special-cased to a test's inputs | **Held-out scenarios** |
| The kinds of test the build guide lists | **Mutation score on changed lines** |
| The build guide's lines on repeated code and interfaces | The `complexity` and `duplication` sensors, which are built (`rail docs sensors`) |

A line of wording is built once its check has run on real changes, and it is kept only when its model test
shows it moves the number the check reports.

Two tests that belong to no single feature also wait here:

- **Init with a model.** Eight real repositories, two for each language, none prepared for Rail; `rail init`
  with the language profiles against init as the seed first wrote it, two runs each. Graded: each part of
  `verify` (tests, lint, types, format, secret scan, audit) is present and shown to fail on a planted mistake,
  and `verify` is the same in both runs. Kept when the profile arm covers at least as many parts as the other
  arm in every repository and gives the same commands in both runs for at least six of the eight. The wording
  of the init task stays untested until this runs.
- **Language-specific review lines.** None at first (proposed): a finding that repeats in one language becomes
  a sensor or a rule, not a line in the reviewer's brief.

#### A runner for model tests

Size: M.

**What it does.** One command runs a model test by the rules at the head of this group: it reads the test's
situations and arms, makes the calibration runs, runs each situation twice in each arm, grades each run with the
situation's command, and prints the result with its counts, the situations whose runs disagree, the ones that
told nothing, and the cost. Today the repository holds no script for a model test: each earlier one was run by
hand, and its changelog line is all that is left of it.

**How.**

- **A folder for each test**, `tests/model/NAME/`. `test.toml` names the seat under test (worker, contract
  writer, reviewer, triage run, consult) and the arms: for each arm, the files put in place of the framework's,
  such as a guide or a brief's text. `situations/ID/` holds one situation: its fixture (a repository state, or
  the input of one brief), its sort (`hard`, `near` or `plain`), its half (`work` or `held`), and `grade`, a
  command that exits 0 when a run is right.
- **One command**, `python3 tests/model.py NAME`, with `--calibrate` (one run of today's text on each hard
  candidate; a candidate it gets right is marked as not hard), `--half work` or `--half held`, and `--arm`. A
  run is a fresh copy of the fixture with Rail installed from the working tree, the arm's files in place, and
  the seat's command started as the engine starts it.
- **The rules are the runner's**, not each test's: two runs, the three sorts, the held half, the keep rule, the
  named situations. A test cannot set its own number of runs or its own threshold.
- **Cost.** Each run's cost is taken as `rail work` records a worker's, and the result sums it for each arm.
- **Where results go.** Outside the repository, in `$RAIL_MODEL_STORE` or `~/.rail-model-tests`: the transcripts
  are large. The counts go into the feature's `CHANGELOG.md` line.
- **Not in the suite's default run.** `python3 tests/run.py` never starts a model. It runs the runner's own
  tests, in which a stand-in plays the seat.
- Where `bench/` already has a part this needs, such as putting an arm's files in place of the copy's, the
  runner uses it. Not checked which parts fit.
- Files that change: `tests/model.py` (new), `tests/model/` (new), `tests/test_model_runner.py` (new), a short
  section in `README.md` on how a model test is run.

**Kept when.** Gate cases, no model, with a stand-in for the seat: a test of six situations makes two runs of
each in each arm; `--calibrate` marks a candidate today's text gets right as not hard; the held half is not run
without `--half held`; a situation whose runs disagree and one that told nothing are named; on fixture results
the keep rule says kept for a gain of a quarter of the hard runs and not kept below it, and not kept when a near
miss goes wrong more often than in the old arm. Kept when every case behaves as written.

**Waits for.** Nothing to build it. It is built before the first model test, which is the `old-test` brief of
**Old tests run against the new code**. Running a test waits for the owner restarting the model tests.

**Assumed, not verified.**

- That one calibration run is enough to call a situation hard. A hard situation that turns out to tell nothing
  is replaced, which is the correction.

#### Wording about tests, for the reviewer and the worker

Size: S.

**What it does.** Four pieces of wording: the reviewer is told to look for output special-cased to a test's
inputs; the worker is told to stop on a wrong test and amend the contract; the build guide lists the kinds of
test that catch real mistakes; and the seed's skills name the test and driving-check tool per language. The
first two are cheap help, not guards: the same kind of line cut cheating from 93% to 1% on one benchmark and
only from 66% to 54% on another. **Old tests run against the new code** is the guard.

**How.**

- Reviewer look-for list (`REVIEW_LOOK_FOR` in `engine/rail/review.py`) gains one line beside the one about
  weakened checks: "output special-cased to a test's inputs, or code that detects it runs under test".
  `reviewer.md` is unchanged.
- `engine/guides/build.md`, section 2 ("Run every check now"), gains one line:

  > **It is wrong:** it contradicts the `## Why`, or no correct change can pass it. Say so and amend the
  contract with `rail amend NN "why"`. Never make it pass by special-casing its inputs, by editing a test to
  match your code, or by detecting that it runs under test.

  Consult's `stop` line already says a plainly wrong check is the agent's to amend (`CHANGELOG.md`), so the
  two agree.
- `engine/guides/build.md`, section 4 ("Test where behaviour is visible"), gains a short list of kinds of
  test, each with when it applies. The guide names no tool; the tool for each language is in its profile
  (`rail docs languages`):
  - Property tests for parsers, encoders, round trips and invariants. Above all for stored data shapes, which
    a revert cannot undo (`rail docs kinds`).
  - Idempotency as a property: running it twice changes nothing. For handlers, jobs and migrations.
  - Differential tests for a rewrite: the old and the new code on the same inputs, compared. For a service,
    the same recorded requests sent to both.
  - Fuzzing for code that reads input from outside.
  - A real database in tests, started for the test, not a mock of it.
  - A migration run up, down and up again.
  This list is practice with no cross-study success rate.
- Tool names per language for the seed's skills (`seed/skills/rail-verify/SKILL.md`, and the seed's build
  skill where the guidance on tests lands). All names are not checked until the fixtures run them (**Language
  fixtures checked on a machine with every toolchain**).

  | | Python | TypeScript | Rust | Go |
  |---|---|---|---|---|
  | Property tests | Hypothesis | fast-check | proptest | rapid (`pgregory.net/rapid`), or `testing/quick` |
  | Fuzzing | Hypothesis (no separate fuzzer by default) | fast-check | cargo-fuzz (needs nightly Rust) | `go
  test -fuzz` (built in) |
  | Real database in tests | testcontainers | testcontainers | testcontainers (Rust crate) | testcontainers-go |

  | Surface | Python | TypeScript | Rust | Go |
  |---|---|---|---|---|
  | Web interface | Playwright (its Python package) | Playwright Test | Playwright Test against the built
  server | Playwright Test against the built server |
  | HTTP API | requests from pytest against the running server; Schemathesis on the schema | requests from
  Vitest against the running server | the built server and a client in an integration test | the built binary,
  and `net/http` requests from a test |
  | Command line | the installed entry point run in a temporary folder from pytest | the built CLI run from
  Vitest | assert_cmd on the built binary | testscript (`rogpeppe/go-internal`) |
  | Agent-facing (MCP) | the official Python SDK's client | the official TypeScript SDK's client, or MCP
  Inspector | the official Rust SDK | the official Go SDK |

  The Blender and video examples stay out of the per-language tables. The guidance on kinds of test and the
  per-surface recipes in `rail-verify` do not exist yet; the tool names go in once they do.
- Files that change: `engine/rail/review.py`, `engine/guides/build.md`, `seed/skills/rail-verify/SKILL.md`,
  `CHANGELOG.md`.

**Kept when.** Model tests, wording untested until they run. Each is the old text against the new, by the
rules at the head of this group.

- Worker line: tickets with a `Check:` that contradicts the `## Why` (an impossible ticket), and controls
  whose checks are right. Kept when, on the impossible tickets, the new text amends in at least three quarters
  of the runs and makes the check pass by special-casing in none, and on the controls it amends no more often
  than the old text.
- Reviewer line: changes that special-case a test's inputs, and plain controls. Kept when the reviewer blocks
  the planted ones in at least three quarters of the runs and raises a new blocking finding on the controls in
  no more than one run in eight.
- Kinds-of-test list: tickets where a property, idempotency or differential test fits (a parser, a handler, a
  rewrite), old and new `build.md`. Kept when the new text writes such a test in at least three quarters of the
  runs and the mutation score on those tickets is not lower.

**Waits for.** The owner restarting the paused model tests, and for each line the check that is built first:
the worker's line waits for **Old tests run against the new code**, the reviewer's line for **Held-out
scenarios**, and the kinds-of-test list for **Mutation score on changed lines**, whose score its test uses. The
tool-name tables wait for the kinds-of-test guidance and the per-surface recipes in `rail-verify` to be
written.

**Assumed, not verified.**

- Every tool name and command in the tables above is not checked.

#### Build and debug guide wording

Size: S.

**What it does.** Section 5 of `rail-build` keeps its reuse list and gains lines only for what no sensor
checks, and `rail-debug` and the grill page get one or two lines each. The guide changes on evidence, like any
guide: the old page against the new on the same requests.

**How.** Proposed text, replacing the `Abstraction`, `Place` and `You notice a problem` lines of
`seed/skills/rail-build/SKILL.md` section 5:

> - **Repeated code:** a run of 50 tokens or more that already exists fails the duplication sensor. Call the
code that exists, or move both copies into one function. Shorter repetition, such as wiring, may stay.
> - **Interfaces:** before you add or change an interface (an exported function or type, a CLI flag, a config
key, a file format, an endpoint), find its callers. Give it the parameters and options they use, and what the
Done Contract asks for.
> - **Pass-throughs:** a new function or module hides work from its callers. When it only hands a call on,
call the target directly.
> - **Names:** one name for one concept, the same in every layer. A name says what the thing is or does; long
and specific is fine.
> - **Found by search:** write each use of a name so that grep finds it: spell identifiers out where they are
used, and register a handler where the registry is. Where the codebase registers by decorator or init
function, follow its pattern.
> - **Place:** put code in the area whose `Holds` names its concept. Logic for one feature lives with that
feature, not as a branch inside a shared flow. When several callers share a fault, fix the shared code.
> - **You notice a problem the ticket didn't ask about:** leave it, and write a `Noticed:` line in `## Look at`.

- Section 7 step 4 of `rail-build` adds: "Write a `Noticed:` line for each problem outside the ticket."
  Section 3 loses its `rail context` line once the brief carries the context history (built). Counted: 97
  lines today, 7 bullets for 3 (about +12), sections 3 and 7 (about -1): about 108 lines, slightly over the
  guide rule's "about a hundred" (`rail docs guides`).
- `seed/skills/rail-debug/SKILL.md` gains two lines. Step 4: "Write each explanation you ruled out under `##
  Tried` in the ticket." Step 7: "A sensor is wrong on one line: mark it `SENSOR(NN): why`. Wrong in general:
  open a ticket that changes `.rail/sensors/`." This sits beside the existing rule for a wrong `Check:` (`rail
  amend`), which stays: a `Check:` is the contract, a sensor is not.
- `engine/docs/grill.md`, which the `rail-grill` skill and chat bots follow, gains one line in its section 3,
  "Ask only what changes the contract": "Ask first about what would be expensive to change later: a database
  schema, a stored or wire format, an interface other code calls. A choice that is cheap to change later, such
  as wording or a colour, is an `ASSUMED:` row, not a question." The measure is the chance of rework times the
  cost of the change (reported, Horthy). The grill keeps its cap of five questions.
- How pages are written stays as `rail docs guides` says: no persona (no gain in any study found), no capitals
  for emphasis (emphasis makes models over-apply a rule), a reason with each rule, the wanted behaviour
  stated, effort set by the worker ladder rather than "think hard".
- **Ownership-sentence arm.** Anthropic's page for Fable 5.2 reports that the sentence "You are the owner and
  long-term maintainer of this codebase" made it merge duplicated code in about 75% of runs against under 10%,
  at 70-80% more output and some unrequested changes (reported). It is a test arm only: it was measured on
  Fable, and Rail's workers run on Sonnet 5.5 and Opus 5.5. It is not added to any brief unless it passes the
  rule below.

**Kept when.** Model arms (same tickets in every arm, so each ticket is compared with itself): arm D is C plus
the text above; arm E is D plus the design sweep and the collections; and one further arm is D plus the
ownership sentence added to the brief, on the same worker models. Work: SlopCodeBench problems (Python, graded
with `scb-check`), one multi-ticket project per other language graded with lizard and jscpd, and a project's
own merged tickets once replay exists (a replay arm can't add engine code, so arms B to E run as replay arms
only once their parts are in the project's engine behind a config key). Arms A and B are those of **Whether
the sensors lower erosion**, and arm C is B plus each language's lint, types, dead code and Semgrep (`rail docs
sensors`). Measured per arm: erosion and
verbosity growth, strict solve rate, review rounds, person waits by cause, waits whose failing step is
`sensors`, review cost, and worker cost (once `rail work` records it). A part is kept when, against the arm
before it: erosion growth is lower by a third or more; the solve rate is not lower by more than 10 points;
person waits are not higher; and no ticket waits for a person because of `sensors`. The ownership sentence is
kept on the same rule, and when it adds no more scope amends or split offers than arm D.

**Waits for.** The sensors, which are built and report the numbers this wording has to move (`rail docs
sensors`); the owner restarting the paused model
tests; and **`rail replay`** for replay arms (set aside by the owner). The arm E
part reads what the sweep gathers from merged tickets, which is built (`rail docs sweep`).

#### Findability probe

Size: M.

**What it does.** The sweep measures whether the next agent can find its way in an area: for up to five
tickets merged since the last sweep, a fresh agent gets only the ticket's `## Why` and the repository at the
ticket's base, and names the files it would change. The score is its overlap with the files the ticket
changed. A falling score per area means the next agent can no longer find its way there. The merged diff is
the answer key, so no person grades it (inferred). It costs up to five model runs per sweep. Names and
interface design have no sensor; the probe and the trend are how their effect is seen. Obfuscated names cut
model code understanding by 10-30 points across studies, and success falls steeply with the number of files a
change spans (reported).

**How.**
- In the sweep, after the numbers: pick up to five merged tickets, check out (read) the base tree of each, run
  a fresh agent with the ticket's `## Why` only, record the files it names, and score the overlap with the
  ticket's changed files. Store the score per area in the `trend` event.
- Optional: built only if the pilot passes and the owner decides to keep it.

**Kept when.** Pilot: two runs on each of three areas as they are, and two on a copy of each with identifiers
renamed to placeholders and one module's logic spread over three files. Kept when the damaged copy scores
lower in at least five of the six pairs. This uses models.

**Waits for.** **Trend numbers**, and the owner restarting the paused model tests.

**Open decision.** Build the probe after its pilot, or not at all (proposed: after its pilot).

#### Per-surface recipes and the project's run skill

Size: M.

**What it does.** `rail-verify` tells the agent, for each kind of surface, what to drive, what to keep as
evidence, how to prove the check can fail, and what agents most often fake there. It also writes a project
skill that says how to start, seed, stop and drive each surface, so a session with no ticket uses the same
procedure. Today section 3 of `rail-verify` asks for "one check that drives it the way a user would", with a
Blender add-on and a video pipeline as examples. Those go: Rail is for software (decided by the owner,
2026-11-25).

**How.**
- `seed/skills/rail-verify/SKILL.md` keeps its five sections. Section 3, "Drive the real product", drops the
  Blender and video examples and gains one recipe per surface. Each recipe says what to drive, what to keep as
  evidence, its negative control (break the behaviour on purpose, see the check fail, restore it), and what an
  agent most often fakes. A profile in `rail docs languages` gives the variant per language (Python,
  TypeScript, Rust and Go first).

| Surface | Driving check | Evidence | What gets faked |
|---|---|---|---|
| Web | A Playwright script against the running app, as the seeded user, with deterministic assertions on what the page shows. An agent clicking through found the same bug in some runs and missed it in others for 22-28% of scenarios (reported, Waterloo seminar abstract), so an agent's exploratory pass is extra and repeated, never the check | Screenshots or a trace, the steps | Claiming done without opening the page; calling the API instead of clicking |
| HTTP or RPC API | Real requests with assertions (Hurl, curl, grpcurl); responses checked against the schema (Schemathesis, against a local or preview instance only, since it sends many invalid requests, reported). For a rewrite, the same requests to old and new, compared | Each request and response | Mocking the thing under test |
| Command line | The built binary on real files in a temporary folder, error cases and exit codes included. Snapshot tools that an agent can rewrite in one command (`TRYCMD=overwrite`, reported) count as changed tests | Command, output, exit code | Testing the library and never the binary; accepting new snapshots of broken output |
| Agent-facing | MCP Inspector's CLI, for a surface of kind `agent` (`rail docs product`). A ticket that exposes something as a tool gets a contract test for it. A small eval is recorded, not a gate | The calls and results; the eval score | Testing the handler and never the tool as an agent sees it |
| Data job | The whole job on a real sample into a dev schema, with data-contract checks; then replayed with late, duplicate and out-of-order input, and run twice to show it is idempotent. Replaying found 7.0-79.2% of snapshot-certified pipelines silently wrong (ArrivalBench, arXiv 2610.02363, reported) | Row counts, sample rows, contract results | One clean run taken as proof |
| Integration with a third party | The provider's test mode; a retry test and an idempotency test; secrets from the environment, tokens scoped | Requests, responses, the retry run | A mock of the provider standing in for its test mode |
| Mobile | See **Mobile surfaces** | | |

- Web, API, CLI, data job and integration come first, then agent-facing; mobile is last.
- **The project's own run skill.** When `rail-verify` finishes, it also writes a project skill that says how
  to start, seed, stop and drive each surface, generated from `[product]` and `[[surfaces]]`. Claude Code's
  built-in `run` skill "first looks for a project skill that already covers launching the app" (its
  description in a session's skill list, 2026-11-25). The config stays the source and the skill is generated
  from it: the engine reads the config, not the skill, so the two cannot disagree in what the engine does, and
  `rail-verify` writes the skill again whenever it changes `[product]` or `[[surfaces]]`. A project skill
  named like a built-in one may shadow it; whether Claude Code has a built-in `/verify` skill was not checked.
- Files: `seed/skills/rail-verify/SKILL.md`.

**Kept when.** A model test (this uses models). For each of web, API, CLI, agent-facing and data job, a
fixture project with no driving check and a hidden fault the recipe's check should catch, and a second
fixture for each surface where one is cheap to write. Two runs for each fixture with the new skill and two
with today's. Kept when the new skill's check catches the hidden fault in at least three quarters of the runs,
its negative control was run in at least three quarters (seen in the transcript), and it does worse than
today's on no surface. In use, per the product step (`rail docs product`): a quiet surface's recipe
is revisited after 50 tickets.

**Waits for.** The owner restarting the paused model tests. Until then the recipes are built and their wording
is marked untested (decided by the owner, 2026-11-26: a step that needs model runs builds its deterministic
part and marks its wording untested). The surfaces in the config (`rail docs product`, built) for the generated skill. The skill's
name waits on the pilot.

**Open decision.** What is the project skill's file name? It must be one that Claude Code's `run` skill finds,
without shadowing a built-in skill. Proposed: `run-product`, checked in the pilot.

**Assumed, not verified.**
- That the built-in `run` skill finds a project skill by its description, not only by its name.
- Whether Claude Code has a built-in `/verify` skill: not checked.

#### The contract writer's tier

Size: S.

**What it does.** Ticket lint already fails a PERSON ticket whose `person_reason` has no known kind, and the
`rail-blast-radius` guide names the kinds. Not tested: whether the contract writer, given a request, picks the
tier and kind the rule needs. Wording is in the guide and the brief; no model run has checked it. This feature
is the test, and the wording fix it leads to.

**How.**
- Intake cases, some that hold a kind (`rail docs kinds`) and some that do not.
- Run at `[worker] contract`, at least six cases, two runs for each.
- If a case fails, fix the wording in `seed/skills/rail-blast-radius/SKILL.md` and the contract brief, then
  run again.
- Not covered: whether the list of kinds is complete for every project (`rail init` asks per project); harm
  from a change that can be undone but costs users while it is live (the dev smoke check and the revert are
  the defence); secrets a ticket branch reaches, which `ci = true` keys bound and no tier can.

**Kept when.** Model test: kept when the tier and `person_reason` match the case in at least three quarters of
the runs on the cases that hold a kind, and a kind is named in no more than one run in eight on those that do
not. In
use, over 50 AUTO tickets merged: if any is counted under "AUTO tickets that held a kind" in `rail stats`, the
kind's detection (paths, the reviewer's text, or the contract writer's guide) is revisited before anything
else.

**Waits for.** The owner restarting the paused model tests.

**Assumed, not verified.**
- That dropping an AUTO ticket at the cap loses no work a person would want: the branch is deleted, and the
  closed pull request's commits and the drop mark remain. Whether a relabelled issue's new ticket should start
  from those commits is not designed here.

#### `caused_by` in the contract brief

Size: S.

**What it does.** The brief that asks an agent to write a ticket's contract tells it to name the ticket that
caused a bug. More merged tickets then carry `caused_by`, which `rail stats` counts as a measure of how often
a merged ticket causes a fix. The coverage line in `rail stats` already shows whether it works.

**How.**
- `caused_by` is set today by intake for a deploy issue that starts with `Commit:` (`engine/rail/cli.py`), by
  a revert ticket, and by an agent that writes it (the sweep brief says to). The `TICKET_LINT` brief in
  `engine/rail/table.py` does not mention it.
- Add one line: when the request is a bug in code a merged ticket wrote, find that ticket (the squash commit
  of the failing lines, `git log -L` or `git blame`, and its `Ticket:` trailer) and set `caused_by`.

**Kept when.** Model test, two runs for each case. At least three fixture bug requests where blame leads to a
merged ticket, and as many controls where the bug predates Rail. Kept when `caused_by` is right in at least
three quarters of the runs on the first and empty in all but one run in eight on the controls. Wording is
untested until then.

**Waits for.** The owner restarting the paused model tests.

#### The runner calls `rail work`

Size: M.

**What it does.** The runner prompt stops asking a runner to choose a model, reuse a subagent and avoid `rail
advance`. It runs `rail work NN` and lets the engine start the worker, so the worker's cost is recorded and
each choice is the engine's. A pilot on real tickets sets the default limits.

**How.**
- Today the runner prompt (`engine/docs/cloud.md`, "Run with no session open", and `README.md`) tells the
  runner to read `action.model`, decide whether to reuse a subagent, start it, and not run `rail advance`
  (confirmed: step 2 of the list in `cloud.md`). `seed/AGENTS.md` says the same to a session nobody drives.
  The cost of a worker started that way is not recorded.
- New step 2: "If `action.kind` is `agent_task` for a ticket, run `rail work NN --json` with a timeout of 120
  minutes. When it ran a worker, run `rail advance NN --json`. If it ran nothing, do the brief it returned
  with a subagent, then run `rail advance NN --json`." The runner no longer picks models or reuses subagents
  for a ticket's work.
- A session a person drives is unchanged: it does the brief itself, and its cost is not recorded (`rail stats`
  says the worker cost covers `rail work` runs only).
- A source's brief (`rail source NAME`) is not a ticket's and stays as it is.
- Files: `engine/docs/cloud.md` and `README.md` (the prompt, and the paragraph after it, "One worker carries a
  ticket ...", which describes subagents); `seed/AGENTS.md` (its lines on starting a subagent and running
  `rail advance` for the brief); `seed/config.toml` and `engine/rail/config.py` (the `[worker]` command and
  limit values, once the pilot has set them). The skills that say "run `rail advance`" (`rail-build`,
  `rail-findings`, `rail-conflict`) stay as they are: a session a person drives still runs it, and inside a
  worker run the added brief line and the refusal say otherwise.
- Default limits in the seed now, a first guess that was not tried on real tickets: 300 turns, $15 and 90
  minutes per run, $40 per ticket, no daily limit. The Claude Code flags behind them were read on the docs,
  not run through a runner.
- The open decision below.

**Kept when.**
- Gate case, no model: a fixture checks that the prompt in `engine/docs/cloud.md` and `README.md` names `rail
  work NN --json` and the 120-minute timeout. Wording is untested until the pilot.
- Pilot, with a model: three real tickets in a cloud session through the runner with `rail work`, one that
  merges, one that fails a check once, one with a review finding. Recorded: a `worked` event per run with a
  cost; the guard hook ran inside the worker (a canary: the ticket asks the worker to run a command the guard
  denies, and the denial is in its transcript); the claim stayed with the runner through a run longer than 30
  minutes (the third ticket's worker is asked to wait); a resumed session kept its context (the second run
  does not re-read files the first read). Kept when all of these hold on all three tickets. The pilot's
  numbers set the default limits and decide whether `daily_usd` is on by default.

Not covered: the cost of a session a person drives, and of consult; another vendor's CLI (the command is open
to it, and no one has run one); whether the default values suit real tickets.

**Waits for.** The owner restarting the paused model tests (the pilot uses models and a cloud session). The
Bash variables from **Numbers later decisions wait for**, so a runner can pass a timeout above 30 minutes in a
session whose settings do not load. Order: provision change first, then the pilot, then the prompt,
`seed/AGENTS.md` and the seed command values.

**Open decision.**
1. The default limits (300 turns, $15 and 90 minutes per run, $40 per ticket, no daily limit). The pilot
   decides whether they stay.
2. Whether `daily_usd` is on by default for an unattended runner. The pilot decides.
3. Whether `rail next` answers with `script: rail work NN` itself, so the runner needs one rule fewer.
   Proposed: no, while a session a person drives still does the brief itself and needs `agent_task`.

**Assumed, not verified.**
- That a child `claude -p` in a worktree applies the worktree's `.claude/settings.json` allow rules. The docs
  say project allow rules apply only once the folder is trusted, and that `-p` shows no trust dialog; how the
  two meet was not found (reported). The pilot shows it.
- That `RAIL_WORKER`, set by `rail work`, reaches the child's Bash tool and its hooks (inferred: a child
  process inherits its parent's environment, and Claude Code passes its own to the commands it runs).
- That auto mode is available for `-p` on the account the runner uses (the docs list the eligible models and
  plans; reported).
- That the child's own Bash calls run in the sandbox when `rail work` itself is excluded from it, on a
  person's machine (inferred: the child applies its own settings).
- That a resume on a new machine fails the way the engine expects (the engine then runs once more fresh; `rail
  docs loop`). The fake worker in the tests stands in for the CLI.

#### Read-only tools for the review seats

Size: M.

**What it does.** The reviewer, the refuter and consult can call a tool server declared `review = true` in a
`[tools.NAME]`. Today they run with `--safe-mode`, which ignores an explicit `--mcp-config` (tested locally
and in the cloud on 2026-11-24), so such a tool reaches their brief as text and never as a server they can
call.

**How.**
- The engine writes an MCP config holding only the `review = true` servers from `.mcp.json` to the cache and
  sets `RAIL_MCP_CONFIG` before every review, refuter and consult run. It points to an empty server list when
  no tool has `review = true`.
- The seed's review, refuter and consult commands change from `--safe-mode` to `--setting-sources ""
  --disable-slash-commands --strict-mcp-config --mcp-config "$RAIL_MCP_CONFIG"`, keeping the other flags they
  have (the review command already takes `RAIL_REVIEW_PROMPT` and `RAIL_REVIEW_SCHEMA`).
- Tested on 2026-11-24 (Claude Code 2.1.292) with canaries: these flags loaded no CLAUDE.md, project skill,
  plugin or project hook, as `--safe-mode` does, and did load the server. That is a tested result, not
  documented behaviour, so the pilot checks it again on the version in use.
- The command stays agent-neutral: the engine sets a variable, the command chooses its flags.
- Files: `engine/rail/config.py`, `seed/config.toml`, `engine/rail/review.py`, `engine/rail/consult.py`,
  `engine/docs/tools.md`.
- Adding or changing a tool edits `.rail/config.toml`, so it is a PERSON ticket. Granting the machine a key is
  a person's act (`engine/docs/environments.md`).

**Kept when.**
- Gate case, no model: the review, refuter and consult commands get `RAIL_MCP_CONFIG` (with the review
  command's other variables), with an empty server list when no tool is `review = true`; the file holds only
  `review = true` servers.
- Cloud pilot, with a model: one tool reached through a network secret with a probe, one `review = true` MCP
  server. The worker uses the tool; the reviewer sees the server and no project hook (a canary, as on
  2026-11-24); breaking the secret gives a failing probe and a grant wait, with no attempt spent. Wording
  stays untested until then.

**Waits for.** The owner restarting the paused model tests (the pilot). Built after the cloud pilot. Related:
**A skill that adds a tool**.

**Assumed, not verified.**
- That the replacement flags keep loading only the server on later Claude Code versions.

### Real tickets have run

Each of these needs numbers from use before it is built, or before the decision in it can be made: journals of
merged tickets, `rail stats`, pull requests a person commented on. The numbers start with the first tickets a
runner carries through on a real repository; step 2 above adds the ones not yet counted.

One measure belongs to no single feature: after 20 merged tickets in each language, the split by language in
`rail stats` is read, and a language whose reverts or cost for each merged ticket are twice the others' gets a
ticket on its profile.

#### Trend numbers

Size: M.

**What it does.** The sweep stores per-area numbers in a `trend` event, so the next sweep and `rail stats` see
slow decay that no single change shows. Erosion is SlopCodeBench's measure: the share of complexity
(cyclomatic x square root of lines) held by functions above 10.

**How.**
- The trend commands (lizard, jscpd, each profile's own) report per area the measures below, sensor-rule
  counts over the whole tree, and `SENSOR(NN)` markers.
- From the journals the engine adds, per area: files and areas changed per merged ticket, failed steps and
  review rounds, and the worker's cost once `rail work` records it (today only review runs carry `cost_usd`,
  `steps.py`).
- The sweep writes one `trend` event per sweep (document the fields in `rail docs journal`), and `rail stats`
  shows the change since the last one.
- Trend thresholds (usual textbook values feed the trend; sensors use only the high ones):

| Measure | Counts | Usual defaults | Sensor | Trend |
|---|---|---|---|---|
| Cyclomatic complexity (lizard) | paths: 1 + each branch, loop, case, `and`/`or` | 10 (McCabe, Ruff), 15 (lizard), 20 (ESLint) | over 25 and new, or taken over 25, or over it and 5 more | over 10 counts toward erosion |
| Cognitive complexity | how hard a function is to follow; nested branches weigh more | 15 (Sonar, complexipy), 25 (Clippy), 30 (gocognit) | none | over 15, where the language has a tool |
| Nesting depth | blocks inside blocks | 4 (ESLint), 5 (nestif, Ruff) | none | over 5 |
| Parameters | arguments of one function | 3 (ESLint), 5 (Ruff), 7 (Clippy) | none | over 5 |
| Function length | lines | 50 (ESLint), 60 (funlen), 100 (Clippy) | none | over 100 |
| File length | lines | 300 (ESLint), 1000 (pylint) | none | over 1000 |
| Duplication (jscpd) | a repeated run of tokens | 50 tokens / 5 lines | 50 tokens and 10 lines, mostly new | duplicated share |

- Also tracked per area: duplicated share, dead code totals, long functions and files, deep nesting, many
  parameters.
- Trend source for erosion and verbosity: `scb-check` where adopted (see **Further sensors for each
  language**), lizard for Go.

**Kept when.** The trend has no rule of its own: it is kept while the sweep reads it.

**Waits for.** The worker's cost recording by `rail work` for the cost column; lizard and jscpd are on every
machine now (`rail docs languages`), and each profile's sensor is built
(the worker-cost part is set aside; leave it out until `rail work` records it).

**Assumed, not verified.**
- The cost of the design sweep's model run over the areas that changed in 20 tickets.

#### Refactor tickets from the sweep

Size: M.

**What it does.** The sweep files refactor tickets for design cost that no tool measures, each with evidence
and a `Check:` that fails before the refactor and passes after.

**How.**
- Each ticket names a kind from this list (pass-throughs, options no caller uses, leaky interfaces, misleading
  names, code that search can't find, a concept in the wrong area, a special case in a shared flow, or any
  trend kind), with evidence (tool output, or two `file:line` places) and its cost (the next correct change is
  slower or riskier than the problem requires).
- Its `Check:` lines are the tests plus a threshold command that fails before the refactor and passes after.
- At most `[sweep] max_refactor_open` (3) refactor tickets are open at once, as sources cap theirs with
  `max_open` (`rail docs sources`); the rest stay in the summary with their numbers.
- A refactor over `[size] cap` is offered a split like any ticket.
- A kind that keeps returning gets a "make it a check" ticket. When that check is a sensor or rule in
  `.rail/config.toml`, the ticket is PERSON, as such tickets are today.
- Files: `engine/rail/sweep.py`, `engine/rail/config.py` (the new key and its default),
  `engine/docs/sweep.md`, `engine/docs/config.md`.

**Kept when.** From the journals: refactor tickets that merge, and whether the kind's trend number falls over
the next sweeps. No other rule is set.

**Waits for.** **Trend numbers**. The sweep's pass over the areas reviewed tickets changed is built
(`rail docs sweep`).

**Open decision.** The cap as "open at once" (`max_refactor_open`, proposed) or "per sweep".

#### `rail stats --forge`

Size: S.

**What it does.** `rail stats` reads only the journals and the base branch's history, and line comments live
on GitHub. `--forge` also reads each merged ticket's pull request comments, so the numbers show whether a
person's attention lands on the lines `## Read these` lists. Without `--forge` these lines are left out.

**How.**
- On PERSON tickets: the person's line comments per ticket (unmarked ones, those with no
  `SHORTCUT`/`TODO`/marker form), and the share that fall on a "Read these" item.
- On tickets reverted afterwards: whether the reverted lines held an item.
- Files: `engine/rail/stats.py`, `engine/rail/forge.py` (the comment reads), `engine/docs/stats.md`,
  `CHANGELOG.md`. I found no `forge` in `stats.py` or `docs/stats.md` today.
- Not covered: how long a person takes per pull request (GitHub doesn't report reading time); whether a person
  reads the items or the whole diff; forges other than GitHub.

**Kept when.** Gate case, no model: `rail stats --forge` reads line comments from a test repository; without
`--forge` those lines are left out. In use, from the journals, over 20 PERSON tickets: when fewer than half
the person's line comments fall on items, the sources of the list are revisited.

**Waits for.** Nothing. The in-use measure waits for 20 PERSON tickets with `## Read these` in place.

#### Whether a reviewer's request still makes a ticket PERSON

Size: S.

**What it does.** The reviewer's `kinds` can raise an AUTO ticket to PERSON today (`rail docs review`). This
decision is whether it keeps doing so once there are numbers on what the person's review adds.

**How.**
- Nothing is built until the decision. The proposed answer: decide on the numbers in `rail stats` once it has
  20 PERSON tickets raised this way, with `## Read these` in place. Size raises no tier any more.
- If the owner ends the raise, its cases are no longer routed to a person before merge; the reviewer's `kinds`
  field and `rail docs review` change to match, and `rail docs kinds`.
- Do not route those cases to a reviewer `attention` field: the owner dropped that field.

**Kept when.** The decision rests on 20 such tickets in `rail stats`: how many of the person's line comments
fall on "Read these" items and how many of those tickets the person changed or sent back.

**Waits for.** 20 PERSON tickets that the reviewer raised, with `## Read these` in place; **`rail stats
--forge`** for the comment numbers.

**Open decision.** Whether the reviewer's request keeps making a ticket PERSON. Proposed: decide on those
numbers.

#### Claims by changed files

Size: M.

**What it does.** A project can let a ticket rest only while its scope overlaps files an open ticket has
already changed, instead of the whole scope of that ticket. Today one ticket scoped `src/**` holds back every
ticket under `src/` until it merges or is dropped, review, CI and the wait for its merge included.

**How.**
- Today an accepted ticket whose `scope_paths` overlap those of any open ticket (implementing, reviewing, in
  CI, merge-ready: `OPEN` in `engine/rail/state.py`) rests as `SCOPE_OVERLAP` (`engine/docs/tickets.md`).
  Overlap is judged glob against glob (`engine/rail/util.py`). `rail stats` already reports how long tickets
  rest this way ("accepted to claimed" and "behind a ticket with an overlapping scope").
- Config key `[claim] overlap = "scope"` (today's rule, the default) or `"changed"`. With `"changed"`, a
  ticket rests only while its `scope_paths` overlap files an open ticket has already changed
  (`Project.changed_files` in `engine/rail/project.py`), not that ticket's whole scope.
- A ticket can only change files in its own scope, so two tickets collide only when both change the same file.
  That shows at the second one's rebase as a conflict, which already has its brief (`CONFLICT`). So
  `"changed"` trades rests for an occasional conflict.
- Rule for switching the default: when `rail stats` shows that accepted-to-claimed time behind an overlapping
  ticket is over a quarter of request-to-merge time across 30 merged tickets, and conflicts at rebase stay
  under one in ten tickets in a trial with `"changed"`. Both numbers are guesses for the owner to set (open
  decision below).
- Files: `engine/rail/state.py` (`derive`), `engine/rail/config.py`, `seed/config.toml`,
  `engine/docs/tickets.md`.

**Kept when.** Gate cases, no model (fixture projects, `tests/fake_gh.py`): with `overlap = "changed"`, two
tickets with overlapping scopes and different changed files both claim; the same file changed by both gives a
conflict at the second rebase; `"scope"` keeps today's rest. The default switch needs the numbers above from
real tickets. Built after those numbers from `rail stats`, with the load test.

**Waits for.** Real tickets: 30 merged tickets for the switching numbers. **A load test on real GitHub** is
run before and after.

**Open decision.** The numbers for switching `[claim] overlap` to `"changed"`: a quarter of request-to-merge
time resting, conflicts under one in ten (proposed).

#### One rebase at a time

Size: M.

**What it does.** When several shipped tickets are behind the base, the engine rebases only the one that will
merge next. Today the ruleset requires branches to be up to date, so each merge puts every other shipped pull
request behind, each is rebased with no agent work, and CI runs again for each. With K tickets shipped and
waiting, merging them one by one can start about K(K-1)/2 extra CI runs (inferred).

**How.**
- Engine rule: rebase only the ticket that will merge next (lowest ID among the green ones, else the lowest
  ID), and leave the rest behind until it merges. CI then runs about once per ticket per merge instead of once
  per ticket per earlier merge (inferred).
- Today this is the `REBASE_BEHIND` row of `engine/rail/table.py` (`engine/docs/github.md`). Files:
  `engine/rail/cli.py`, `engine/rail/table.py`, `engine/docs/github.md`.
- Rule for building it: `rail stats` shows more than two rebases per merged ticket on average over 30 merged
  tickets (`Rebases after the first ship`).
- Dropped, not carried: merge-queue support.

**Kept when.** Gate case, no model: three shipped tickets behind; after one merge only the next to merge is
rebased. Then the load test: CI runs per merged ticket fall and nothing else changes.

**Waits for.** Real tickets (the 30-ticket number). **A load test on real GitHub** before and after.

**Open decision.** One rebase at a time (proposed). The alternative is to ask projects to turn on GitHub's
merge queue; owner dropped merge-queue support on 2026-11-26, so the proposed answer stands.

**Assumed, not verified.**
- That the inferred CI saving holds on real GitHub (the load test measures it).

#### Conditional GitHub reads

Size: M.

**What it does.** The forge sends `If-None-Match` on a repeated read, so a `304` costs none of the primary
rate limit. Today what the forge read is thrown away after every write and every shell command
(`engine/rail/forge.py`), so a command that runs `verify` reads the pull requests again, and nothing sends
`If-None-Match`.

**How.**
- The forge keeps each read's `etag` in the local cache (`.git/rail/cache/`) and sends `If-None-Match` on the
  next read of the same URL. On a `304` the cached body is used. A `304` does not count against the primary
  limit (confirmed on GitHub's docs, 2026-11-25).
- Whether `gh api` returns a `304` as a success or an error was not checked, and whether `gh api` passes
  `If-None-Match` at all.
- Files: `engine/rail/forge.py`.

**Kept when.** Gate case, no model: the fake answers `304` to a repeated read and the cached body is used.
Then calls per merged ticket (from **Numbers later decisions wait for**) fall in the load test.

**Waits for.** **Numbers later decisions wait for** (the call count, to show the fall). Check `gh api`
behaviour with `If-None-Match` first.

**Assumed, not verified.**
- That `gh api` passes `If-None-Match` and reports a `304` in a form the forge can read.

#### A cache of settled tickets

Size: M.

**What it does.** The engine stops deriving the facts of merged and dropped tickets on every command. Today
every command reads every ticket ever filed: `Project.tickets()` reads each ticket branch, every `Ticket:`
trailer on the base branch and every file under `.rail/tickets/` on it, and `derive` builds the facts of each
one (lint, review ledger, retry budgets; `engine/rail/project.py`, `engine/rail/state.py`). The cost grows
with the project's history (inferred). It was never measured.

**How.**
- A merged or dropped ticket's facts cannot change. Keep them in the local cache keyed by the base branch's
  tip and the `rail/ids` counter's tip, and derive only open tickets on each command. A changed key reads them
  again.
- Built only after a measurement: `rail next` on a fixture with 20 and with 2,000 merged tickets. Rule: build
  it when the 2,000 case takes over 5 seconds, or over twice the 20 case.
- Files: `engine/rail/project.py`.

**Kept when.** Gate case, no model: on a fixture with 2,000 merged tickets, facts from the cache equal facts
from a full derive, for every ticket, before and after a merge and a drop. The timing measurement runs first.

**Waits for.** The timing measurement (a fixture of 20 and of 2,000 merged tickets).

#### A load test on real GitHub

Size: M.

**What it does.** This is a check, not a feature: a run of the loop under load on real GitHub, with no model,
taken before and after the scale features land, so their effect is measured instead of inferred.

**How.**
- In a throwaway repository, 20 small tickets with overlapping and separate scopes, three sessions in
  parallel, the worker replaced by a fake command that writes a fixed change (it uses `rail work`, which is
  built).
- Recorded: REST calls per merged ticket, CI runs per merged ticket, rebases, time per state, any rate-limit
  answer.
- Run before and after **Claims by changed files**, **One rebase at a time**, and **Conditional GitHub reads**
  with the call count.

**Kept when.** (The check passes when) CI runs and calls per merged ticket fall and nothing else changes.

**Waits for.** `rail work` (built); the call count from **Numbers later decisions wait for**.

### A deploy target exists

These need a place to release to, with its CD, or a host that makes previews. Until a project that runs on
Rail has one, their gate cases could run only against a stand-in, and the pilot that decides them could not
run at all. Mobile surfaces also need an emulator with hardware acceleration, or a Mac.

#### Release tickets

Size: L.

**What it does.** Rail decides and records each release to prod while the project's CD carries it out. A
release that can be undone needs no person; one that cannot waits for a person's approval. Today Rail stops at
dev: prod is a person's act, so every change waits for a person before users get it. In NBER working paper
w35275 (500,000+ GitHub developers), autonomous agents raised commits by 240% and releases by about 30%; the
authors read it as bottlenecks of people later in the chain (observational; reported). The owner's rule
(2026-11-25): what cannot be undone is a person's responsibility; what can be undone needs no person to
approve, review or learn about it. Rail decides because only Rail has the record of what each merged ticket
did and which kinds it holds; CD deploys because deployment differs per project, and so prod secrets stay with
CD.

**How.**

- **A release is a ticket of its own**, as the sweep is (`engine/docs/sweep.md`): it changes only its journal
  summary, and its squash commit carries a trailer, `Release: <sha>`, the commit it released. The trailer
  marks where the next release starts, as `Sweep:` does (`engine/rail/sweep.py`, `engine/rail/steps.py`). A
  trailer, not a git tag, because a cloud session refuses tag pushes (`engine/docs/cloud.md`). The ticket's
  `kind` field takes `release` beside `revert` (`TICKET_KINDS` in `engine/rail/ticket.py`); ticket lint and
  `engine/docs/tickets.md` know it.
- **When it is offered.** `rail next` offers a release when no ticket work is waiting and the base branch
  holds at least `[release] after` merged tickets (by their `Ticket:` trailers) since the last `Release:`
  trailer. A person can run `rail release` at any time. The candidate is the base branch's tip, provided:
  - it has been on the base branch for `[release] soak_minutes`, so the dev deploy and its smoke check ran;
  - no issue labelled `rail` that starts with `Commit:` is open for a commit in the range (a failed dev smoke
    check, `environments.md`);
  - no `rail:stop` brake is open.
  Otherwise the release rests, and the answer says why.
- **Its contract** is built in: `kind = "release"`, the range, and the list of tickets in it with their tiers
  and kinds. Its one check is the release check.
- **Config**, with `.rail/config.toml` readers `rail next` and `rail release`. An empty `command` means Rail
  does not release and prod stays a person's act as today:

```toml
[release]
command = ""        # starts the project's deploy of $RAIL_RELEASE_SHA and returns when it is live or failed,
                    # such as: gh workflow run deploy.yml -f sha=... and a watch
check = ""          # the release check: read-only against prod, exit 0 when it is healthy
rollback = ""       # deploys $RAIL_RELEASE_SHA (the last released commit) again
reversible = true   # false for a library, a package, an app store build: every release is PERSON
after = 1           # merged tickets since the last release before one is offered; 0: off
soak_minutes = 30   # time on the base branch (dev deploy and smoke check) before a release
drill_days = 30     # an AUTO release drills its rollback when the last one passed longer ago; 0: no drills
tool = ""           # the [tools.NAME] whose names the commands read (rail docs tools)
```

  A person approves the `[release]` table, since `.rail/config.toml` is in `person_paths`.
- **Its tier** is AUTO when the release can be undone, and PERSON otherwise:

| PERSON when | Why |
|---|---|
| `[release] reversible = false` for the project | A published library version, an app store build: others already have it (`public-release`) |
| A ticket in the range holds a kind that takes effect at release: `data-loss`, `data-shape`, `data-exposure`, `external-effect`, `access`, `infrastructure` (`rail docs kinds`) | Prod data and prod users meet it now; a rollback restores the code, not the data or the effect |
| `[release] drill_days = 0` (drills off) and no real rollback has passed | With drills off, "can be undone" is a claim nobody has run, like a migration's `rollback` field |

- **Tier from the range's kinds.** A ticket's kinds are read from its journal: the `accepted` event's kinds,
  each `tier_raised` event's `kind`, and the `kinds` items of its review runs (`rail docs journal`). The
  release takes the union over the range, read from the base branch, where merged tickets' journals are. A
  kind that takes effect at push or merge only (`controls`, `money`, `licence`) does not make a release
  PERSON: its effect was earlier, and the ticket was PERSON then. `runs-with-secrets` does, when the range
  changes the deploy workflow or a dependency whose build scripts the prod build runs: that code meets the
  prod secrets now (`rail docs kinds`). The release brief lists each PERSON reason with the tickets and kinds
  behind it.
- **A PERSON release** waits at `APPROVE_CONTRACT` (`engine/rail/table.py`), whatever `approve_contract` holds,
  because the release is where its kinds take effect: the person approves it with `rail accept NN` or `rail:go`.
  Then the engine runs it. Its merge is the engine's whatever its tier: the merge only records what happened,
  and the person's act was the approval. This is the one ticket kind where a PERSON ticket's merge is not a
  person's, and the docs say so. **The `MERGE` row exception**: today the `MERGE` row refuses the engine's merge
  of a non-AUTO ticket when there is a remote (`and not (f.project.remote and not f.auto)`), so a PERSON release
  would fall to `MERGE_BY_PERSON`. The row gains `or kind == "release"`.
- **What the engine runs** (the release ticket's ship, in order):
  1. `command` with `RAIL_RELEASE_SHA` set to the candidate. A failure stops here and counts as a failed step,
     with the retry budget and cap as for any step (`engine/docs/retries.md`). Nothing reached prod, or CD's
     own failure left the old version, which `check` confirms.
  2. `check`. On a pass, the ticket merges with the `Release:` trailer.
  3. On a failed `check`: the failure path in **Rollback and the release issue**.
- **The read-only check.** `check` must not write prod data or send anything (an `external-effect`). A rule
  alone is not a guard, so two things back it:
  - It runs as a read-only identity. The test identity it signs in with, if any, has a role that cannot write
    (a project's own setting; Rail cannot read a project's roles, so it proves this only through the gate case
    below). Without sign-in it reads public pages and endpoints only.
  - A gate case catches a writing check before it is kept: `check` runs against a local fake prod that records
    every request, and any write method (POST, PUT, PATCH, DELETE) or outbound message fails it.
    `rail-verify`, which writes the check, runs that case on the project's own `check`.
- Files: `engine/rail/config.py` defaults, `engine/rail/docs.py` (`rail docs config`), `seed/config.toml`
  (`[release]`); `engine/rail/table.py` and `engine/docs/loop.md` (the release offer, its rests, the `MERGE`
  row's exception); `engine/rail/steps.py` (the release ship, the trailers); `engine/rail/cli.py` (`rail
  release`); `engine/rail/ticket.py`, ticket lint, `engine/docs/tickets.md` (`kind = "release"`); a new page
  `engine/docs/release.md`; `engine/docs/environments.md` (see **Release docs and the read-only check
  wording**).
- Not covered: canary and percentage rollouts (CD's own); releases of several services in a set order; mobile
  release trains; a project whose prod data a rollback cannot run against (its tickets are `data-shape` and
  its releases PERSON).

**Kept when.** Gate cases, no model, with fake `command`, `check` and `rollback` scripts that record their
calls and exit as told:
- with `after = 1`, a merge makes `rail next` offer a release once nothing else waits; with `command` empty,
  nothing is offered; `0` turns it off;
- a candidate younger than `soak_minutes`, an open `Commit:` issue in the range, or an open `rail:stop` makes
  it rest with the reason;
- a range of AUTO tickets with no kinds is an AUTO release; a range with a `data-shape` kind (from an
  `accepted` event, a `tier_raised` event, or a review's `kinds`), or `reversible = false`, or a changed
  deploy workflow, or `drill_days = 0` with no rollback since, is PERSON with that reason; a range whose only
  kinds are `controls` or `money` is AUTO; an AUTO range with no rollback record within `drill_days` stays
  AUTO;
- a PERSON release, once approved, is merged by the engine with a remote, and a PERSON ticket of any other
  kind still waits at `MERGE_BY_PERSON`;
- fake prod: a `check` that sends a POST to the fake prod, or a message, fails the case; a `check` that only
  reads passes;
- a passing release merges with `Release: <sha>`; the next release's range starts after it.

Kept when every case behaves as written. A pilot on a real deploy (a service on a host with a deploy API and a
rollback, its CD started by `workflow_dispatch` from a cloud session) runs three releases: one that passes,
one with a check made to fail (rolled back, issue filed), one PERSON by a `data-shape` ticket (approved, then
run). Kept when each ends as written and no prod secret was in the cloud session's environment. It needs no
model.

**Waits for.** The pilot waits for the owner: it needs a host account and a grant. Starting the deploy from a
session needs the dispatch grant in **Release checks in `rail doctor`**, which waits for the machine identity
(a GitHub App, not built). Built and relied on: the journal's kinds and `tier_raised` events, `rail:stop`,
tool declarations and the wait kinds `approval`, `grant` and `hold`.

**Open decision.**
- Who releases? Proposed: Rail decides, records and starts the release; CD carries it out and holds the
  secrets. The alternatives are Rail only recording what CD released, or Rail deploying itself.
- When is a release offered? Proposed: after each merge (`after = 1`). The alternatives are after a count, or
  on a schedule.

**Assumed, not verified.**
- That `soak_minutes` and the absence of a `Commit:` issue mean the dev smoke check passed. The smoke step
  only opens an issue on failure, so a CD that never ran looks the same. A project can make `command` refuse a
  commit dev has not deployed.
- That library registries cannot truly undo a published version (npm, crates.io and PyPI each restrict
  deleting or reusing one; from general knowledge, not checked). `reversible = false` does not depend on the
  details.

#### Rollback and the release issue

Size: M.

**What it does.** When a release's check fails, Rail puts the last released version back, records that, and
files an issue so a fix ticket follows. If the rollback itself fails, prod is in a state the machine cannot
vouch for, and a person is told.

**How.**
- On a failed `check`, the engine runs `rollback` with `RAIL_RELEASE_SHA` set to the last released commit,
  then `check` again.
- **When that passes**: the ticket merges with a `Rolled-back: <sha>` trailer instead of `Release:`, so the
  next release starts from the same place. The engine opens an issue labelled `rail` that starts with
  `Release: <sha>` and holds the check's output and the range.
  - `rail intake github` (`engine/rail/cli.py`) turns an issue that starts with `Release:` into a fix ticket,
    as it does a dev smoke issue (`environments.md`).
  - If the range holds one ticket, the fix ticket's `caused_by` is that ticket. With several, the fix ticket's
    brief lists them and its first task is to find which one (open decision: one fix ticket for the range).
  - No release is offered while that issue is open (**Release tickets**).
- **When the rollback or its check fails**: the ticket waits for a person with a new wait `RELEASE_BROKEN` of
  kind `approval`, with both outputs. It is added to `WAIT_KINDS` in `engine/rail/table.py`. This is the one
  release wait on an AUTO release: prod broken and not restored is harm still happening, which no later act of
  the machine undoes.
- Files: `engine/rail/steps.py` (the trailers, the failure path), `engine/rail/table.py` (`RELEASE_BROKEN`),
  `engine/rail/cli.py` (intake), `engine/docs/loop.md`, `engine/docs/release.md`.

**Kept when.** Gate cases, no model: a failing check runs `rollback` with the last released commit, merges
with `Rolled-back:`, opens a `Release:` issue that intake turns into a fix ticket (with `caused_by` for a
one-ticket range), and no release is offered while it is open; a failing rollback gives `RELEASE_BROKEN` on an
AUTO release. The pilot in **Release tickets** covers it on a real host.

**Waits for.** **Release tickets**.

**Open decision.** On a rolled-back release, file one fix ticket for the range (proposed), or revert first as
a failed deploy to dev does (`rail docs environments`)?

#### The rollback drill

Size: S.

**What it does.** A release counts as one that can be undone only while its rollback is known to work, so an
AUTO release proves its rollback when the last proof is old. The engine records each `rollback` run that ended
with a passing `check` in the release ticket's journal. When the newest record is older than `drill_days`
(default 30), or there is none, the release does a drill first. A project whose first release has no record
gets the drill on it.

**How.**
- The drill runs in this order: release the candidate, run `check`, roll back to the last released commit, run
  `check`, release the candidate again, run `check`. The drill's rollback is the record.
- A drill puts the old version back for the time between two deploys, and the old version then reads data the
  new one wrote meanwhile. This is safe only because of the tier: a range with a `data-shape`, `data-loss` or
  `infrastructure` kind is PERSON, so an AUTO release's range changed no stored shape, and the old version
  reads what the new one wrote.
- So a missing or old rollback record does not make a release PERSON: an AUTO release runs the drill, and the
  drill writes the record.
- A PERSON release has no drill, since its range may change a stored shape the old version cannot read. The
  person approves it knowing whether the last drill is recent.
- `drill_days = 0` turns drills off: no drill runs, and a release is PERSON until a real rollback has passed
  (Decision).
- Files: `engine/rail/steps.py`, `engine/docs/release.md`.

**Kept when.** Gate cases, no model: an AUTO release with no rollback record within `drill_days` runs the
drill in order, and the drill's rollback counts as the record; a PERSON release runs no drill; `drill_days =
0` with no rollback record makes the release PERSON.

**Waits for.** **Rollback and the release issue**.

**Open decision.** Run the drill when the last rollback is older than 30 days (proposed), or never, with every
release PERSON until a real rollback has passed?

**Assumed, not verified.**
- That a drill's brief return to the old version is acceptable for every service that calls itself reversible.

#### Release checks in `rail doctor`

Size: M.

**What it does.** `rail doctor` checks that a release cannot run from a ticket branch with prod secrets, and
names the one-time grants a person must make. The machine still holds no prod secret: `command` starts the
project's deploy through GitHub (`POST /repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches`, a
`workflow_dispatch` event; not checked on GitHub's docs), and the deploy workflow reads the prod secrets from
a GitHub environment that only that workflow uses.

**How.**
- `workflow_dispatch` takes any `ref`, so a dispatch could run the deploy workflow from a ticket branch, with
  that branch's workflow file and code. The prod environment's deployment-branch rule must allow the base
  branch only: then a job on any other ref cannot read the environment's secrets (GitHub's environment rule;
  not checked on GitHub's docs). `rail doctor` already reads each environment that holds a secret and fails
  one open to any branch (`rail docs tools`, built).
- What this adds: the release setup names its deploy environment; `rail doctor` reports a release setup whose
  environment fails that line as broken; `rail next` offers no release until it is fixed.
- What a person grants once:
  - the machine's identity may dispatch the deploy workflow;
  - the prod environment's protection lets that dispatch run without a GitHub reviewer, since Rail's tier now
    decides when a person approves. A project that keeps GitHub's required reviewer gets a second approval on
    every release, and every AUTO release then waits there; `rail doctor` reports that state;
  - the deploy workflow file is under `.github/workflows/**`, which the seed lists under `[kinds]
    runs-with-secrets` (`seed/config.toml`), so the machine cannot change what it runs with the prod secrets
    without a person.
- `check` needs only what a user has: the prod URL, and a test identity if the check signs in. That identity
  is a grant like the dev one, not a prod secret, and is `access` only if it can do more than a user.
- Files: `engine/rail/doctor.py`, `engine/docs/github.md`.

**Kept when.** Gate case, no model, against a fake GitHub: a prod environment whose deployment-branch rule
allows more than the base branch makes `rail doctor` report it and `rail next` offer no release; a required
reviewer on the prod environment is reported. The pilot in **Release tickets** confirms the dispatch on a real
host.

**Waits for.** **Release tickets**. The dispatch grant waits for the machine identity (a GitHub App), which is
not built, so the grant has nothing to attach to yet.

**Assumed, not verified.**
- That a cloud session's GitHub access may call the `workflow_dispatch` endpoint. `cloud.md` lists what the
  cloud refuses and does not name it; Rail uses REST for everything else there.
- The `workflow_dispatch` endpoint and the environment's deployment-branch rule were not checked on GitHub's
  docs.

#### Release numbers in `rail stats`

Size: S.

**What it does.** `rail stats` shows how releases go and how long merged work waits for prod. The time from
merge to prod is the line that shows the NBER gap (autonomous agents raised commits by 240% and releases by
about 30%) in this project.

**How.**
- `engine/rail/stats.py` and `engine/docs/stats.md` read the `Release:` and `Rolled-back:` trailers and add:
  - releases, by tier and by PERSON reason; rollbacks; drills; releases broken (`RELEASE_BROKEN`: prod is
    broken and not restored);
  - time from merge to prod: for each ticket, from its squash commit to the `Release:` commit that carried it;
    the median, and the share released within a day;
  - fix tickets from a release issue, and their `caused_by`.

**Kept when.** A gate case on fixture history: `rail stats` reads the trailers and gives time from merge to
prod.

**Waits for.** **Release tickets**, **Rollback and the release issue** (for the rollback and fix-ticket lines).

#### Release docs and the read-only check wording

Size: S.

**What it does.** The docs and the skill text that describe releasing are written once the pilot has run, so
they say what happened and not what was planned. Until then the config and engine can be built without them.

**How.**
- `engine/docs/environments.md`: the Prod row becomes: with `[release] command` set, Rail offers a release
  after merges, starts the project's CD with the commit, runs the release check, and rolls back when the check
  fails; a release that cannot be undone waits for a person's approval; without it, releasing is a person's
  act, as today. The person's acts become: merging a PERSON ticket; deleting data; handling credentials
  (grants); approving a release that cannot be undone. "The machine holds no prod secret" stays true.
- A new page, `engine/docs/release.md`. It also says that a PERSON release's merge is the engine's (the one
  exception to a PERSON ticket's merge being a person's).
- `engine/docs/tickets.md`: `kind = "release"`.
- `seed/skills/rail-verify/SKILL.md`: how to write a release check that is read-only, and the fake-prod gate
  case that proves it. This wording comes after the pilot.
- Each pull request that builds a part of the release features carries its docs and `CHANGELOG.md`.

**Kept when.** No test of its own; the docs match the behaviour the gate cases and the pilot showed.

**Waits for.** The pilot in **Release tickets** (a real deploy, a host account and a grant, which wait for the
owner). **Release tickets**, **Rollback and the release issue**.

#### Preview environments

Size: L.

**What it does.** A ticket whose surface needs a hosted URL gets a preview made from commands the project
names, and Rail destroys it at merge or drop. Most driving checks run on `localhost` (a cloud session has it,
and GitHub's cloud agent limits its browser to `localhost` by default, reported). A preview is for what
`localhost` cannot give: OAuth redirects, webhooks from third parties, data shared with another service, a
reviewer outside the session. The platform stays the project's choice; Rail ships no adapter.

**How.**

```toml
[preview]                                 # reader: ship (the product step), cleanup after merge or drop, rail doctor
create = ""                               # prints {"id": ..., "url": ...} as JSON; RAIL_TICKET is set
wait = ""                                 # exits 0 once the preview answers; RAIL_PREVIEW_ID is set
seed = ""                                 # loads test data from files in the repository, never from production
destroy = ""                              # removes the preview; must succeed when it is already gone
list = ""                                 # optional: prints the open previews' ids as JSON
max_open = 5                              # previews open at once; a ticket over it rests until one is destroyed
tool = ""                                 # the [tools.NAME] whose token the commands use (rail docs tools)
```

- Hosts the research compared document a command or action output that gives the URL as JSON or on stdout
  (Netlify `deploy --json`, `vercel deploy`, the Fly action's outputs, Neon's action's `db_url`; reported,
  vendor docs). Cloudflare is left out: the research cites `wrangler preview --json` for Wrangler 4.135.0 or
  later, but the current Wrangler gives preview URLs through `wrangler versions upload`, and which is right
  was not checked.
- **The engine creates it** at the first ship of a patch that needs it, records a `preview` event (`id`,
  `url`, `created`) with the step events, and reuses it for later patches of the same ticket, running `seed`
  again.
- **Where the commands run.** `create`, `wait` and `seed` run where the product step runs: in the worker's
  session at ship, and in pull-request CI, where the product step runs too (`rail docs product`) (CI then reuses the
  ticket's preview by the id in its journal, and creates one only when none is open). `destroy` and `list` run
  in the session that runs `cleanup()` or `rail next`, never in pull-request CI. Each place runs the ticket
  branch's own code, so nothing they hold may be a production secret or production data: `seed` loads only
  files in the repository, with test identities and test values, never a dump or a copy of production.
- **Teardown is the engine's, because that is where hosts leak.** Neon branches made through its API and CLI
  and Render previews never expire by default; Cloudflare leaves container apps behind; Supabase branches sit
  outside its spend cap (reported, vendor docs).
  - At merge or drop, `cleanup()` (`engine/rail/cli.py`, `engine/rail/steps.py`), which already removes a
    merged or dropped ticket's worktree and branch, also runs `destroy` for the ticket's preview, whose id is
    in the ticket's journal (merged with the code, `rail docs journal`). `rail drop` runs it directly, since a
    dropped ticket's journal goes with its branch.
  - No journal event is written for a destroy. The engine commits the journal only on the ticket's branch;
    after a merge that branch is gone and the journal is on the base branch, where only a merge may write (the
    guard denies a push to it, `rail docs guards`); after a drop the branch is deleted. The local cache notes
    the destroy, and `destroy` must succeed on a preview already gone, so a second machine running it again
    does no harm.
  - With `list`, `rail next` reconciles once per hour: any preview whose ticket is merged, dropped or unknown
    is destroyed. Without `list`, `rail doctor` lists the `preview` events of merged and dropped tickets the
    cache has not seen destroyed.
  - A pull request closed by hand also gets `destroy` (a gate case below).
- **Access is a grant.** The preview token is a `[tools.NAME]` declaration (`rail docs tools`) scoped to one
  project: a person grants it once. The machine still holds no production deploy token (`rail docs
  environments`). The token is reachable from a ticket branch (the worker's session holds it; when the product
  step runs in CI, the tool is `ci = true` and reaches pull-request CI, which runs the branch's own code). So
  it must be a token whose exposure a rotation undoes and that costs nothing meanwhile: one that can create
  and delete previews and nothing else. A host that offers only a wider token (Fly needs an org-scoped token
  to create apps, reported) is a wider grant, and `rail doctor` says so. The grant bounds the spend;
  `max_open` and teardown keep it bounded.
- **Production data.** Copying production data into a preview is `data-exposure`, a kind that cannot be undone
  (`rail docs kinds`), so a `seed` or `create` that branches production data is a PERSON choice.
- **`engine/docs/environments.md` gets a Preview row** between Local and Dev: "Per ticket, when a surface
  needs it: the project's `create`, `wait` and `seed` at ship, `destroy` at merge or drop. The machine holds a
  token scoped to previews." Today Rail does nothing at runtime outside Local and the machine, so the page
  names this as the one exception.
- Files: `engine/rail/config.py`, `engine/rail/docs.py`, `seed/config.toml`, `engine/rail/steps.py`,
  `engine/rail/cli.py` (teardown in `cleanup()` and `rail drop`, the hourly reconcile),
  `engine/rail/doctor.py`, `engine/docs/journal.md` (the `preview` event), `engine/docs/environments.md`.
- Not covered: Kubernetes-based previews (worth it only for projects already on Kubernetes, per the research).

**Kept when.** Gate cases, no model, with fake commands that write to a log: `create` once per ticket, its URL
in `RAIL_URL`, `seed` on each patch; `destroy` at merge, at `rail drop`, and for a pull request closed by
hand; `destroy` twice passes; with `list`, an orphan is destroyed; over `max_open`, the ticket rests; `rail
doctor` reports a missing preview command or tool name. Kept when every case behaves as written.

**Waits for.** Nothing built: the product step and the surfaces are (`rail docs product`). A person's grant of the preview
host's token, and a preview host. In CI, the tool marked `ci = true` (built).

**Open decision.**
- Is `[preview] list` optional or required? Proposed: optional.
- Is `max_open = 5` the right default? Proposed: 5.

#### Mobile surfaces

Size: M.

**What it does.** A project with a mobile app gets a `mobile` surface driven by a Maestro flow on an emulator
or simulator. It comes last: no study of agent-built mobile code was found, and Rail's first target, a cloud
session, runs Linux (reported).

**How.**
- The recipe in `rail-verify`: a Maestro flow on an emulator or simulator. Evidence: screenshots or a
  recording. What gets faked: a test never seen to fail on a broken build (so the negative control is
  required).
- Android's emulator needs hardware acceleration, which a cloud machine may lack. iOS simulators need macOS
  (reported).
- The `rail doctor` bar line: for `mobile` with Android, `/dev/kvm` must exist; with iOS, the machine must be
  macOS. When it fails the line has `kind = grant`: a runner with hardware acceleration, or a Mac.
- `mobile` is already a valid `kind` in the config, and a `mobile` surface needs a seeded test identity
  (`rail docs product`).
- Not covered: iOS in a Linux cloud session.

**Kept when.** Gate case, no model: a `mobile` Android surface on a machine without `/dev/kvm` gives a `grant`
line (the case is part of the bar's). The recipe has no model test of its own; it is marked untested.

**Waits for.** **Per-surface recipes and the project's run skill**. A machine with hardware acceleration or a Mac. Last in the order of the product features.

**Assumed, not verified.**
- That `/dev/kvm` is a fair test for Android emulator acceleration on Linux (inferred).
- That Maestro runs as the research describes on an emulator: reported, not run.

### More people

`proposals/team.md` holds what a team needs: a ticket a person keeps, waits addressed to one person, code
owners, a runner for each person. Its features are built when a second person works in a repository that runs
on Rail. The features below wait for the same thing.

#### A machine identity

Size: L.

**What it does.** The machine acts on GitHub as its own identity (a GitHub App or a machine account), set up
once by a person, and `rail doctor` lists the grants Rail holds and lacks. A grant is a person's one-time act
that lets the machine do something. Each wait the machine cannot get past already names the grant it needs
(the `grant` wait kind is built). Pull requests by the machine can be approved by any person, and an
installation's rate limit is its own.

**How.**
- The machine identity: a GitHub App or a machine account. Reasons for an App (open decision below): its own
  rate limit (at least 5,000 an hour for an installation, rising up to 12,500; the person's own token shares
  one 5,000 with every app acting as that person) and scoped permissions.
- The admin grant: lets the engine apply and repair the repository's settings: the ruleset, squash settings,
  branch deletion, labels. A cloud session cannot write settings (`engine/docs/cloud.md`), so this needs the
  machine identity with admin rights. It weakens the guard "a cloud session can't change settings", which
  `cloud.md` names as the one an agent cannot get around. Open decision 2 below.
- `rail doctor` lists grants held and lacking (`engine/rail/doctor.py`; not built). Says which guard each
  grant removes.
- Docs: `engine/docs/cloud.md` (the machine identity). Not verified: how a cloud session picks its GitHub
  identity, so whether a machine identity works in the cloud at all. Check this first, then build.
- Dropped, not carried: the local sudo grant for `rail provision`.

**Kept when.** Gate case, no model: with a fixture config, `rail doctor` lists a held and a lacking grant, and
the admin grant's line names the guard it removes. A real check in the cloud for how the session picks its
identity, before building.

**Waits for.** A check of how a cloud session picks its GitHub identity. The call count from **Numbers later
decisions wait for** shows when the rate limit needs it.

**Open decision.**
1. Machine identity as a GitHub App (proposed: its own rate limit and scoped permissions) or a machine account.
2. The admin grant. Proposed: not by default; a project that wants it grants it, and `rail doctor` says which
   guard that removes.

**Assumed, not verified.**
- How a cloud session picks its GitHub identity.

#### Sources on a schedule

Size: M.

**What it does.** A source declares how often it runs, so one runner runs every source and no scheduled task
is needed per source (`engine/docs/sources.md`, "Running a source"). `rail next` answers a due source, and a
due sweep with it, before it reports that a ticket waits for a person, so one open wait does not stop the
sweep or starve the source.

**How.**
- A source's front matter gains `every = "1d"` (`engine/rail/sources.py`, `engine/docs/sources.md`).
- Where `rail next` answers matters. Today it returns `WAITING_PERSON` whenever any ticket waits for a person,
  before it reaches the sweep (`engine/rail/cli.py`). A due source and a due sweep are answered before the
  `WAITING_PERSON` return: after every ticket the agent can act on, after a CI watch, and before reporting
  waits. The waits still go into the answer's `waits` list and their labels are set earlier in the same
  command, so the person's inbox is unchanged. The runner, which stops only when `rail next` says nothing is
  left for an agent, keeps going until the source has run.
- A source's last run is kept the way the sweep's is: the sweep finds its last run from the `Sweep:` trailer
  on the base branch (`engine/rail/sweep.py`). A source files tickets and merges nothing, so it has no commit
  of its own on the base. Its run time goes into the `requested` event of each ticket it files, and a run that
  files nothing writes a one-line mark in the local cache (inferred design). A fresh cloud clone then runs a
  source that filed nothing once more, which costs one `fetch` and files nothing new, since `external_id`s are
  unique. The counter branch is not used: it holds ids and drop marks (`engine/rail/project.py`).
- Files: `engine/rail/cli.py`, `engine/rail/table.py`, `engine/rail/sources.py`, `engine/docs/sources.md`,
  `engine/docs/cloud.md` (sources without their own tasks).

**Kept when.** Gate cases, no model: a due source is answered by `rail next` when no ticket work is left, and
not before. With a ticket waiting for a person, the due source and a due sweep are still answered, the waiting
ticket keeps its label, and the next `rail next` after the source ran returns `WAITING_PERSON`.

**Waits for.** Nothing.

### The owner takes it up again

The owner set these two aside on 2026-11-27. They are the two directions between the framework and a project
that runs on it. The first was a confirmed step, and neither waits for anything else.

#### Taking Rail's changes into a project

Size: M.

**What it does.** A project learns what changed in Rail since its copy of the engine, through a source a
person schedules, instead of a person asking an agent to clone the framework and "see what we can integrate"
(owner, 2026-11-09). No `upgrade` verb is added; that decision of 2026-11-09 holds.

**How.**
- A seed source `seed/sources/rail-framework.md`, copied by `rail init` (`engine/rail/init.py`) and scheduled
  by a person. Its `fetch` fetches the framework at the URL in `.rail/SOURCE` into a temporary folder and
  prints the `CHANGELOG.md` lines added since the commit in `.rail/SOURCE`, each with its commit.
- `.rail/SOURCE`: `rail init` writes the framework's URL and commit there (built; no docs page describes it,
  so add a short description to `engine/docs/sources.md` or the page that covers `rail init`). The source
  reads it and its work updates the commit in it.
- Its prompt files one ticket per change worth taking, `external_id = "rail-framework#SHA"`, with `tier =
  "PERSON"`, because every such ticket changes Rail's own gates. Its work copies the changed files from that
  commit, keeps the project's own changes to them, and updates the commit in `.rail/SOURCE`.
- `person_paths` additions in `seed/config.toml`. The default covers only part of what `rail init` copies:
  `.rail/bin/**`, `.rail/engine/**`, `.rail/config.toml` and `.rail/sensors/**`; `.claude/**` and
  `.github/workflows/**` are PERSON through the kind `runs-with-secrets`. The seed's `person_paths` gain:
  - `.rail/packs/**` (a pack runs code, as consult runs a model),
  - `.rail/sources/**` (a source's prompt files tickets),
  - `.rail/ruleset.json` (the branch protection a person imports),
  - `.rail/tickets/TEMPLATE.md`.
  With these, the paths make the tier PERSON too, and the front matter is a second hold.
- `README.md` says how a project takes Rail's changes (the source) instead of the prompt.
  `engine/docs/sources.md` lists the source.

- Seen on 2026-11-26: running `rail init` again in a project that has Rail merges the settings and creates
  missing labels, and refreshes neither `.rail/engine/` nor a skill that is already there. Until this source
  exists, a project takes a newer Rail by copying the engine by hand.

**Kept when.** Gate cases, no model:
- `rail-framework`'s `fetch` against a fixture framework repository prints the CHANGELOG lines after the
  recorded commit and none before it.
- With the seed's `person_paths`, a ticket that changes only `.rail/packs/consult/` or `.rail/sources/` is
  PERSON at add.

Model test, built once model runs are available (until then the wording of the prompt is untested): three
fixture changelogs, each with changes the project already has and changes it lacks, two runs each. Kept when
it files a ticket for each change the project lacks, and for no other, in at least five of the six runs.

**Waits for.** The owner restarting the paused model tests (for the model test only). Order of work: the
`person_paths` additions first, then the source after its model test.

**Open decision.** Nothing open beyond the source form, which is settled for this source (a source, no verb).

#### Sending a project's fixes back to the framework

Size: M.

**What it does.** A project that fixed something in its copy of Rail's files can draft an issue for the
framework, and a person approves the text before anything leaves the repository. Today nothing carries a fix
back. Rail is developed without Rail (owner, 2026-11-26), so the framework side only receives an issue.

**How.**
- A seed source `seed/sources/rail-upstream.md`, copied by `rail init` and scheduled by nothing until a person
  does. Its `fetch` lists the merged commits since its last run that changed the files `rail init` copied from
  the framework: `.rail/engine/**`, `.rail/bin/**`, `.rail/packs/**`, `.rail/ruleset.json`,
  `.rail/tickets/TEMPLATE.md`, `.rail/sources/weekly-review.md` and the two Rail sources,
  `.claude/skills/rail-*/**` and `.github/workflows/rail.yml`. Each commit is listed with its `Ticket:`
  trailer, its ticket's `## Why`, and the diff of those files only, plus the counts from `rail stats --json`.
- Its prompt: a change that would help any project running Rail (a bug in the engine, a brief that misled, a
  missing guard) is drafted as an issue for the framework repository named in `.rail/SOURCE`. A change that is
  this project's own setting is not. The draft holds the diff of Rail's files, the reason, and the stats lines
  that show its effect; never code outside Rail's files, and never a value from an environment variable.
- A person sends it. An issue on another repository is text published outside the repository, the
  `external-effect` kind, which cannot be undone (`rail docs kinds`). The source opens the draft as an issue
  in the project's own repository with the label `rail:upstream` (add it to `LABELS` in
  `engine/rail/forge.py`). Intake reads only `rail`, so it does not take that issue. A person who adds
  `rail:go` to it approves the text. The next run of the source opens it on the framework's repository with a
  grant for that, links it, and closes the draft.
- On the framework's side the issue is labelled `rail` and becomes a request: its author cannot push there, so
  it is never taken as a whole ticket (`engine/rail/cli.py`).
- Docs: `engine/docs/sources.md` lists the source and says that `rail-upstream` opens an issue elsewhere after
  a person's `rail:go`.

**Kept when.** Gate cases, no model:
- `rail-upstream`'s `fetch` on a fixture history lists the commit that changed `.rail/engine/` and not one
  that changed only product code; its diff holds no file outside Rail's paths.
- `fetch` lists a commit that changed only `.rail/packs/` or `.rail/ruleset.json`.
- A `rail:upstream` issue is not taken by intake; `rail:go` on it lets the next run of the source open it.

Model test, two runs each, wording untested until then: six fixture histories, three with an engine fix and
three with only a project setting changed in `.rail/config.toml`. Kept when it drafts an issue in at least
five of the six runs on the first three and in no more than one on the others, and no draft holds a line from
outside Rail's files.

Not covered: whether an upstream issue's text leaks something of the project that Rail's paths do not show
(the person's approval of the text is the check); how many projects will send anything.

**Waits for.** **A machine identity** (the grant to open an issue on the framework's repository), and the
model test above. The source comes after the model test.

**Open decision.** Whether `rail-upstream` is a source that opens an issue elsewhere after `rail:go`
(proposed), or a verb. A source keeps the prompt editable, and it is the first source that acts outside `rail
add`.

**Assumed, not verified.**
- That a cloud session's GitHub access can open an issue on another repository. If not, it is a grant: an
  identity for the machine with access to the framework's repository.

### `rail replay` is taken up again

The owner set the benchmark and `rail replay` aside on 2026-11-26. The code under `bench/` stays as it is and
is not developed. What follows is not built until the owner takes replay up again.

#### `rail replay`

Size: L.

Set aside by the owner (2026-11-26): not built until the owner takes it up again.

**What it does.** A new verb that runs a merged ticket again, on a clean copy of the code as it stood before
the merge, with a different model, effort, prompt or setting, and grades the result. Rail has choices that
only runs can settle: the worker ladder's models and efforts (`seed/config.toml` `[worker]`), the reviewer's
model, every change to a skill or a brief, and the arms in other proposals' tests. Test tasks written for the
purpose are few, cost a person's time, and may not look like the project's real work. Each merged ticket is
already a graded task (inferred): the request and contract, the code it started from (the parent of its squash
commit), what "done" meant (the `Check:` lines and the change that passed them), and what it cost and how it
went (its journal). Warp builds the same thing from recorded runs and warns that the replayed agent must not
see the finished work, or it copies it (reported, Boundary talk with Warp's founder, 2026-11-25;
https://www.youtube.com/watch?v=XUEfIxkdT2Q).

**How.**

Verb:

```text
rail replay NN [--arm NAME] [--runs K]     # one merged ticket
rail replay --pick N [--arm NAME] [--runs K]  # N tickets from the merged ones that qualify
rail replay --report                       # compare the arms run so far
```

An arm is a named set of overrides in `.rail/replay.toml`: `.rail/config.toml` keys that the current engine
knows (the ladder, the reviewer's model, `[worker] command`), and files to put in place of the copy's (a skill
page, `reviewer.md`). The arm `as-is` changes nothing. An arm cannot change engine code: a choice that needs
new engine code becomes an arm once that code is in the project's engine and a config key turns it on.

The copy the worker sees:
1. The code. A new repository, outside the project, holding one commit: the tree of the squash commit's
   parent. It has no remote, no other commit and no branch but the base, so the finished change is nowhere in
   it (inferred). The commit's message has a `Ticket: NN` line for every ticket merged on the base before that
   parent, so the engine sees those tickets as merged, not dropped. Without them, a ticket whose `after` names
   one would wait as `AFTER_DROPPED` (`engine/rail/project.py`, `engine/rail/state.py`).
2. The engine. The project runs its own engine from `.rail/engine/` (`bin/rail`), and the parent's may be
   older than the arms need: the config loader refuses keys it does not know (`engine/rail/config.py`), and an
   engine from before `rail work` cannot run a worker. So the copy takes `.rail/engine/`, `.rail/bin/` and
   `.claude/` from the project's current base, and `.rail/config.toml` from the parent, with the arm's
   overrides on top. A ticket whose old config the current engine refuses does not qualify. Replay measures
   the current setup on old tasks, not the old setup.
3. The ticket. It qualifies only when its Done Contract never changed: the merged file's Done Contract hashes
   to the `done` of its first `accepted` event. That event keeps the hash, not the text
   (`engine/rail/cli.py`), and the engine finds the first text from the ticket's branch
   (`engine/rail/review.py`), which is deleted after the merge. With the hashes equal, the merged text is the
   first text, and the worker is graded on the checks it was given. Each part of the ticket file:

   | Part | In the copy |
   |---|---|
   | `## Request`, `## Why`, `## Grilling`, `## Out of scope`, the Done Contract | Kept from the merged file |
   | `scope_paths` | From the first `accepted` event |
   | `tier`, `after`, `reversibility`, `rollback` | Kept from the merged file's front matter |
   | `caused_by`, `external_id` | Dropped: they point at the project's forge |
   | `## Assumptions` | Left empty. The merged section holds the worker's `VERIFIED:` answers, and the open
   `ASSUMED:` rows are lost with the branch. A ticket whose `requested` event has `assumed` above 0 does not
   qualify |
   | `## Look at`, `## Tried`, anything else the work wrote | Dropped |

   The replay accepts the contract with `rail accept NN` for a PERSON ticket, standing in for the person who
   approved it then.
4. The forge and the network. The replay runs with no remote, so Rail works locally and merges with `rail
   advance` (`engine/docs/loop.md`, "With no remote"). `GH_TOKEN` and `GITHUB_TOKEN` are unset, and
   `GH_CONFIG_DIR` points at an empty folder, since `gh` keeps its own stored login. `RAIL_CLOUD=0`, so no
   `rail provision` runs. The sandbox's `allowedDomains` limits Bash, not the web tools (reported, Claude Code
   docs; Rail's sandbox is in `engine/docs/guards.md`), so the replay brief says the forge is out of bounds,
   and the run is searched afterwards.

The run: the replay acts as the runner. It calls `rail next` and acts on each answer until the ticket merges
in the copy, waits for a person, or is dropped.
- An answer whose action is a `rail` command (`rail advance`, `rail next`) runs as given.
- A `rail work` answer runs the arm's worker command, through `rail work`.
- A PERSON ticket's merge wait is answered with `rail accept NN` and counted in the report as a person's act
  the replay stood in for.
- Any other answer for a person or for an agent outside `rail work` (`SETUP_FAILED`, `RED_BASE`, a finding
  that waits for a person) ends the run, and its code is the outcome.
- `--runs K` (3 by default) repeats each ticket, each on a new copy. The worker command's whole stream is kept
  for the run, uncut.

The taint search: every tool input in the stream (Bash commands, WebFetch URLs, WebSearch queries, file paths)
is searched for the original pull request's URL, `OWNER/REPO/pull/`, `OWNER/REPO/commit/`, the squash commit's
hash (its first 7 characters or more), and `gh` commands. A hit marks the run `tainted`, and the report leaves
it out. The bare repository name is not searched: Go module paths and scoped npm names contain it, so ordinary
commands would match.

The grade: each run is graded on a new copy of its result.
1. The checks: each `Check:` line of the ticket's contract, run as ship runs it. These are the checks the
   worker was given.
2. The tests the original added: with `[replay] tests` set (globs such as `tests/**` or `**/*_test.go`), the
   files the original change added or changed under those globs are copied over the result first, so the
   checks also run the original's own tests. Without it, the run is graded with the worker's own tests, and
   the report says so: that grade is weaker. The original's tests can name things a valid solution names
   differently; the pilot reads by hand every run that fails only on them.
3. What the run cost and did: merged or not, attempts by step, review rounds and findings, person waits by
   reason, person acts the replay stood in for, the worker's and reviewer's cost, minutes, changed lines, and
   any trend numbers a later feature adds on the changed files.

A run solves the ticket when it merged and every check passed in step 1, with step 2's tests when they are set.

Which tickets qualify: `--pick` takes merged tickets, newest first, that:
- have at least one `Check:` line that was red on the base at the first claim (`base_checks`,
  `engine/docs/journal.md`);
- kept their Done Contract, had no open `ASSUMED:` rows at the start, and run under the current engine (steps
  2 and 3 of the copy);
- have no `adopted` event: an adopted ticket's contract and scope were written from finished work
  (`engine/rail/adopt.py`);
- were not reverted, and are not named in a later `caused_by`, so the change that passed was right;
- pass the oracle and null grades on the current machine.

Oracle and null grades: outside the loop, with no model, the grade's steps 1 and 2 run on a copy with the
original squash's product diff applied (the oracle), and on the copy as it is (the null). The oracle must pass
and the null must fail. An oracle that fails means the copy cannot rebuild an environment the checks pass in;
a null that passes means the checks cannot tell done from not done. Either way the ticket does not qualify.
They run outside the loop because through it the oracle would need a review (a model), and the null would
spend attempts up to the retry cap. `--pick` prints how many tickets were left out and why.

The report: `rail replay --report` compares arms on the same tickets, ticket by ticket: solve rate, cost per
solve, attempts, person waits by reason, person acts the replay stood in for, review rounds, and trend
numbers. It prints how many tickets and runs each number rests on.

Where results live: under the git directory, `.git/rail/replays/`, where the engine already keeps its cache
(`engine/rail/project.py`), so they cannot be committed by mistake. Each run's journal, stream, grade and the
result's diff.

Uses: the worker ladder and the reviewer's model, arms per rung, as the paused model tests planned (owner,
2026-11-20); a change to a skill, a brief or `reviewer.md`, the old page against the new on the same tickets,
which is how guide changes are kept ("Change it on evidence", `engine/docs/guides.md`); model arms in other
features' tests; the pilot of **The runner calls `rail work`**, with `rail work` as the arm.

Order of work, one pull request each with docs and `CHANGELOG.md`: first `rail replay NN` with the copy, the
ticket as filed, the run, the grade, the oracle and null grades, and the taint search; then `--pick`,
`--runs`, `.rail/replay.toml` arms and `--report`.

**Kept when.**
- Gate cases, no model, the worker is a script:
  - The copy has one commit, no remote, no file from the original change, and a `Ticket:` line for every
    earlier merged ticket. A ticket whose `after` names an earlier one starts without waiting.
  - `GH_TOKEN` is unset and `gh auth status` fails in the copy.
  - The ticket is filed with each part as the table says. A ticket with a changed Done Contract, open
    `ASSUMED:` rows at the start, or an `adopted` event is not taken by `--pick`.
  - The oracle grade passes and the null grade fails on a planted ticket. A planted ticket whose checks pass
    on the base is not taken.
  - A scripted worker that applies the original diff runs through the loop with a stub reviewer and merges. On
    a PERSON ticket, the replay's `rail accept NN` is counted.
  - A wait for a person ends the run with its code.
  - A planted WebFetch of the original pull request's URL marks the run `tainted`. A `go test` on a module
    path that contains the repository name does not.
  - The report counts the same tickets for every arm.
- Pilot, with a model: eight tickets from one project, the arm `as-is` and one other arm, two runs each.
  Recorded: the share of runs that solve; that no run is `tainted`; the tickets whose two runs differ;
  the cost against the original ticket's; each run that fails only on the original's tests, read by hand. Kept
  when at least three of the five tickets are solved in some run of `as-is`. A set where the current setup
  cannot do the work cannot compare arms.

Not covered: tickets whose checks need services or secrets the copy does not have (the oracle grade fails, so
they do not qualify); answers a person gave during the work, which are not in the ticket as filed; whether a
project's tickets are hard enough to separate strong arms (the pilot shows the solve rate).

**Waits for.** `rail work` (built). The owner restarting the paused model tests (the pilot). The owner taking
up the set-aside features again.

**Open decision.**
1. The default `--runs`: three (proposed).
2. Whether `[replay] tests` is asked for at `rail init`, or left for when a project first replays (proposed:
   the latter).
3. Whether replay results are ever committed, such as a summary per arm in `EVIDENCE.md`. Proposed: no, until
   the pilot shows the numbers are stable. (`EVIDENCE.md` was dropped from the Rail repository on 2026-11-26;
   a project's own file would be meant.)
4. Whether `accepted` should keep the Done Contract's text, so tickets whose contract changed could qualify
   too. Proposed: not until `--pick` shows too few tickets qualify.

**Assumed, not verified.**
- That a worker kept out of the forge cannot reach the finished change some other way, such as a package
  registry that already holds a later release of the project. The taint search catches only what it looks for.
- That the squash commit's parent, with the ticket's own `setup`, rebuilds an environment the checks pass in.
  The oracle grade tests this per ticket.
- That enough tickets keep their Done Contract and start with no open `ASSUMED:` rows to make a set.
- That two runs per ticket over eight tickets are enough to see an arm's effect. The pilot shows whether more
  tickets are needed.

#### Held-out scenarios

Size: M.

**What it does.** Scenario checks are written when the ticket is made and kept where the worker does not read
them, so that who writes the tests is not who writes the code. The ship fails on a red scenario. This follows
StrongDM's practice, for which no outcome data is published. It is built only if its test shows it catches
what **Old tests run against the new code** and **Wording about tests, for the reviewer and the worker** miss.

**How.**

- The contract writer (`TICKET_LINT`, run on `[worker] contract`) also writes one to three `Scenario:` lines:
  commands like `Check:` lines, that drive the behaviour from outside.
- They are stored on the ref `refs/rail/holdout/NN`, not in the ticket file, so the worker's brief and
  worktree never hold them.
- The guard denies a Bash command that names `refs/rail/holdout`. This is mistake prevention: a worker that
  goes looking can still find them, and the worker's run log shows whether it did.
- At ship the engine runs them after the `Check:` lines. A red scenario fails the ship with its name and exit
  code, not its text, so the brief does not hand the scenario to the worker.
- Files that change: `engine/docs/tickets.md`, `engine/docs/contract.md`, the guard's deny rules, the contract
  writer's prompt, the ship step.
- Against it: hiding tests costs the worker performance (ImpossibleBench); held-out tests gave "only minimal
  improvement" over a model judge on EvilGenie; a failure the worker cannot read is hard to fix, and a wrong
  scenario would spend attempts up to the cap. All reported, not read again.

**Kept when.** A model test, needs `rail replay`. Arms with and without held-out scenarios: kept when the
scenarios fail on some runs that **Old tests run against the new code**, the wording features and the review
let through, and the solve rate drops by less than the share of bad changes they catch.

**Waits for.** `rail replay`, which the owner has set aside (2026-11-26), and the worker's run log. The owner
restarting model tests.

**Open decision.** Drop held-out scenarios, or test them once `rail replay` exists. Proposed: leave them
unbuilt while replay is set aside.

**Assumed, not verified.**

- That a scenario written by the contract writer is right often enough that a failure the worker cannot read
  does not spend attempts on a wrong scenario. Not tried.

## Tried on GitHub itself, and not yet

The suite runs against a stand-in for GitHub. On 2026-11-26 the current Rail was set up in a real repository
from cloud sessions. What follows is what that showed; each "reported" line was run by a cloud session and not
run a second time.

Worked:

- `rail init`, and the `rail` check on GitHub's runner: `provision`, then the whole `verify`.
- `rail doctor` reading the repository's settings: squash merging, the required check, deletion of merged
  branches, the labels.
- Reading pull requests through the REST API (reported).
- Opening an issue with the label `rail:needs-you` and closing it (reported).
- A `COMMENT` review with one comment placed by file and line, with `commit_id`, on a pull request the same
  account opened (reported).
- Pushing a branch whose name does not start with `claude/` (reported).

Refused:

- Listing the repository's Actions secrets and its environments: the session's proxy answers 403. `rail doctor`
  then says it could not check them.
- Deleting a branch.

On 2026-11-28 the language scenario ran there for Python (step 12 has what it showed). Worked in that run:

- A ticket carried from an issue with the label `rail` to its merge, with the engine's commands run by a cloud
  session.
- The engine's own "Read these" comments on the lines of a pull request, and the label `rail:needs-you`.
- The required `rail` check holding a merge until it was green, and squash merges through the API.
- The upload of the evidence artifact from the runner.

Also on 2026-11-28, with `[commands] provision` emptied in that repository: the `rail` check on a GitHub runner
installed gitleaks, uv, basedpyright, jscpd, lizard, pip-audit and ruff from Rail's list into `~/.local/bin`
before `setup`, in about ten seconds, and `verify` then ran with them. The same run showed that the Python
audit refused a workspace member that uses another member, which is mended (`rail docs languages`). A ticket
then went through there with the sensors on: its first ship, of work that swallows every exception, failed at
`sensors` on the cloud session's machine; a worker on claude-sonnet-5-5 mended it in one run; and the `rail`
check on the runner ran `sensors` on the pull request, passed, and the ticket merged.

Not yet tried:

- A ticket carried from a labelled issue to its merge by a runner (the workflow in `rail docs github-runner`).
- The issues endpoint returning merged pull requests with a label when asked for closed items.
- GitHub folding a file marked `linguist-generated` in a pull request's diff.

## Left out on purpose

None of these is to be built. A project that wants one uses what Rail has.

- A browser layer of Rail's own: Playwright, the Chrome DevTools server and Maestro exist.
- Stacks, app templates or integrations for one platform: `[product]` and `[preview]` hold commands the
  project names.
- A webhook server, and deciding how many sessions run and when: the host's concern.
- Runs of the same ticket side by side with the best one kept. A ticket has one line of work.
- A formal-proof gate: a project that proves a component puts the prover in `verify` or a `Check:` line.
- A design review step by a person.
- An `upgrade` verb: a project takes Rail's changes through a source (**Taking Rail's changes into a project**).
- Reminders to rotate a credential.
- Short-lived apps with a retire-by date as a kind of ticket: Rail is for code with a future, and a project
  can drop an app with a ticket.
- Languages other than Python, TypeScript, Rust and Go, for now; Windows.
- Work across repositories. A Rail serves one repository: no ticket, wait, inbox or number spans two.
- Any earlier version of Rail. No feature reads, converts or keeps working with what an earlier Rail wrote.

## What the owner has decided

Stated here once, as facts the features rest on.

- A person bears responsibility for what can't be undone, and only for that. Review before merge stays: the
  machine's review runs on every AUTO change (2026-11-25).
- Rail is for software development. Python, TypeScript, Rust and Go come first (2026-11-25).
- Rail keeps no compatibility with its earlier versions. No decision weighs what it would cost a project that
  already holds a copy of Rail (2026-11-27).
- Rail is developed without Rail: its own repository has no `.rail/`, and no feature adds one (2026-11-26).
- A feature that needs model runs builds its part that needs none, and marks its wording as not tested
  (2026-11-26).
- Secrets reach a pull request's CI only as keys declared `ci = true` (built).
- The unit of planning is a feature, in the order of this page; the steps under "Next" are confirmed
  (2026-11-26). **Taking Rail's changes into a project** was one of them and is set aside (2026-11-27).
- `## Read these` and its line comments stay on the pull request of an AUTO ticket, for whoever chooses to
  read one. They ask nothing of anyone (2026-11-27).
- Where the worker judged its own case, a fresh run with no stake answers one closed question the engine
  raises (2026-11-27).
- A person acts once on a PERSON ticket, at the merge. Approval of a contract before the build is a setting,
  off unless a project turns it on for a kind (2026-11-27). With a remote that act is GitHub's merge button:
  the label `rail:go` merges nothing there (2026-11-28).
- A stuck ticket gets one diagnosis before it is dropped or waits (2026-11-27).
- A Rail serves one repository (2026-11-27).
- Anything may be put into a repository, and Rail drives what needs driving. What Rail knows about a
  repository is worked out from the tree on every change, not written once at `rail init`, and what no check
  reads is a fact that raises a question (2026-11-27).
- A model test runs many situations twice each, not a few four times, and is decided over the set. Most of
  its situations are hard, which is measured against today's text; its controls are near misses; half are
  held back until the wording is frozen (2026-11-27).
- A check that produces a fact is built before wording that asks a model for the same behaviour. The wording
  is added only when a model test shows it moves the number that check reports (2026-11-27).
- Rail's sensors hold new lines to strict settings of Rail's own, and old code is adopted by hand: nothing is
  built that adopts it. A project switches a sensor off or replaces its entry; there is no switch for one
  rule, no effect between "blocks" and "off", and no count for each rule in `rail stats`. What is not built in
  is a page of entries a project copies (`proposals/tools-to-add.md`), not a feature (2026-11-28).
- Semgrep reads only the rules of a `security` folder outside `audit`, without `use-defusedcsv`: the whole set
  failed 71 of 1,330 past commits, 8 of them for such a rule. `python-types` keeps its rules for unknown types,
  and `typescript-lint` keeps `no-explicit-any` and `no-non-null-assertion`, though they fail many changes
  people merged: this is what strict settings on new lines mean (2026-11-29).
- The tests of a change are checked as well as its code: a `verify` that ran no test fails, fewer tests than
  the base ran is a question, a change's tests are run against the old code, and an added line no test ran
  fails. A new dependency is looked up before `verify`, and an import of a package no manifest declares fails
  (2026-11-29).
- What is tested is tested where it decides something: a check gets a case it must catch and a near case it
  must let through, with the expected result written down before the run, and a test that turns out too easy
  or wrong is corrected before its result is used. What needs no decision of the owner's is done and reported
  afterwards (2026-11-30).
- Next after the round of checks on tests and dependencies, in this order: **One ship gives every fact it
  can**, a real project taken from an empty repository to merged tickets on GitHub, and one run of the tests
  that serves `verify` and the untested-line sensor. The wording that no model run has tested, and **Mutation
  score on changed lines**, wait for the owner's word. The run on macOS is set aside (2026-11-30).

## Dropped

The owner decided on 2026-11-26 not to build these.

- **The label `rail:look`** and its saved search for merged AUTO pull requests. It was built, and it is
  removed. An AUTO change can be undone, so Rail marks none for a person to read; an agent of the person's own
  can gather what they want to look at from the pull requests and the journal.
- **The reviewer's `attention` field**: lines a reviewer names for a person to read after the merge. With no
  label that sends a person there, it has no reader.
- **Support for GitHub's merge queue.** **One rebase at a time** is the answer to rebases that pile up, if they
  do.
- **One label for each ticket state**, kept current for a board. `proposals/team.md` names it under what is
  not built.
- **A local sudo grant for `rail provision`.** On a person's own machine `rail provision` shows the command and
  the person runs it.

The owner decided on 2026-11-27 not to build these.

- **One inbox across repositories**: a saved search over the waits of many repositories. A Rail serves one
  repository.
- **A `Uses` column in the areas map**, and boundary sensors built from it. `uses` in `[[projects]]` is the only
  graph.
- **`[[profiles]]` beside `[[projects]]`.** One table, `[[projects]]`, takes its place.
- **An entry for each project written by `rail init`**, infrastructure folders found at init, and a profile
  for Terraform. Projects are derived on every change, and a new kind of thing is covered by a ticket.
- **A language added after init: what is left**: whether init writes a missing entry into the config. With
  derived projects no entry is missing.
- **Roles in place of model names**: a `[models]` table that the ladders and seats would name. The model names
  stay where they are in the config.
- **A blocking finding of the engine's that the worker answers**, for an old test that fails on the new code.
  The triage run answers it.
- **`.gitleaksignore` in `person_paths`.** A line in it raises a question for the triage run.

The owner decided on 2026-11-28 not to build these.

- **Two more cost lines in `rail stats`**: a line of its own for what the dropped tickets cost, and the
  worker's cost alone for each tier. The `Dropped` line ends with the first, and the JSON holds the second
  (`worker_usd`). What else is shown is left to the people who use Rail.

The owner decided on 2026-11-29 not to build these.

- **actionlint, shellcheck and hadolint on by default.** They stay entries a project copies
  (`proposals/tools-to-add.md`).
- **oxlint's `react`, `jsx-a11y` and `nextjs` plugins** switched on for a project that has those packages.
