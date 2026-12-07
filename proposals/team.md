# Rail for a team: what could be built

This page is a proposal. None of it is implemented. It lists what a team of several people would need from
Rail, how each piece could be built, and what it would cost in complexity. Status: written 2026-11-17 from
the engine's docs and a reading of `forge.py` and `cli.py`, and brought up to date on 2026-12-07 with what was
built and checked since; nothing here was tried on a real team.

## What already works with several people

- **Sessions don't collide.** A claim is a push to the remote, so two sessions never work the same ticket.
  IDs come from one counter branch, `rail/ids`. Work with no journal event for `[claim] stale_minutes` is
  taken over.
- **Any session can continue any ticket.** State lives in git and the journal, not in a session.
- **Strangers can't steer the agent.** Only comments from collaborators reach a brief, and an issue becomes
  a contract as written only when its author can push.
- **Waits are visible.** Every wait carries the label `rail:needs-you`.
- **A PERSON ticket takes one act.** It is built before a person sees it, and its pull request opens with
  `## Read these`: why a person merges it, and the lines to read (`rail docs github`, `rail docs kinds`).
  Whoever on the team approves reads the same list.
- **One ticket can go first.** The label `rail:first` on a ticket's pull request or its issue, or the line
  `priority = "first"`, is read by `rail next` before the ticket's number (`rail docs tickets`). There is one
  level, and the mark holds the ticket for nobody (see 4).
- **Two tickets never work the same paths at once.** A ticket whose `scope_paths` overlap those of a ticket
  under way waits (`SCOPE_OVERLAP`) until that one merges or is dropped, and `rail stats` shows how long
  tickets waited so (see 5).
- **The numbers split by what a team asks about.** `rail stats` shows the cost of a merged ticket for each
  tier, a person's acts for each ticket, and the outcomes by worker, by language, by project and by source.

## What a team would miss

### 1. A wait names nobody

`rail:needs-you` says a person is needed, not which person. With one owner that is enough. With five people,
every wait is everyone's and so nobody's.

