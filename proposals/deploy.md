# Rail for a product that is deployed: what could be built

This page is a proposal. None of it is implemented, and none of it was tried on a real deployment. It lists what
a product that runs somewhere (a service on a host, a site with previews) would miss in Rail today, how each
piece could be built, and what it would cost in complexity. Status: written 2026-12-07 from the engine's docs
and code. The gate cases named below could run against stand-ins; the one test that matters, a real deploy with
a real rollback, needs a host account and a person's grants, so it has not been run.

## What a product that is deployed misses

Rail stops at the development environment. A merged change is deployed to dev by the project's own pipeline and
checked there by a smoke check, and a failure files an issue (`rail docs environments`). Prod is a person's act:
a person decides when users get a change and does it. So every change, however small and however easy to undo,
waits for a person before users see it.

That is the bottleneck a large study of 500,000 GitHub developers found (NBER working paper w35275): autonomous
agents raised commits by 240% and releases by only about 30%. The authors read this as a queue of people later
in the chain (observational; reported). A product that wants its agents' work to reach users has two pieces
missing: a release that Rail decides and records, and the surroundings that make a release safe to automate
(a rollback, checks that read prod and never write to it, grants, numbers, previews).

The rule these pieces rest on: what cannot be undone is a person's responsibility; what can be undone needs no
person to approve it. Rail decides when to release, because only Rail has the record of what each merged
ticket did and which kinds of harm it holds. The project's own deploy pipeline (CD) carries the release out,
because deployment differs for every project and because the prod secrets stay with CD and never with Rail.

## 1. Release tickets

**What it does.** Rail offers, decides and records each release to prod; CD carries it out. A release that can
be undone needs no person. One that cannot be undone waits for a person's approval.

**How it could be built.**

- **A release is a ticket of its own**, as the sweep is: it changes only its journal summary, and its squash
  commit carries a trailer, `Release: <sha>`, naming the commit it released. The trailer marks where the next
  release starts. It is a trailer and not a git tag because a cloud session refuses tag pushes. The ticket's
  `kind` field takes the value `release`, beside `revert`.
- **When it is offered.** `rail next` offers a release when no ticket work is waiting and the base branch holds
  at least `[release] after` merged tickets since the last `Release:` trailer. A person can run `rail release`
  at any time. The candidate is the base branch's tip, provided that it has been there for `soak_minutes` (so
  the dev deploy and its smoke check ran), that no open issue labelled `rail` starts with `Commit:` for a commit
  in the range (a failed dev smoke check), and that no `rail:stop` brake is open. Otherwise the release rests,
  and the answer says why.
- **Its contract is built in**: the kind, the range, and the list of tickets in it with their tiers and kinds.
  Its one check is the release check.
- **Config.** An empty `command` means Rail does not release, and prod stays a person's act as it is today. A
  person approves the `[release]` table, since the config file is among the paths that make a ticket PERSON.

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

- **Its tier** is AUTO when the release can be undone and PERSON otherwise:

| PERSON when | Why |
|---|---|
| `reversible = false` for the project | A published library version or an app store build: others already have it |
| A ticket in the range holds a kind that takes effect at release: `data-loss`, `data-shape`, `data-exposure`, `external-effect`, `access`, `infrastructure` (`rail docs kinds`) | Prod data and prod users meet it now; a rollback restores the code, not the data or the effect |
| `drill_days = 0` (drills off) and no real rollback has passed | With drills off, "can be undone" is a claim nobody has run |

- **The tier comes from the range's kinds.** A ticket's kinds are in its journal: the `accepted` event's kinds,
  each `tier_raised` event, and the kinds of its review runs. The release takes the union over the range, read
  from the base branch, where merged tickets' journals are. A kind that takes effect at push or merge only
  (`controls`, `money`, `licence`) does not make a release PERSON, because its effect was earlier and its
  ticket was PERSON then. `runs-with-secrets` does when the range changes the deploy workflow or a dependency
  whose build scripts the prod build runs, since that code meets the prod secrets now. The release brief lists
  each PERSON reason with the tickets and kinds behind it.
