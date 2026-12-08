"""What a model run cost, and whether it ran at all.

A plain run's cost is the result line of `claude -p --output-format stream-json`: its usage, modelUsage (per model,
subagents and helpers included), total_cost_usd, num_turns and duration_ms.

A Rail run's cost is every seat's: the journal records dollars per run (`worked` events for the worker, `step` events
for the review seats, triage, the refuter, security and consult). Tokens are read from the journal where an event
carries them (`tokens` or `usage`, see journal_tokens), and else from the session files every `claude` run of the chain
leaves in the chain's home (sessions_usage), which hold each answer's usage whichever seat asked."""

import json
import os
import re

TOKENS = ("input", "output", "cache_read", "cache_write")
# The names a usage record gives each count: the API's, and the result line's modelUsage.
NAMES = {"input": ("input_tokens", "inputTokens"), "output": ("output_tokens", "outputTokens"),
         "cache_read": ("cache_read_input_tokens", "cacheReadInputTokens"),
         "cache_write": ("cache_creation_input_tokens", "cacheCreationInputTokens")}
# A run that ended on one of these did not run: the limit is the machine's, not the arm's.
LIMIT = re.compile(r"rate[ _-]?limit|usage limit|hit your limit|limit reached|limit will reset|resets at|overloaded"
                   r"|\b429\b|\b529\b|too many requests", re.I)
SIGN_IN = re.compile(r"Not logged in|no_credential|authentication_failed|Invalid API key|OAuth token has expired", re.I)


def zero():
    return {k: 0 for k in TOKENS}


def add(a, b):
    return {k: (a.get(k) or 0) + (b.get(k) or 0) for k in TOKENS}


def tokens_of(record):
    """Token counts from a usage record of either naming."""
    out = zero()
    for key, names in NAMES.items():
        for name in names:
            if isinstance(record.get(name), (int, float)):
                out[key] = int(record[name])
                break
    return out


def stream_lines(path):
    try:
        with open(path, errors="replace") as f:
            for line in f:
                try:
                    data = json.loads(line)
                except ValueError:
                    continue
                if isinstance(data, dict):
                    yield data
    except OSError:
        return


def result_line(path):
    found = None
    for data in stream_lines(path):
        if data.get("type") == "result":
            found = data
    return found


def plain_usage(path):
    """The cost of one `claude -p` run from its stream file: tokens summed over modelUsage when it is there."""
    r = result_line(path) or {}
    per_model = r.get("modelUsage") or {}
    tokens = zero()
    if per_model:
        for v in per_model.values():
            tokens = add(tokens, tokens_of(v))
    else:
        tokens = tokens_of(r.get("usage") or {})
    return {"tokens": tokens, "usd": round(float(r.get("total_cost_usd") or 0), 4), "turns": r.get("num_turns"),
            "api_ms": r.get("duration_api_ms"), "models": sorted(per_model), "result_seen": bool(r),
            "is_error": bool(r.get("is_error")), "subtype": r.get("subtype")}


def not_run(path, exit_code):
    """Why a run did not run, or None: it ended on a rate or usage limit, an overload, or a failed sign-in. Only what
    the CLI itself says is read (the result line, its system events, and lines that are not JSON, its stderr), never
    a tool's output, where a test may well print 429."""
    r = result_line(path)
    if r and not r.get("is_error") and exit_code == 0:
        return None
    if r and r.get("api_error_status") in (429, 529):
        return f"api error {r['api_error_status']}"
    said = [json.dumps({k: (r or {}).get(k) for k in ("result", "api_error", "errors", "terminal_reason")})]
    try:
        with open(path, errors="replace") as f:
            for line in f:
                try:
                    data = json.loads(line)
                except ValueError:
                    said.append(line)
                    continue
                if isinstance(data, dict) and data.get("type") == "system" and data.get("subtype") not in (
                        "init", None):
                    said.append(json.dumps(data)[:2000])
    except OSError:
        pass
    for text in said:
        if SIGN_IN.search(text):
            return f"sign-in failed ({SIGN_IN.search(text).group(0)})"
    for text in said:
        if LIMIT.search(text):
            return f"limit ({LIMIT.search(text).group(0)})"
    return None


def journal_tokens(event):
    """Tokens a journal event records, when the engine records them: under `tokens` or `usage`, in either naming."""
    for key in ("tokens", "usage"):
        value = event.get(key)
        if isinstance(value, dict):
            if any(k in value for k in (*TOKENS, "in", "out")):
                # the journal's names: in, out, cache_read, cache_write
                value = dict(value, input=value.get("input", value.get("in")),
                             output=value.get("output", value.get("out")))
                return {k: int(value.get(k) or 0) for k in TOKENS}
            return tokens_of(value)
    return None


def sessions_usage(home, since):
    """Tokens of every model answer in the session files under HOME/.claude/projects written after `since` (a time):
    each answer once (the last line with its message id), summed, and the number of sessions."""
    root = os.path.join(home, ".claude", "projects")
    answers, sessions = {}, set()
    for base, _, names in os.walk(root):
        for name in names:
            path = os.path.join(base, name)
            if not name.endswith(".jsonl") or os.path.getmtime(path) < since:
                continue
            for data in stream_lines(path):
                msg = data.get("message")
                if data.get("type") != "assistant" or not isinstance(msg, dict) or not msg.get("usage"):
                    continue
                stamp = data.get("timestamp") or ""
                if stamp and stamp < iso(since):
                    continue
                sessions.add(data.get("sessionId") or path)
                answers[msg.get("id") or data.get("uuid")] = tokens_of(msg["usage"])
    total = zero()
    for t in answers.values():
        total = add(total, t)
    return {"tokens": total, "answers": len(answers), "sessions": len(sessions)}


def iso(t):
    import datetime
    return datetime.datetime.fromtimestamp(t, datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
