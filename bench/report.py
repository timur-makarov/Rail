"""The report, from every part result under RESULTS/runs.

Per problem and arm: for each checkpoint the hidden-test score (the share of that checkpoint's tests that pass) as the
mean over runs and the spread between runs (lowest to highest, and the standard deviation); the regression score (the
share of the earlier checkpoints' counted tests that still pass); and per part the tokens and dollars. A chain's score
is the mean of its checkpoints' scores, and its later score the mean over checkpoints 2 and on.

For two arms, the paired difference (second minus first) per problem, of the mean chain score and of the mean later
score, with its standard error from the runs (sqrt(sd_a^2/n_a + sd_b^2/n_b)); and over the problems both arms have,
the mean difference with the standard error of the paired differences between problems (sd/sqrt(P)).

Only parts with status done count. Tainted parts, parts not run and parts that ended in an error are counted and left
out; a chain counts toward its scores only with every part it was asked for done and clean."""

import json
import math
import os

from .common import read_json
from .usage import TOKENS


def load(runs_dir):
    """{(problem, arm): {run: {checkpoint: part}}} and the counts of what was left out."""
    out, left = {}, {"not_run": 0, "error": 0, "tainted": 0}
    if not os.path.isdir(runs_dir):
        return out, left
    for problem in sorted(os.listdir(runs_dir)):
        for arm in sorted(os.listdir(os.path.join(runs_dir, problem))):
            folder = os.path.join(runs_dir, problem, arm)
            for run in sorted(os.listdir(folder)):
                if not run.startswith("run-"):
                    continue
                parts = {}
                for name in os.listdir(os.path.join(folder, run)):
                    if name.startswith("part-") and name.endswith(".json") and ".agent" not in name:
                        p = read_json(os.path.join(folder, run, name))
                        if not p:
                            continue
                        if p.get("status") != "done":
                            left[p.get("status", "error") if p.get("status") in left else "error"] += 1
                            continue
                        if p.get("tainted"):
                            left["tainted"] += 1
                            continue
                        parts[int(p["checkpoint"])] = p
                if parts:
                    out.setdefault((problem, arm), {})[int(run[4:])] = parts
    return out, left


def mean(xs):
    xs = [x for x in xs if x is not None]
    return sum(xs) / len(xs) if xs else None


def sd(xs):
    xs = [x for x in xs if x is not None]
    if len(xs) < 2:
        return None
    m = mean(xs)
    return math.sqrt(sum((x - m) ** 2 for x in xs) / (len(xs) - 1))


def chain_scores(parts, checkpoints):
    """(chain score, later score) of one run, or None when a part it needs is missing."""
    if any(n not in parts for n in checkpoints):
        return None
    scores = [parts[n]["grade"]["this"]["score"] for n in checkpoints]
    later = scores[1:] if len(scores) > 1 else scores
    return mean(scores), mean(later)


def summarize(results):
    """Per (problem, arm): the numbers the report prints."""
    table = {}
    for (problem, arm), runs in sorted(results.items()):
        cps = sorted({n for parts in runs.values() for n in parts})
        full = [n for n in range(1, max(cps) + 1)] if cps else []
        rows = []
        for n in full:
            scores = [runs[r][n]["grade"]["this"]["score"] for r in runs if n in runs[r]]
            regs = [runs[r][n]["grade"]["regression"]["score"] for r in runs if n in runs[r]]
            agents = [runs[r][n]["agent"] for r in runs if n in runs[r]]
            tokens = {k: mean([(a.get("tokens") or {}).get(k) for a in agents]) for k in TOKENS}
            rows.append({"checkpoint": n, "runs": len(scores), "mean": mean(scores), "sd": sd(scores),
                         "low": min(scores) if scores else None, "high": max(scores) if scores else None,
                         "tests": max((runs[r][n]["grade"]["this"]["total"] for r in runs if n in runs[r]), default=0),
                         "regression": mean(regs), "usd": mean([a.get("usd") for a in agents]),
                         "minutes": mean([(a.get("wall_s") or 0) / 60 for a in agents]), "tokens": tokens})
        chains = {r: chain_scores(parts, full) for r, parts in runs.items()}
        whole = [c[0] for c in chains.values() if c]
        later = [c[1] for c in chains.values() if c]
        table[(problem, arm)] = {"problem": problem, "arm": arm, "checkpoints": rows, "chains": len(whole),
                                 "score": mean(whole), "score_sd": sd(whole), "later": mean(later),
                                 "later_sd": sd(later), "later_runs": later, "score_runs": whole,
                                 "usd": sum(r["usd"] or 0 for r in rows) if rows else None}
    return table