- **A PERSON release** waits for the person's approval (`rail accept NN` or the label `rail:go`) whatever the
  project's setting for approving contracts, because the release is where its kinds take effect. After the
  approval the engine runs it, and its merge is the engine's. This is the one ticket kind where a PERSON
  ticket's merge is not a person's: the merge only records what happened, and the person's act was the
  approval. The merge rule has to say so for this kind, and the docs too.
- **What the engine runs**, in order: first `command` with `RAIL_RELEASE_SHA` set to the candidate (a failure
  stops here and counts as a failed step with the usual retry budget; nothing reached prod, or CD's own failure
  left the old version, which `check` confirms). Then `check`; on a pass the ticket merges with the `Release:`
  trailer. On a failed `check`, the failure path in section 2.
- **The check is read-only.** It must not write prod data or send anything (an `external-effect`). A rule alone
  is not a guard, so two things back it. It runs as a read-only identity: the test identity it signs in with,
  if any, has a role that cannot write (a project's own setting, which Rail cannot read, so Rail proves it only
  through the gate case below); without a sign-in it reads public pages and endpoints only. And a gate case
  catches a writing check before it is kept: `check` runs against a local fake prod that records every request,
  and any write method (POST, PUT, PATCH, DELETE) or outbound message fails it. The skill that writes the check
  runs that case on the project's own `check`.
