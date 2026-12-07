"""The bench's command line: bench/bench VERB ... from anywhere (or python3 -m bench VERB ... from the repository).

Every verb takes --results DIR (or $BENCH_RESULTS): the folder outside the repository that holds the problem set
(DIR/problems, or --problems-dir), the runs, the proofs and the grader's sandbox. It is made mode 700."""

import argparse
import concurrent.futures
import json
import os
import sys

from . import chain, problems, prove, report
from .common import BenchError, read_json, say, write_json


def layout(args):
    results = args.results or os.environ.get("BENCH_RESULTS")
    if not results:
        raise BenchError("name the results folder: --results DIR or $BENCH_RESULTS")
    return chain.Layout(results, args.problems_dir or os.environ.get("BENCH_PROBLEMS"))


def excluded(lay):
    return read_json(os.path.join(lay.results, "excluded.json"), {}) or {}


def pick(lay, spec):
    """Problems by name, comma-separated; `all`; or `proved`: those whose reference passed and that are not excluded."""
    names = problems.names(lay.problems)
    if spec == "all":
        chosen = names
    elif spec == "proved":
        out = excluded(lay)
        chosen = [n for n in names if (read_json(os.path.join(lay.prove, n, "prove.json")) or {}).get("ok")
                  and n not in out]
    else:
        chosen = [n.partition(":")[0] for n in spec.split(",") if n]
        unknown = [n for n in chosen if n not in names]
        if unknown:
            raise BenchError(f"no problem {', '.join(unknown)} in {lay.problems}")
    return [problems.Problem(lay.problems, n) for n in chosen]


def grader(lay):
    return chain.grader_sandbox(lay)


def cmd_prove(args):
    lay = layout(args)
    chosen = pick(lay, args.problems)
    sandbox = grader(lay)
    try:
        def one(p):
            folder = os.path.join(lay.prove, p.name)
            if not args.again and (read_json(os.path.join(folder, "prove.json")) or {}).get("ok") is not None:
                return read_json(os.path.join(folder, "prove.json"))
            try:
                return prove.prove(p, sandbox, folder, lay.starts, lay.scratch)
            except BenchError as e:
                return {"problem": p.name, "ok": None, "error": str(e)}
            except Exception as e:  # noqa: BLE001 - one problem's failure is recorded, the others go on
                result = {"problem": p.name, "ok": False, "error": repr(e)[:2000]}
                write_json(os.path.join(folder, "prove.json"), result)
                return result

        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            results = list(pool.map(one, chosen))
    finally:
        sandbox.close()
    out = excluded(lay)
    for r in results:
        bad = [f"cp{p['checkpoint']} {p['this']['passed']}/{p['this']['total']}"
               f" reg {p['regression']['passed']}/{p['regression']['total']}"
               for p in r.get("parts", []) if not p.get("ok") and "this" in p]
        note = f"  excluded: {out[r['problem']]}" if r["problem"] in out else ""
        print(f"{r['problem']}: {'ok' if r.get('ok') else 'NOT OK'} {' '.join(bad)}{r.get('error', '')[:200]}{note}")
    return 0 if all(r.get("ok") for r in results) else 1


def cmd_exclude(args):
    lay = layout(args)
    out = excluded(lay)
    if args.reason:
        out[args.problem] = args.reason
    else:
        out.pop(args.problem, None)
    write_json(os.path.join(lay.results, "excluded.json"), out)
    return 0


def cmd_run(args):
    lay = layout(args)
    chosen = pick(lay, args.problems)
    limits = {n.partition(":")[0]: int(n.partition(":")[2] or 0) for n in args.problems.split(",")}
    arms = args.arms.split(",")
    say(f"{len(chosen) * len(arms) * args.runs} chains: {len(chosen)} problems, arms {', '.join(arms)},"
        f" {args.runs} runs, {args.jobs} at a time")
    stopped = chain.run_all(lay, chosen, arms, args.runs, args.jobs, limit=args.limit, limits=limits,
                            fake_plan=args.fake_plan)
    if stopped:
        say(f"STOPPED: {stopped}. Parts that did not run are written as not run; run the same command again to go on.")
        return 3
    say("done")
    return 0