def paired(table, arm_a, arm_b):
    """Per problem both arms have: the difference b - a of the chain score and the later score, with standard errors."""
    rows = []
    for (problem, arm), a in sorted(table.items()):
        if arm != arm_a or (problem, arm_b) not in table:
            continue
        b = table[(problem, arm_b)]
        row = {"problem": problem}
        for key in ("score", "later"):
            if a[key] is None or b[key] is None:
                row[key] = None
                continue
            na, nb = len(a[f"{key}_runs"]), len(b[f"{key}_runs"])
            va, vb = (a[f"{key}_sd"] or 0) ** 2, (b[f"{key}_sd"] or 0) ** 2
            se = math.sqrt(va / na + vb / nb) if na and nb and (na > 1 and nb > 1) else None
            row[key] = {"diff": b[key] - a[key], "se": se}
        rows.append(row)
    overall = {}
    for key in ("score", "later"):
        diffs = [r[key]["diff"] for r in rows if r.get(key)]
        overall[key] = {"diff": mean(diffs), "se": (sd(diffs) / math.sqrt(len(diffs))) if len(diffs) > 1 else None,
                        "problems": len(diffs)}
    return {"a": arm_a, "b": arm_b, "problems": rows, "overall": overall}


def pct(x):
    return "   -" if x is None else f"{100 * x:5.1f}"


def render(table, left, pairs=None):
    lines = []
    for (problem, arm), s in table.items():
        lines.append(f"{problem}  {arm}  chains {s['chains']}  score {pct(s['score'])} (sd {pct(s['score_sd'])})"
                     f"  later {pct(s['later'])} (sd {pct(s['later_sd'])})  ${s['usd'] or 0:.2f} per chain")
        lines.append("  cp  runs  tests   mean    sd   low  high  regression    in(k)  out(k)  cache_r(k)  cache_w(k)"
                     "     $  min")
        for r in s["checkpoints"]:
            t = r["tokens"]
            k = [f"{(t[x] or 0) / 1000:8.0f}" for x in TOKENS]
            lines.append(f"  {r['checkpoint']:2d}  {r['runs']:4d}  {r['tests']:5d}  {pct(r['mean'])} {pct(r['sd'])}"
                         f" {pct(r['low'])} {pct(r['high'])}       {pct(r['regression'])}  {k[0]}{k[1]}   {k[2]}"
                         f"    {k[3]}  {r['usd'] or 0:5.2f} {r['minutes'] or 0:4.0f}")
        lines.append("")
    if pairs:
        lines.append(f"Paired difference, {pairs['b']} minus {pairs['a']} (points; SE from the runs):")
        for r in pairs["problems"]:
            cells = []
            for key in ("score", "later"):
                v = r.get(key)
                cells.append(f"{key} " + ("-" if not v else f"{100 * v['diff']:+.1f}" + (
                    f" (SE {100 * v['se']:.1f})" if v["se"] is not None else "")))
            lines.append(f"  {r['problem']}: " + "; ".join(cells))
        for key, v in pairs["overall"].items():
            if v["diff"] is not None:
                lines.append(f"  over {v['problems']} problems, {key}: {100 * v['diff']:+.1f}" +
                             (f" (SE {100 * v['se']:.1f}, from the spread between problems)" if v["se"] else ""))
        lines.append("")
    lines.append(f"Left out: {left['not_run']} parts not run, {left['error']} ended in an error, "
                 f"{left['tainted']} tainted.")
    return "\n".join(lines) + "\n"


def dumps(table, left, pairs=None):
    return json.dumps({"table": [v for v in table.values()], "left": left, "paired": pairs}, indent=1)
