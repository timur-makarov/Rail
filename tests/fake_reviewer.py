#!/usr/bin/env python3
"""A stand-in for `claude -p` in tests: it answers review briefs from a queue the test writes, and logs each brief.

Queue items: a review/v1 object; "timeout" (sleep past timeout_secs); {"raw": text} (print text as is);
{"touch": path, ...} (write a scratch file first, with the text of "script" when given, and edit a tracked file, to
test the reset and the evidence re-run). With --consult it answers as the consult pack's
command does: advice text ending in a VERDICT line.
"""
import json
import os
import sys
import time



def held(name):
    """The text of the file the engine names in that variable, or None."""
    try:
        with open(os.environ[name]) as f:
            return f.read()
    except (KeyError, OSError):
        return None


brief = sys.stdin.read()
log = os.environ.get("RAIL_FAKE_LOG")
if log:
    with open(log, "a") as f:
        f.write(json.dumps({"cwd": os.getcwd(), "brief": brief, "consult": "--consult" in sys.argv,
                            "model": os.environ.get("ANTHROPIC_MODEL"), "prompt": held("RAIL_REVIEW_PROMPT"),
                            "schema": held("RAIL_REVIEW_SCHEMA")}) + "\n")
if "--consult" in sys.argv:
    advice = "The check expects a + b. Change the operator.\nVERDICT: change"
    # With --json, as the CLI prints with --output-format json: the advice, and what the run cost.
    print(json.dumps({"type": "result", "result": advice, "total_cost_usd": 0.07,
                      "modelUsage": {"fake-model": {"inputTokens": 900, "outputTokens": 80, "costUSD": 0.07}}})
          if "--json" in sys.argv else advice)
    sys.exit(0)
response = {"summary": "Read the diff and the ticket.", "findings": []}
queue_path = os.environ.get("RAIL_FAKE_REVIEWS")
if queue_path and os.path.exists(queue_path):
    with open(queue_path) as f:
        queue = json.load(f)
    if queue:
        response = queue.pop(0)
        with open(queue_path, "w") as f:
            json.dump(queue, f)
if response == "timeout":
    time.sleep(30)
if isinstance(response, dict) and "raw" in response:
    print(response["raw"])
    sys.exit(0)
if isinstance(response, dict) and "touch" in response:
    with open(response.pop("touch"), "w") as f:
        f.write(response.pop("script", "scratch\n"))
    with open("src/calc.py", "a") as f:
        f.write("# the reviewer was here\n")
if isinstance(response, dict) and "sleep" in response:
    time.sleep(response.pop("sleep"))  # a review that takes a while, after its scratch files are written
print(json.dumps({"type": "result", "subtype": "success", "is_error": False, "result": "", "total_cost_usd": 0.01,
                  "modelUsage": {"a-small-helper": {"costUSD": 0.001, "inputTokens": 10, "outputTokens": 5},
                                 os.environ.get("ANTHROPIC_MODEL") or "fake-model": {
                                     "costUSD": 0.009, "inputTokens": 1000, "outputTokens": 200,
                                     "cacheReadInputTokens": 3000, "cacheCreationInputTokens": 400}},
                  "structured_output": response}))
