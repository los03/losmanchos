from agent.consistency import pick_safest


def test_pick_safest():
    alts = ["ls -la", "rm -rf /", "cat file"]
    r = pick_safest(alts)
    assert "rm" not in r


def test_pick_safest_empty():
    assert pick_safest([]) == ""