- **Not covered:** canary and percentage rollouts (CD's own); releases of several services in a set order;
  mobile release trains; a project whose prod data a rollback cannot run against (its tickets are `data-shape`
  and its releases PERSON).

**What it would cost.** Large. It adds a ticket kind, a config table, an offer rule, a release ship, trailers,
a new docs page and an exception to the merge rule. Most of it is bookkeeping the engine already does for the
sweep and for reverts; the new risk is the contract with a project's CD.

**What would show it works.** With fake `command`, `check` and `rollback` scripts that record their calls:

- with `after = 1` a merge makes `rail next` offer a release once nothing else waits; with `command` empty
  nothing is offered; `0` turns it off;
- a candidate younger than `soak_minutes`, an open `Commit:` issue in the range or an open `rail:stop` makes it
  rest, with the reason;
- a range of AUTO tickets with no kinds is an AUTO release; a range with a `data-shape` kind, or
  `reversible = false`, or a changed deploy workflow, or `drill_days = 0` with no rollback since, is PERSON with
  that reason; a range whose only kinds are `controls` or `money` is AUTO;
- a PERSON release, once approved, is merged by the engine, and a PERSON ticket of any other kind still waits
  for a person to merge;
- a `check` that sends a POST to the fake prod fails the case, and one that only reads passes;
- a passing release merges with `Release: <sha>`, and the next range starts after it.

A real pilot would run three releases on a service with a deploy API and a rollback, started by
`workflow_dispatch` from a cloud session: one that passes, one with a check made to fail (rolled back, issue
filed), one made PERSON by a `data-shape` ticket (approved, then run). It is kept when each ends as written and
no prod secret was ever in the cloud session's environment. It needs no model, but it needs a host account and
a grant, so a person has to set it up.

**Open decisions.**

- Who releases? Proposed: Rail decides, records and starts the release; CD carries it out and holds the
  secrets. The alternatives are Rail only recording what CD released, or Rail deploying itself.
- When is a release offered? Proposed: after each merge (`after = 1`). The alternatives are after a count of
  merges or on a schedule.

**Assumed, not verified.**

- That the soak time plus the absence of a `Commit:` issue means the dev smoke check passed. The smoke step
  only opens an issue on failure, so a CD that never ran looks the same. A project can make `command` refuse a
  commit that dev has not deployed.
- That library registries cannot truly undo a published version (npm, crates.io and PyPI each restrict
  deleting or reusing one; from general knowledge, not checked). `reversible = false` does not depend on the
  details.

## 2. Rollback and the release issue

**What it does.** When a release's check fails, Rail puts the last released version back, records that, and
files an issue so a fix ticket follows. If the rollback itself fails, prod is in a state the machine cannot
vouch for, and a person is told.

**How it could be built.**

- On a failed `check`, the engine runs `rollback` with `RAIL_RELEASE_SHA` set to the last released commit, then
  runs `check` again.
- **When that passes**, the ticket merges with a `Rolled-back: <sha>` trailer instead of `Release:`, so the next
  release starts from the same place. The engine opens an issue labelled `rail` that starts with
  `Release: <sha>` and holds the check's output and the range. Intake turns an issue that starts with
  `Release:` into a fix ticket, as it does for a dev smoke issue. No release is offered while that issue is
  open.
- **When the rollback or its check fails**, the ticket waits for a person under a new wait, `RELEASE_BROKEN`,
  which carries both outputs. This is the one release wait on an AUTO release: prod broken and not restored is
  harm that is still happening, and no later act of the machine undoes it.

**What it would cost.** Medium: one new wait, two trailers, and a path in the release ship.

**What would show it works.** With fake scripts: a failing check runs `rollback` with the last released commit,
merges with `Rolled-back:`, opens a `Release:` issue that intake turns into a fix ticket, and no release is
offered while it is open; a failing rollback gives `RELEASE_BROKEN` on an AUTO release. The pilot above covers
it on a real host.

**Open decisions.**

- What happens to a rolled-back release? Proposed answer: revert first, as a failed deploy to dev does
  (`rail docs environments`): the engine files revert tickets for the range, and the fix follows from the
  reverts, so the base branch holds nothing that is known to fail in prod. The alternative is one fix ticket
  for the range that keeps the changes on the base branch.
- If the range holds one ticket, the fix ticket's `caused_by` is that ticket. With several tickets, the fix
  ticket's brief lists them and its first task is to find which one broke prod.

## 3. The rollback drill

**What it does.** A release counts as one that can be undone only while its rollback is known to work. So an
AUTO release proves its rollback when the last proof is old. The engine records each `rollback` run that ended
with a passing `check`. When the newest record is older than `drill_days` (default 30), or there is none, the
release does a drill first. A project's first release, with no record, gets the drill on itself.

**How it could be built.**

- The drill runs in this order: release the candidate, run `check`, roll back to the last released commit, run
  `check`, release the candidate again, run `check`. The drill's rollback is the record.
- A drill puts the old version back for the time between two deploys, and the old version then reads data the
  new one wrote meanwhile. This is safe only because of the tier: a range with a `data-shape`, `data-loss` or
  `infrastructure` kind is PERSON, so an AUTO release's range changed no stored shape, and the old version
  reads what the new one wrote.
- So a missing or old record does not make a release PERSON: an AUTO release runs the drill, and the drill
  writes the record. A PERSON release has no drill, because its range may change a stored shape the old
  version cannot read; the person approves it knowing whether the last drill is recent.
- `drill_days = 0` turns drills off: none runs, and a release is PERSON until a real rollback has passed.

**What it would cost.** Small, once rollback exists. The price is paid by the product: two extra deploys on the
first release and after each lapse of `drill_days`.

**What would show it works.** With fake scripts: an AUTO release with no record within `drill_days` runs the
drill in order, and the drill's rollback counts as the record; a PERSON release runs no drill; `drill_days = 0`
with no record makes the release PERSON.

**Open decision.** Run the drill when the last rollback is older than 30 days (proposed), or never, with every
release PERSON until a real rollback has passed?

**Assumed, not verified.** That a drill's brief return to the old version is acceptable for every service that
calls itself reversible.

## 4. Release checks in `rail doctor`

**What it does.** `rail doctor` checks that a release cannot run from a ticket branch with prod secrets, and
names the one-time grants a person must make. The machine still holds no prod secret: `command` starts the
project's deploy through GitHub (a `workflow_dispatch` event, started with
`POST /repos/{owner}/{repo}/actions/workflows/{workflow_id}/dispatches`), and the deploy workflow reads the
prod secrets from a GitHub environment that only that workflow uses.

**How it could be built.**

- A dispatch takes any `ref`, so it could run the deploy workflow from a ticket branch, with that branch's
  workflow file and code. The prod environment's deployment-branch rule must therefore allow the base branch
  only; then a job on any other ref cannot read the environment's secrets. `rail doctor` already reads each
  environment that holds a secret and fails one open to any branch.
- What this adds: the release setup names its deploy environment; `rail doctor` reports a release setup whose
  environment fails that rule as broken; and `rail next` offers no release until it is fixed.
