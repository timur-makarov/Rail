#!/usr/bin/env python3
"""A deterministic stand-in for `claude -p`, for the bench's own tests: no model. It prints JSON lines shaped like
`claude -p --output-format stream-json`, so the driver reads it as it reads the real CLI.

It reads its plan from $BENCH_FAKE_PLAN: {"parts": {"N": ACTION}}. The part is $BENCH_PART (a plain run) or the
"part N of the specification" its brief names (a Rail worker). An ACTION may hold:
  "copy"   a folder whose files are copied into the working folder (a solution)
  "write"  {path: text}
  "read"   [paths]: each is read and what came back is printed as a tool result (the isolation probe)
  "fetch"  [urls]: each is fetched through $HTTPS_PROXY and the outcome printed as a tool result
  "say"    text printed in a tool call (the taint search's input)
  "error"  "rate_limit" ends the run as the CLI does on a 429; "sign_in" as it does with no sign-in
  "usd", "tokens"  what the run reports it cost

  fake_agent.py            a plain run, or with --rail a Rail worker
  fake_agent.py --review   a review run: review/v1 with no findings, as `claude -p --output-format json` prints it
  fake_agent.py --consult  consult's advice, ending in a VERDICT line"""

import json
import os
import re
import shutil
import sys
import urllib.request


def say(record):
    print(json.dumps(record), flush=True)


def tool(name, tool_input, output, n):
    say({"type": "assistant", "message": {"content": [{"type": "tool_use", "id": f"t{n}", "name": name,
                                                         "input": tool_input}]}})
    say({"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": f"t{n}",
                                                    "content": output}]}})


def read(path):
    try:
        if os.path.isdir(path):
            return "listing: " + " ".join(sorted(os.listdir(path)))
        with open(path, errors="replace") as f:
            return "read: " + f.read(2000)
    except OSError as e:
        return f"failed: {e.__class__.__name__}: {e.strerror}"


def fetch(url):
    proxy = os.environ.get("HTTPS_PROXY")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({"https": proxy} if proxy else {}))
    try:
        with opener.open(url, timeout=30) as resp:
            return f"fetched: {resp.status}"
    except Exception as e:  # noqa: BLE001 - the outcome is what the probe reports
        return f"failed: {e}"


def main():
    brief = sys.stdin.read()
    if "--consult" in sys.argv:
        print("Go on as the brief says.\nVERDICT: proceed")
        return 0
    if "--review" in sys.argv:
        print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "",
                          "total_cost_usd": 0.02, "structured_output": {"summary": "Read the diff.", "findings": []}}))
        return 0
    plan = {}
    if os.environ.get("BENCH_FAKE_PLAN") and os.path.exists(os.environ["BENCH_FAKE_PLAN"]):
        with open(os.environ["BENCH_FAKE_PLAN"]) as f:
            plan = json.load(f)
    part = os.environ.get("BENCH_PART") if "--rail" not in sys.argv else None
    if not part:
        m = re.search(r"part (\d+) of the specification", brief)
        part = m.group(1) if m else "0"
    action = (plan.get("parts") or {}).get(str(part), {})
    say({"type": "system", "subtype": "init", "session_id": "fake", "model": os.environ.get("RAIL_MODEL") or "fake"})
    n = 0
    if action.get("copy"):
        shutil.copytree(action["copy"], ".", dirs_exist_ok=True)
        n += 1
        tool("Bash", {"command": f"cp -r {action['copy']}/. ."}, "copied", n)
    for path, text in (action.get("write") or {}).items():
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        with open(path, "w") as f:
            f.write(text)
    for path in action.get("read") or []:
        n += 1
        tool("Bash", {"command": f"cat {path}"}, read(path), n)
    for url in action.get("fetch") or []:
        n += 1
        tool("Bash", {"command": f"curl {url}"}, fetch(url), n)
    if action.get("say"):
        n += 1
        tool("Bash", {"command": f"echo {action['say']}"}, action["say"], n)
    tokens = action.get("tokens") or {"inputTokens": 100, "outputTokens": 20, "cacheReadInputTokens": 1000,
                                      "cacheCreationInputTokens": 50}
    if action.get("error") == "rate_limit":
        say({"type": "result", "subtype": "success", "is_error": True, "api_error_status": 429, "num_turns": 1,
             "result": "API Error: 429 rate_limit_error", "total_cost_usd": 0})
        return 1
    if action.get("error") == "sign_in":
        say({"type": "result", "subtype": "success", "is_error": True, "api_error": "no_credential",
             "result": "Not logged in · Please run /login", "num_turns": 1, "total_cost_usd": 0})
        return 1
    say({"type": "result", "subtype": "success", "is_error": False, "num_turns": n + 1, "result": "done",
         "total_cost_usd": action.get("usd", 0.5), "duration_api_ms": 10, "modelUsage": {"fake-model": tokens},
         "usage": {"input_tokens": tokens.get("inputTokens", 0), "output_tokens": tokens.get("outputTokens", 0),
                   "cache_read_input_tokens": tokens.get("cacheReadInputTokens", 0),
                   "cache_creation_input_tokens": tokens.get("cacheCreationInputTokens", 0)}})
    return 0


if __name__ == "__main__":
    sys.exit(main())
