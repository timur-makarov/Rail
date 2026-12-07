import pytest


def test_add(run):
    assert run("add", "2", "3") == "5"


def test_add_negative(run):
    assert run("add", "-2", "1") == "-1"


def test_only_at_the_first_checkpoint(run, request):
    if request.config.getoption("--checkpoint") != "checkpoint_1":
        pytest.skip("applies only to checkpoint 1")
    assert run("add", "0", "0") == "0"
