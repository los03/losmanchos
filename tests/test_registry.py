from tools.registry import get_registry


def test_registry_load():
    reg = get_registry()
    assert isinstance(reg.list_tools(), list)