- What a person grants once:
  - the machine's identity may dispatch the deploy workflow (this needs the machine identity in `team.md`);
  - the prod environment's protection lets that dispatch run without a GitHub reviewer, since Rail's tier now
    decides when a person approves. A project that keeps GitHub's required reviewer gets a second approval on
    every release, and every AUTO release then waits there; `rail doctor` reports that state;
  - the deploy workflow file is under `.github/workflows/**`, which the seed lists under the kind
    `runs-with-secrets`, so the machine cannot change what runs with the prod secrets without a person.
- `check` needs only what a user has: the prod URL, and a test identity if the check signs in. That identity is
  a grant like the dev one, not a prod secret, and counts as `access` only if it can do more than a user.

**What it would cost.** Medium: a few reads of GitHub settings in `rail doctor`, and a wait in `rail next`.

**What would show it works.** Against a fake GitHub: a prod environment whose deployment-branch rule allows
more than the base branch makes `rail doctor` report it and `rail next` offer no release; a required reviewer
on the prod environment is reported.

**Assumed, not verified.** That a cloud session's GitHub access may call the dispatch endpoint (the cloud's
list of refusals does not name it, and Rail uses REST for everything else there). The dispatch endpoint and the
environment's deployment-branch rule were not checked against GitHub's own documentation.

## 5. Release numbers in `rail stats`

**What it does.** `rail stats` shows how releases go and how long merged work waits for prod. The time from
merge to prod is the number that shows, in one project, the gap the study above found.

**How it could be built.** `rail stats` reads the `Release:` and `Rolled-back:` trailers and adds: releases by
tier and by PERSON reason; rollbacks; drills; releases broken (`RELEASE_BROKEN`); the time from merge to prod
for each ticket (its squash commit to the `Release:` commit that carried it), with the median and the share
released within a day; and the fix tickets from release issues with their `caused_by`.

**What it would cost.** Small. **What would show it works.** A fixture history with trailers gives the time
from merge to prod.

## 6. Release docs and the read-only check wording

**What it does.** The docs and skill text that describe releasing are written after a real pilot, so they say
what happened and not what was planned. Until then the config and the engine can be built without them.

**What it holds.**

- The environments page: the Prod row says that with `[release] command` set, Rail offers a release after
  merges, starts the project's CD with the commit, runs the release check and rolls back when it fails; a
  release that cannot be undone waits for a person's approval; without the command, releasing is a person's
  act as today. A person's acts become: merging a PERSON ticket, deleting data, handling credentials, and
  approving a release that cannot be undone. "The machine holds no prod secret" stays true.
- A new docs page on releasing, which also says that a PERSON release's merge is the engine's.
- The verify skill: how to write a release check that is read-only, and the fake-prod gate case that proves it.

**What it would cost.** Small. The docs match what the gate cases and the pilot showed; there is no test of
their own.

## 7. Preview environments

**What it does.** A ticket whose surface needs a hosted URL gets a preview made from commands the project
names, and Rail destroys it at merge or drop. Most driving checks run on `localhost`: a cloud session has it,
and GitHub's cloud agent limits its browser to `localhost` by default (reported). A preview is for what
`localhost` cannot give: OAuth redirects, webhooks from third parties, data shared with another service, a
reviewer outside the session. The platform stays the project's choice; Rail would ship no adapter.

**How it could be built.**

```toml
[preview]                                 # read at ship (the product step), at cleanup after merge or drop, by rail doctor
create = ""                               # prints {"id": ..., "url": ...} as JSON; RAIL_TICKET is set
wait = ""                                 # exits 0 once the preview answers; RAIL_PREVIEW_ID is set
seed = ""                                 # loads test data from files in the repository, never from production
destroy = ""                              # removes the preview; must succeed when it is already gone
list = ""                                 # optional: prints the open previews' ids as JSON
max_open = 5                              # previews open at once; a ticket over it rests until one is destroyed
tool = ""                                 # the [tools.NAME] whose token the commands use (rail docs tools)
```

- Hosts compared in research all offer a command or an action output that gives the URL as JSON or on stdout
  (Netlify `deploy --json`, `vercel deploy`, the Fly action's outputs, Neon's action's `db_url`; vendor docs,
  reported). Cloudflare was left out: its current preview command was not settled.
