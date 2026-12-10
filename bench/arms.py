"""The arms. An arm is named on the command line:

  plain:MODEL[:EFFORT]   one `claude -p` run per part, in the repository as the last part left it, given the part's
                         specification and one fixed sentence (PROMPT). Effort defaults to medium.
  rail:MODEL[:EFFORT]    the part filed as a Rail ticket and taken through Rail's loop until it is merged or given up
                         (bench/railarm.py). The worker ladder is MODEL at EFFORT, then MODEL at high twice; every
                         other seat (contract, review, triage, refuter, security, consult) keeps the seed's model.
  rail:seed              Rail exactly as the seed config sets it up.
  rail:MODEL:EFFORT:no-PART[+PART]
                         the same with a part of Rail switched off: `review` (no reviewer before a merge: [review]
                         skip_paths takes every path), `sensors` (sensors_off takes every sensor of Rail's own and
                         of the profiles) or `guides` (no [guides] table: no brief carries a guide page). The
                         effort is named in full here.
  fake-plain, fake-rail  a deterministic stand-in agent (bench/fake_agent.py) for the suite: no model.
                         fake-rail:no-PART switches a part off as above.

The plain arm's command is the seed worker's (`seed/config.toml` [worker] command), with the tool list fixed and the
web tools off. Every arm's model runs in the sandbox (bench/isolation.py)."""

from .common import BenchError

TOOLS = "Bash,Read,Edit,Write,Glob,Grep,Skill"
CLAUDE = ("claude -p --output-format stream-json --verbose --model {model} --effort {effort} --tools " + TOOLS +
          " --disallowedTools WebFetch,WebSearch --permission-mode auto --permission-prompts none --max-turns 300"
          " --max-budget-usd 15 --autocompact 400000")
FAKE = "python3 /mnt/bench/fake_agent.py"
PROMPT = "{spec}\n\n---\n\nImplement this in this repository; write tests as you see fit.\n"
EFFORTS = ("low", "medium", "high", "xhigh", "max")
PART_MINUTES = 90
PARTS = ("review", "sensors", "guides")  # what a rail arm can run without


class Arm:
    def __init__(self, spec):
        self.spec = spec
        kind, _, rest = spec.partition(":")
        self.kind = kind
        self.fake = kind.startswith("fake-")
        if self.fake:  # no model and no effort: fake-rail:no-PART
            rest = "::" + rest
        self.model, _, rest = rest.partition(":")
        effort, _, without = rest.partition(":")
        self.effort = effort or ("medium" if self.model and self.model != "seed" else "")
        self.without = tuple(without[3:].split("+")) if without.startswith("no-") else ()
        if without and (kind not in ("rail", "fake-rail") or not self.without or set(self.without) - set(PARTS)):
            raise BenchError(f"arm {spec}: after the effort comes no-PART[+PART] on a rail arm, PART one of"
                             f" {', '.join(PARTS)}")
        if kind in ("plain", "rail"):
            if not self.model:
                raise BenchError(f"arm {spec}: name a model, as plain:MODEL[:EFFORT]")
            if self.effort and self.effort not in EFFORTS:
                raise BenchError(f"arm {spec}: effort must be one of {', '.join(EFFORTS)}")
        elif kind not in ("fake-plain", "fake-rail"):
            raise BenchError(f"no arm kind '{kind}': plain, rail, fake-plain or fake-rail")
        self.rail = kind in ("rail", "fake-rail")
        self.label = "-".join(x for x in (kind, self.model, self.effort, *[f"no-{x}" for x in self.without])
                              if x).replace("/", "_")

    def command(self):
        """The plain arm's command, or the worker command a Rail arm puts in [worker]."""
        if self.fake:
            return FAKE + (" --rail" if self.rail else "")
        if self.rail:
            return ('claude -p --output-format stream-json --verbose ${RAIL_MODEL:+--model "$RAIL_MODEL"}'
                    ' ${RAIL_EFFORT:+--effort "$RAIL_EFFORT"} --tools ' + TOOLS + ' --disallowedTools'
                    ' WebFetch,WebSearch --permission-mode auto --permission-prompts none --max-turns 300'
                    ' --max-budget-usd 15 --autocompact 400000 ${RAIL_SESSION:+--resume "$RAIL_SESSION"}')
        return CLAUDE.format(model=self.model, effort=self.effort)

    def ladder(self):
        if self.fake or self.model == "seed":
            return None
        return [f"{self.model}:{self.effort}", f"{self.model}:high", f"{self.model}:high"]

    def switch_off(self, config):
        """Take the parts this arm runs without out of a Rail config."""
        if "review" in self.without:
            config.setdefault("review", {})["skip_paths"] = ["**"]
        if "sensors" in self.without:
            config["sensors_off"] = ["*"]
        if "guides" in self.without:
            config.pop("guides", None)

    def describe(self):
        return {"arm": self.spec, "kind": self.kind, "model": self.model, "effort": self.effort,
                **({"without": list(self.without)} if self.without else {})}


def prompt(spec_text):
    return PROMPT.format(spec=spec_text.rstrip())