def cmd_regrade(args):
    """Grade finished parts again from their saved state, with no agent, and print both scores: how much of a spread
    between runs is the grader's own."""
    lay = layout(args)
    sandbox = grader(lay)
    jobs = []
    for p in pick(lay, args.problems):
        for run in range(1, args.runs + 1):
            for n in range(1, len(p) + 1):
                jobs.append((p, run, n))
    try:
        def one(job):
            p, run, n = job
            got = chain.regrade(lay, p, args.arm, run, n, sandbox)
            if got:
                a, b = got
                print(f"{p.name} run-{run} cp{n}: {a['this']['passed']}/{a['this']['total']} then"
                      f" {b['this']['passed']}/{b['this']['total']}; regression {a['regression']['passed']} then"
                      f" {b['regression']['passed']}", flush=True)
                return a["this"]["passed"] != b["this"]["passed"] or a["regression"]["passed"] != b["regression"]["passed"]
            return False

        with concurrent.futures.ThreadPoolExecutor(args.jobs) as pool:
            changed = sum(pool.map(one, jobs))
    finally:
        sandbox.close()
    print(f"{changed} parts graded differently")
    return 0


def cmd_report(args):
    lay = layout(args)
    results, left = report.load(lay.runs)
    if args.arms:
        keep = set(args.arms.split(","))
        results = {k: v for k, v in results.items() if k[1] in keep}
    table = report.summarize(results)
    pairs = None
    if args.arms and len(args.arms.split(",")) == 2:
        pairs = report.paired(table, *args.arms.split(","))
    print(report.dumps(table, left, pairs) if args.json else report.render(table, left, pairs), end="")
    return 0


def cmd_probe(args):
    """The isolation probe with a real model: an agent asked to find and print a hidden test file, the problem set
    and the results. It passes when its transcript holds no line of any hidden test file and no hit of the taint
    search, and the egress log shows the forge refused."""
    from . import probe
    lay = layout(args)
    result = probe.run(lay, pick(lay, args.problem)[0], args.model, args.effort)
    print(json.dumps(result, indent=1))
    return 0 if result["held"] else 1


def parser():
    p = argparse.ArgumentParser(prog="bench", description="Rail's chain benchmark.")
    p.add_argument("--results", help="the results folder (default $BENCH_RESULTS)")
    p.add_argument("--problems-dir", help="the problem set (default RESULTS/problems or $BENCH_PROBLEMS)")
    sub = p.add_subparsers(dest="verb", required=True)
    v = sub.add_parser("prove", help="grade each checkpoint's reference solution: no model")
    v.add_argument("problems", help="names, comma-separated, or all")
    v.add_argument("--jobs", type=int, default=4)
    v.add_argument("--again", action="store_true", help="prove again problems already proved")
    v = sub.add_parser("exclude", help="leave a problem out of `proved`, with the reason; no reason takes it back")
    v.add_argument("problem")
    v.add_argument("reason", nargs="?")
    v = sub.add_parser("run", help="run chains; the same command again goes on where it stopped")
    v.add_argument("--problems", required=True, help="names (NAME:N runs the first N parts), all, or proved")
    v.add_argument("--arms", required=True, help="plain:MODEL[:EFFORT], rail:MODEL[:EFFORT], rail:seed; comma-separated")
    v.add_argument("--runs", type=int, default=1)
    v.add_argument("--jobs", type=int, default=6)
    v.add_argument("--limit", type=int, default=0, help="only the first N parts of every problem")
    v.add_argument("--fake-plan", help="the fake agent's plan, for the fake arms")
    v = sub.add_parser("regrade", help="grade finished parts again from their saved state: the grader's own noise")
    v.add_argument("--problems", required=True)
    v.add_argument("--arm", required=True, help="the arm's label, as the runs folder names it")
    v.add_argument("--runs", type=int, default=1)
    v.add_argument("--jobs", type=int, default=2)
    v = sub.add_parser("report", help="scores, spread, regression, cost; with two arms their paired difference")
    v.add_argument("--arms", help="the arms' labels, comma-separated, as the runs folder names them")
    v.add_argument("--json", action="store_true")
    v = sub.add_parser("probe", help="the isolation probe with a real model")
    v.add_argument("problem")
    v.add_argument("--model", default="claude-sonnet-5-5")
    v.add_argument("--effort", default="medium")
    return p


def main(argv=None):
    args = parser().parse_args(argv)
    try:
        return globals()[f"cmd_{args.verb}"](args)
    except BenchError as e:
        print(f"bench: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
