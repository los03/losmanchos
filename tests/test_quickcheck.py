from agent.quickcheck import all_ok, summarize_results


def test_all_ok_empty():
    assert all_ok([])


def test_all_ok_true():
    assert all_ok([{"ok": True}, {"ok": True}])


def test_all_ok_false():
    assert not all_ok([{"ok": True}, {"ok": False}])


def test_summarize_empty():
    assert summarize_results([]) == ""
