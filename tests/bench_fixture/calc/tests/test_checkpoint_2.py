def test_mul(run):
    assert run("mul", "2", "3") == "6"


def test_mul_zero(run):
    assert run("mul", "0", "7") == "0"