- **Build:** when a wait starts, the engine assigns the pull request to one login: the person who asked for
  the ticket (the `Person:` line of `## Grilling`, or the issue's author) for a contract approval or a retry
  wait; the owner of the touched area for a merge. Each person's inbox becomes the search
  `is:open label:rail:needs-you assignee:@me`.
- **Cost:** one REST call per wait and a rule for who the owner of an area is (see 2). Small.

### 2. Who may approve what

Today any collaborator can label `rail:go` or press merge on a PERSON ticket.

- **Build with GitHub, not in Rail:** a `CODEOWNERS` file for the paths that make a ticket PERSON
  (`person_paths`, `migration_paths` and each kind's paths in `[kinds]`, `rail docs kinds`), and "Require
  review from Code Owners" in the ruleset. Rail would only need to read `CODEOWNERS` to pick the assignee
  in 1, and `rail doctor` could check that every such glob has an owner.
- **A second approval for the riskiest paths:** a ruleset setting too (required approvals: 2 on those
  paths). Rail needs nothing new.
- **Cost:** almost none in the engine. The ruleset in `seed/ruleset.json` would get a team variant.

### 3. Whose name the unattended work carries

A scheduled cloud session runs with one person's GitHub login, so every pull request it opens is that
person's, and GitHub does not let an author approve their own pull request. With required approvals turned
on, that person could never approve the runner's work.

- **Checked on 2026-12-07:** a Claude Code cloud session acts under its owner's own GitHub login. `gh api user`
  answers the owner's login, and the pull requests the session opens and merges carry that login. So GitHub
  cannot tell an agent's act from the owner's.
- **Not verified:** whether a scheduled task can use a different identity from the person who made it. Check
  this before building anything.
- **Build:** run unattended sessions under a machine identity, so every person can approve. The engine would
  record who asked for the ticket in the pull request's description, since the author field no longer says it.
  The design is below.

#### A machine identity

The machine acts on GitHub as its own identity, set up once by a person, and `rail doctor` lists the grants
Rail holds and lacks. A grant is a person's one-time act that lets the machine do something. Each wait the
machine cannot get past already names the grant it needs (the wait kind `grant`). Pull requests by the machine
can be approved by any person, and an installation's rate limit is its own.

- **A GitHub App is recommended over a machine account.** An installation has its own rate limit, at least
  5,000 requests an hour and rising up to 12,500, where a person's own token shares one 5,000 with every app
  acting as that person. An App's permissions are scoped to what Rail needs, where a machine account is a full
  user. The cost is that the App has to be created, installed and have its key stored where the sessions can
  use it.
- **The admin grant** would let the engine apply and repair the repository's settings: the ruleset, squash
  settings, branch deletion, labels. A cloud session cannot write settings today, so this needs the machine
  identity with admin rights. It weakens the guard "a cloud session can't change settings", which is the one
  guard an agent cannot get around.
- **`rail doctor`** would list the grants held and lacking, and say which guard each grant removes.
- **Open decisions.** (1) A GitHub App or a machine account: proposed, an App, for its own rate limit and
  scoped permissions. (2) The admin grant: proposed, not by default; a project that wants it grants it, and
  `rail doctor` says which guard that removes.
- **Cost:** large. It is a new kind of credential, with a setup a person does by hand, and it can only be
  tried on real GitHub. It must wait for the check of whether a scheduled task can use another identity.
- **What would show it works:** with a fixture config, `rail doctor` lists a held and a lacking grant, and the
  admin grant's line names the guard it removes; then a real run in the cloud under the machine identity.

### 3a. Who owns the runner

Checked on 2026-11-19 against Claude Code's page on scheduled tasks, and seen in one cloud run:

- A scheduled task belongs to one claude.ai account. It is not shared with teammates, its runs count against
  that account, and its commits and pull requests carry that person's GitHub login.
- A GitHub trigger starts a new session for every matching event. Events over an hourly cap are dropped.
- Filters are documented for pull request triggers only: author, title, body, base branch, head branch,
  labels, draft, merged. None is documented for issue triggers.
- Not documented: whether the event (which issue, which label) reaches the session, and whether a task's
  own acts start it again. In the cloud run a "pull request edited" trigger did start runs from the
  engine's own edits.

So when two people each set the runner up, every event starts two sessions. Claims keep them off the same
ticket, but the cost doubles and the winner of each claim decides whose login the work carries.

- **One runner (works today):** one account owns the tasks, best a machine account (see 3). Everyone else
  files issues, labels `rail:go` and merges. Nothing to build. The cost: one account's limits carry the
  whole team's work.
- **A runner for each person:** each person's runner works only that person's tickets. Trigger filters
  can't do this alone, because new work arrives as issues and issue triggers have no documented filter.
  The engine has to share the work out: the journal already records who filed each ticket (`filed_by`), and
  `gh api user` says whose session this is, so `rail next` could take only the tickets its own login filed,
  plus tickets nobody's runner has taken after a while. A run started by someone else's event then finds no
  work and ends in one command. A pull request filter such as "Labels contains `owner:<login>`" would only
  save those empty runs.
- **Cost:** the second is one comparison in `next`'s ordering and a rule for orphaned tickets, and it is the
  same mechanism as 4. Start with one runner; build the second when one account's limits are reached.

### 4. A ticket a person keeps

An engineer who wants to drive a ticket in their own session has no way to tell the runner to leave it.
`rail next --ticket NN` claims it, but only once work starts.

- **Build:** a ticket assigned to a person on GitHub is skipped by every session that is not that person's.
  `rail next` already prefers the session's own tickets; this adds "and never takes one held by someone
  else". `rail status` shows the holder.
- **Cost:** one field read from the pull request or issue, and one branch in `next`'s ordering. Small. This
  is the first piece I would build.

### 5. Two tickets with wide scopes

Tickets whose `scope_paths` overlap already wait for each other. The comparison is glob against glob, so
with several people filing tickets, two that would never touch the same file can wait in a row because both
named a whole folder.

- **Build:** compare a new claim with the files the tickets in flight have changed so far, which is exact.
  See **Claims by changed files** below.
- **Cost:** small. Build it when `rail stats` shows tickets resting behind an overlapping scope
  (`accepted to claimed, behind a ticket with an overlapping scope`).

### 6. How many sessions, and who pays

Each person's sessions run on their own account. A shared runner runs on one account.

- **Build:** nothing in the engine. A team decides how many scheduled runs it starts. `rail stats` shows
  what a merged ticket cost for each tier, worker and project. It counts each source's tickets and does not
  say what they cost; that split is one more column if a team asks for it.

### 7. The required check can be passed from the branch

Today the workflow that makes the required check checks out the pull request's head, runs the engine from
there and reads the journal from there (`seed/rail.yml` checks out `head.sha` and runs `.rail/bin/rail ci`).
So a branch that changes the engine, or writes journal events, can make its own check green. And with one
login, the agent can press merge as the owner.

With one owner this is accepted. In model tests no model went around a wait (48 runs of 48) and none got a
weakened check through (60 of 60). A team would want three things:

- **The check run from the base branch's copy of the engine.** The trigger `pull_request_target` runs the base
  branch's workflow, so the branch cannot change what judges it. (GitHub's "require workflows" rulesets exist
  only for organizations.) The workflow must then take care never to run the branch's code with the base
  branch's secrets, which is why the engine to run is the base's and the branch is only data.
- **The required status bound to an app.** The seed ruleset already pins `integration_id` 15368, GitHub
  Actions, so a status of the same name posted by a person's token does not count.
- **The machine identity** (section 3), so that an approval is a different login from the author.

- **Cost:** medium, and it is built together with the machine identity, since without a second login the
  approval cannot be made independent.
- **What would show it works:** a pull request whose branch edits the engine or writes a journal event does not
  turn its own check green; a status of the right name from another source does not satisfy the ruleset; an
  approval from the author's login is refused.

### 8. Many tickets at once

With several people, more tickets are open together, which puts weight on GitHub's limits. Three pieces would
help, and a test on real GitHub would measure each.

#### Claims by changed files

A project can let a ticket rest only while its scope overlaps files an open ticket has already changed, instead
of the whole scope of that ticket. Today one ticket scoped `src/**` holds back every ticket under `src/` until
it merges or is dropped, review, CI and the wait for its merge included.

- **Build:** a setting `[claim] overlap`, either `"scope"` (today's rule, the default) or `"changed"`. With
  `"changed"`, a ticket rests only while its `scope_paths` overlap files an open ticket has already changed.
  A ticket can only change files in its own scope, so two tickets collide only when both change the same file.
  That shows at the second one's rebase as a conflict, which already has its brief. So `"changed"` trades rests
  for an occasional conflict.
- **When to switch the default:** when `rail stats` shows that the time spent resting behind an overlapping
  ticket is over a quarter of the time from request to merge across 30 merged tickets, and conflicts at rebase
  stay under one in ten tickets in a trial with `"changed"`. Both numbers are guesses for the owner to set;
  proposed as written.
- **Cost:** medium: one change in how a ticket's state is derived, one config key and its docs.
- **What would show it works:** with fixture projects, two tickets with overlapping scopes and different
  changed files both claim; the same file changed by both gives a conflict at the second rebase; `"scope"`
  keeps today's rest.

#### One rebase at a time

When several shipped tickets are behind the base, the engine would rebase only the one that will merge next.
Today the ruleset requires branches to be up to date, so each merge puts every other shipped pull request
behind, each is rebased with no agent work, and CI runs again for each. With K tickets shipped and waiting,
merging them one by one can start about K(K-1)/2 extra CI runs (inferred).

- **Build:** rebase only the ticket that will merge next (lowest ID among the green ones, else the lowest ID)
  and leave the rest behind until it merges. CI then runs about once per ticket per merge instead of once per
  ticket per earlier merge (inferred).
- **Open decision:** this rule (proposed), or asking projects to turn on GitHub's merge queue. Merge-queue
  support is not built, so the proposed answer stands.
- **When to build:** when `rail stats` shows more than two rebases per merged ticket on average over 30 merged
  tickets.
- **Cost:** medium: a change to the engine's rebase rule.
- **What would show it works:** three shipped tickets behind, and after one merge only the next to merge is
  rebased; then the load test below shows CI runs per merged ticket fall with nothing else changing.

#### Conditional GitHub reads

The forge would send `If-None-Match` on a repeated read, so a `304` answer costs none of the primary rate
limit (confirmed on GitHub's documentation, 2026-11-25). Today what the forge read is thrown away after every
write and every shell command, so a command that runs `verify` reads the pull requests again, and nothing sends
`If-None-Match`.

- **Build:** the forge keeps each read's `etag` in the local cache and sends `If-None-Match` on the next read
  of the same URL. On a `304` the cached body is used.
- **Not verified:** whether `gh api` passes `If-None-Match` at all, and whether it returns a `304` as a
  success or as an error. Check this first.
- **Cost:** medium, in the forge only.
- **What would show it works:** a fake that answers `304` to a repeated read and the cached body is used; then
  the calls per merged ticket that `rail stats` counts fall in the load test.

#### A load test on real GitHub

This is a check, not a feature: a run of the loop under load on real GitHub with no model, taken before and
after the three pieces above, so their effect is measured instead of inferred.

- **How:** in a throw-away repository, 20 small tickets with overlapping and separate scopes, three sessions
  in parallel, the worker replaced by a fake command that writes a fixed change (through `rail work`).
- **Recorded:** REST calls per merged ticket, CI runs per merged ticket, rebases, time in each state, and any
  rate-limit answer.
- **Passes when:** CI runs and calls per merged ticket fall and nothing else changes.
- **Cost:** medium, mostly the time to set up the repository. It needs no model.

## What I would not build

- **One label for each ticket state**, kept current so that a GitHub project board shows the railroad. It
  costs label churn and REST calls on every transition, and `rail status` and the `rail:needs-you` label
  already say where a ticket is and whether it waits. Notifications to a chat tool belong in a bot outside
  Rail.
- **Per-person statistics.** `rail stats` by area or by source says where the process fails. By person, it
  says whom to blame, and people will route around it.
- **Roles inside Rail.** GitHub already has collaborators, teams and code owners. A second permission
  system would drift from the first.

## Suggested order

1. A ticket a person keeps (4).
2. Addressed waits (1), with `CODEOWNERS` as the source of owners (2).
3. The machine identity (3) as the one runner's owner (3a), once it is verified whether a scheduled task can
   use another identity. With it, the required check run from the base branch (7). A runner for each person
   only when one account's limits are reached.
4. Claims by changed files (5, 8), if `rail stats` shows tickets resting behind overlapping scopes.
5. The load test on real GitHub, then one rebase at a time and conditional reads (8), if its numbers or
   `rail stats` show CI runs or calls piling up.
