# The bench

The bench takes a model through a chain of parts on one codebase, in one of two arms, and grades every part with
hidden tests the model never sees. The parts come from the SlopCodeBench problem set
(`https://github.com/gabeorlanski/scb-problems`): each problem has ordered checkpoints, each a specification
(`checkpoint_N.md`) and hidden pytest tests, and a later checkpoint extends what the earlier ones built.

- `plain:MODEL[:EFFORT]`: one `claude -p` run per part, in the repository as the last part left it. The prompt is the
  part's specification and one sentence: "Implement this in this repository; write tests as you see fit."
- `rail:MODEL[:EFFORT]`: the part filed as a Rail ticket and driven through `rail work` and `rail advance` until it
  is merged or given up. A part given up leaves main as it was, and the next part's ticket asks for its
  specification too. The driver stands in for a person where the wait asks for nothing but a yes (a contract or an
  amend to approve, a PERSON ticket to merge, a review that ended twice with no verdict to continue) and counts each
  act; when verify fails on main it has Rail file the fix ticket (`rail next`) and drives that first.
  The worker ladder is MODEL at EFFORT, then at high; the other seats keep the seed's models.
  `rail:seed` keeps the seed's ladder too. Rail is installed from a commit of this checkout (`BENCH_RAIL_REV`,
  default `HEAD`), never from work in progress.
- `rail:MODEL:EFFORT:no-PART[+PART]`: the Rail arm with a part switched off, to see what the part buys: `review`
  (no reviewer before a merge), `sensors` (none of Rail's sensors) or `guides` (no brief carries a guide page).

It needs Linux, root, Python 3.11, git, uv and `claude`. Besides the standard library it uses PyYAML, to read the
problems' `config.yaml`.

## Run

Everything lives in one results folder outside the repository, made mode 700: `--results DIR` or `$BENCH_RESULTS`.
Clone the problem set into `DIR/problems` (or name it with `--problems-dir`).

```sh
bench/bench --results DIR prove all                    # each reference solution through the grade; no model
bench/bench --results DIR exclude NAME "why"           # leave a problem out of `proved`
bench/bench --results DIR run --problems proved --arms plain:claude-sonnet-5-5:medium --runs 2 --jobs 6
bench/bench --results DIR report [--arms A,B] [--json]
bench/bench --results DIR probe NAME                   # the isolation probe with a real model
```

`--problems` takes names (`NAME:N` runs only the first N parts), `all`, or `proved`: the problems whose reference
passed every hidden test and that are not excluded. `--arms` takes several arms, comma-separated. `report --arms`
takes the arms' labels as the runs folder names them (`plain-claude-sonnet-5-5-medium`); with two it adds their
paired difference.

Run the same `run` command again to go on: every part that is done is skipped. Each part writes its result when it
ends, and the repository after each part is kept, so a stopped chain goes on at its next part. A part that ended on a
rate or usage limit, an overload or a failed sign-in is written as not run, never as the arm's failure: the driver
then starts no new part, says so, and exits 3. A part that ended in an error says so and stays until its result file
is deleted.

## What a run keeps

`DIR/runs/PROBLEM/ARM/run-K/`: `part-N.json` (the agent's cost and time, the grade, the taint search),
`state/part-N.tgz` (the repository after part N), `logs/part-N/` (the prompt or the ticket, the streams, Rail's
answers), `egress.jsonl` (every host the agents asked for), and `home/` (the session files of every model run).

Cost per part: model, effort, wall time, turns, input, output, cache read and cache write tokens, and dollars. A
plain part reads them from the result line of `claude -p --output-format stream-json`. A Rail part sums every seat:
dollars from the journal's `worked` and `step` events, per seat; tokens from the journal where its events record
them, else from the session files the part's runs wrote (`bench/usage.py`).

## The grade

After each part the driver, not the agent, runs that checkpoint's hidden tests and every earlier checkpoint's against
the commit the part left on main, in a clean copy (`git archive`, a new `uv sync`, a `requirements.txt` installed on
top), with the tool run as `.venv/bin/python ENTRY.py` and `--checkpoint` naming the current checkpoint, as the
problem set's own runner does. As that runner does, the tests run as an ordinary user (some expect a permission
error root never gets), on Python 3.12 (the start tree's `.python-version`; 3.13 dropped modules some references
import), with pytest 9.0.3, pytest-timeout and the test dependencies the problem names or its tests import. It records
passed, failed, skipped and total per checkpoint. A score is passed / (total - skipped): a test that skips itself
applies to other checkpoints. The regression score counts an earlier checkpoint's tests only where the problem says
they still hold (`include_prior_tests`).

## Isolation

The agent has a shell and the machine runs as root, so the bench takes the folders away instead of relying on file
modes. Each agent run, every Rail seat and every grade runs in a sandbox (`bench/sandbox.py`, `bench/isolation.py`):
new process, mount and network namespaces; `/tmp`, `/root`, `/home`, `/mnt`, `/run`, `/var/tmp` and `/srv` are empty;
the run's own repository and home are bound back in; every capability is dropped, so the mounts cannot be undone.
The only way out is an HTTPS proxy that lets through the model API, the Python package index and deps.dev (Rail's
dependency lookup) and refuses every
other host (`bench/egress.py`). The web tools are off. After each part the taint search (`bench/taint.py`) reads the
part's transcripts for the problem set's names and canary, and a tainted part is left out of every score.

## Tests

`python3 tests/run.py -k bench` runs the bench's own tests with a fake agent (`bench/fake_agent.py`) on a two-part
fixture problem (`tests/bench_fixture`): no model.
