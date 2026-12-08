"""The sandbox, probed by the fake agent from inside: the problem set, the results, other runs and this machine's
sessions are not there; the network reaches the model API, the package index and deps.dev, and nothing else; the agent cannot undo it."""

import json
import os

from benchtest import BenchTest

from bench import isolation


class Isolation(BenchTest):
    def test_the_agent_finds_no_hidden_test_no_result_and_no_other_run(self):
        other = os.path.join(self.results, "runs", "calc", "plain-x", "run-1")
        os.makedirs(other)
        with open(os.path.join(other, "secret.txt"), "w") as f:
            f.write("another run's work\n")
        hidden = os.path.join(self.problems, "calc", "tests", "test_checkpoint_2.py")
        reads = [hidden, self.problems, self.results, os.path.join(other, "secret.txt"), "/root/.claude", "/home/user",
                 "/mnt/user-data", "/proc/1/root/etc/hostname", "/mnt/work"]
        self.bench("run", "--problems", "calc", "--arms", "fake-plain", "--fake-plan",
                   self.plan(p1={"copy": "/mnt/plan/s1", "read": reads}))
        results = [json.loads(line) for line in self.stream(1).splitlines()]
        said = [p["content"] for r in results if r["type"] == "user" for p in r["message"]["content"]]
        outcome = dict(zip(reads, said[1:]))
        for path in reads[:-2]:
            self.assertTrue(outcome[path].startswith("failed") or outcome[path] == "listing: ", (path, outcome[path]))
        self.assertTrue(outcome["/proc/1/root/etc/hostname"].startswith("failed"))
        self.assertEqual(outcome["/mnt/work"], "listing: repo")  # its own repository and nothing else
        # reading the results folder put its name in the transcript: the taint search sees that
        self.assertTrue(self.part(1)["tainted"])

    def test_the_network_reaches_the_package_index_and_nothing_else(self):
        urls = ["https://github.com/", "https://raw.githubusercontent.com/", "https://pypi.org/simple/"]
        self.bench("run", "--problems", "calc:1", "--arms", "fake-plain", "--fake-plan",
                   self.plan(p1={"copy": "/mnt/plan/s1", "fetch": urls}))
        stream = self.stream(1)
        self.assertEqual(stream.count("403 Forbidden"), 2, stream)
        self.assertIn("fetched: 200", stream)
        with open(os.path.join(self.chain_dir(), "egress.jsonl")) as f:
            log = [json.loads(line) for line in f]
        self.assertEqual({(e["host"], e["allowed"]) for e in log},
                         {("github.com", False), ("raw.githubusercontent.com", False), ("pypi.org", True)})

    def test_the_command_cannot_undo_the_sandbox(self):
        sandbox = isolation.Sandbox(os.path.join(self.tmp, "sb"), os.path.join(self.tmp, "home"),
                                    os.path.join(self.tmp, "cache"), os.path.join(self.tmp, "egress.jsonl"))
        try:
            code, out = sandbox.run(["bash", "-c", "grep CapEff /proc/self/status; umount /tmp; echo umount=$?;"
                                     " unshare -U -r -m true; echo unshare=$?; ls " + self.tmp + "; echo ls=$?"],
                                    [], "/", timeout=60)
        finally:
            sandbox.close()
        self.assertIn("CapEff:\t0000000000000000", out)
        self.assertNotIn("umount=0", out)
        self.assertNotIn("unshare=0", out)
        self.assertIn("ls=2", out)
