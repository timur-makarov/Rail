def test_add(run):
    assert run("add", "2", "3") == "5"


def test_add_negative(run):
    assert run("add", "-2", "1") == "-1"
