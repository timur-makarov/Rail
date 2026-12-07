import shlex
import subprocess

import pytest


def pytest_addoption(parser):
    parser.addoption("--entrypoint", action="store", required=True)
    parser.addoption("--checkpoint", action="store", required=True)


@pytest.fixture(scope="session")
def run(request):
    argv = shlex.split(request.config.getoption("--entrypoint"))

    def call(*args):
        return subprocess.run([*argv, *args], capture_output=True, text=True, timeout=30).stdout.strip()

    return call
