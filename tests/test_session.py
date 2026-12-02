from agent.session import get_session


def test_session_recoverable_empty():
    s = get_session()
    s.clear()
    assert not s.is_recoverable()


def test_session_save_load():
    s = get_session()
    s.save(current_task="test", current_step=2, plan=["a", "b"])
    assert s.get("current_task") == "test"
    assert s.get("current_step") == 2
    s.clear()
