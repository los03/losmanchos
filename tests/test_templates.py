from agent.templates import get_templates


def test_templates_save():
    t = get_templates()
    before = len(t.data)
    t.save_template("test gorev xyz", ["a", "b"])
    assert len(t.data) >= before
