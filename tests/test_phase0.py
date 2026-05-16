from zomato_recsys.cli import main


def test_health_exits_zero():
    assert main(["health"]) == 0


def test_version_exits_zero():
    assert main(["version"]) == 0
