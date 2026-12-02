from agent.context import get_context


def test_context_summary():
    c = get_context()
    s = c.summary()
    assert "dizin" in s.lower()
