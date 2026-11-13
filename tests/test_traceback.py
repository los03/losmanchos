from tools.traceback import get_trace


def test_trace_show_empty():
    t = get_trace()
    t.data = []
    assert "boş" in t.show().lower() or t.show() == "(traceback boş)"
