"""`python -m notes` started as a person starts it, and stopped with Ctrl-C."""

import json
import os
import signal
import subprocess
import sys
import tempfile
import unittest
import urllib.request
from http.client import HTTPResponse
from pathlib import Path
from typing import cast

SRC = Path(__file__).resolve().parents[1] / "src"


class MainTest(unittest.TestCase):
    def test_the_command_serves_the_api_on_the_port_it_is_given_and_stops_on_ctrl_c(self) -> None:
        folder = self.enterContext(tempfile.TemporaryDirectory())
        command = [sys.executable, "-m", "notes", "0", os.path.join(folder, "notes.db")]
        env = dict(os.environ, PYTHONPATH=str(SRC))
        served: subprocess.Popen[str] = subprocess.Popen(
            command, env=env, stdout=subprocess.PIPE, text=True
        )
        self.addCleanup(served.kill)
        assert served.stdout is not None
        self.addCleanup(served.stdout.close)
        url = cast("str", served.stdout.readline()).split()[-1]
        with cast("HTTPResponse", urllib.request.urlopen(url + "/notes", timeout=5)) as answer:
            self.assertEqual(cast("object", json.loads(answer.read())), [])
        served.send_signal(signal.SIGINT)
        self.assertEqual(served.wait(timeout=10), 0)