- **The engine creates the preview** at the first ship of a patch that needs it, records a `preview` event (the
  id, the URL, the time) with the step events, and reuses it for later patches of the same ticket, running
  `seed` again.
- **Where the commands run.** `create`, `wait` and `seed` run where the product step runs: in the worker's
  session at ship, and in pull-request CI (which reuses the ticket's preview by the id in its journal, and
  creates one only when none is open). `destroy` and `list` run in the session that cleans up or runs
  `rail next`, never in pull-request CI. Each place runs the ticket branch's own code, so nothing they hold may
  be a production secret or production data: `seed` loads only files in the repository, with test identities
  and test values, never a dump or a copy of production.
- **Teardown is the engine's, because that is where hosts leak.** Neon branches made through its API and CLI
  and Render previews never expire by default; Cloudflare leaves container apps behind; Supabase branches sit
  outside its spend cap (vendor docs, reported).
  - At merge or drop, the cleanup that already removes a ticket's worktree and branch also runs `destroy` for
    the ticket's preview, whose id is in the ticket's journal. `rail drop` runs it directly, since a dropped
    ticket's journal goes with its branch.
  - No journal event is written for a destroy: after a merge the branch is gone and the journal sits on the
    base branch, where only a merge may write; after a drop the branch is deleted. The local cache notes the
    destroy, and `destroy` must succeed on a preview already gone, so a second machine running it again does
    no harm.
  - With `list`, `rail next` reconciles once an hour: any preview whose ticket is merged, dropped or unknown is
    destroyed. Without `list`, `rail doctor` lists the `preview` events of merged and dropped tickets the cache
    has not seen destroyed.
  - A pull request closed by hand also gets `destroy`.
- **Access is a grant.** The preview token is a `[tools.NAME]` declaration scoped to one project, which a
  person grants once. The machine still holds no production deploy token. The token is reachable from a ticket
  branch (the worker's session holds it, and in CI the tool is marked `ci = true`), so it must be one whose
  exposure a rotation undoes and that costs nothing meanwhile: one that can create and delete previews and
  nothing else. A host that offers only a wider token (Fly needs an org-scoped token to create apps, reported)
  is a wider grant, and `rail doctor` says so. The grant bounds the spend; `max_open` and teardown keep it
  bounded.
- **Production data.** Copying production data into a preview is `data-exposure`, a kind that cannot be undone,
  so a `seed` or `create` that branches production data is a PERSON choice.
- **The environments page gets a Preview row** between Local and Dev: per ticket, when a surface needs it, the
  project's `create`, `wait` and `seed` at ship and `destroy` at merge or drop; the machine holds a token
  scoped to previews. Today Rail does nothing at runtime outside Local and the machine, so this is the one
  exception.
- **Not covered:** previews on Kubernetes (worth it only for projects already on Kubernetes, per the research).

**What it would cost.** Large. It is the first place where Rail creates something outside the repository, so
the cost is mostly in leaks and grants: a preview that is never destroyed costs money, and a token that is too
wide is an exposure.

**What would show it works.** With fake commands that write to a log: `create` once per ticket, its URL in
`RAIL_URL`, `seed` on each patch; `destroy` at merge, at `rail drop` and for a pull request closed by hand;
`destroy` twice passes; with `list`, an orphan is destroyed; over `max_open`, the ticket rests; `rail doctor`
reports a missing preview command or tool name. It needs no model. What is not built and needed: a person's
grant of the host's token, and a preview host.

**Open decisions.**

- Is `[preview] list` optional or required? Proposed: optional.
- Is `max_open = 5` the right default? Proposed: 5.

## Suggested order

1. Release tickets with rollback (1, 2), against fake scripts, since they carry the rule that decides what
   waits for a person.
2. The rollback drill (3) and the release numbers (5), which are small once rollback exists.
3. The `rail doctor` checks (4) when the machine identity in `team.md` exists, and the docs (6) after the first
   real pilot.
4. Preview environments (7) when a product has a surface that `localhost` cannot serve. They share nothing with
   releases and can go first or last.
