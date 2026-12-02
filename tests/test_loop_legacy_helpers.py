"""_legacy_task_loop hazırlık yardımcıları (saf mantık kilidi)."""
import pytest

from agent.loop import cap_plan, extract_task_target, is_repeat_request


@pytest.mark.parametrize("msg", ["aynısını yap", "TEKRAR YAP lütfen", "önceki gibi olsun",
                                 "yeniden yap"])
def test_tekrar_istegi_true(msg):
    assert is_repeat_request(msg) is True


@pytest.mark.parametrize("msg", ["", None, "yeni bir tarama yap", "tekrarla"])
def test_tekrar_istegi_false(msg):
    assert is_repeat_request(msg) is False


def test_hedef_cikarimi():
    assert extract_task_target("example.com tara") == "http://example.com"
    assert extract_task_target("bak https://a.org/x?y=1, sonra") == "https://a.org/x?y=1"
    assert extract_task_target("hedef yok") == ""
    assert extract_task_target(None) == ""


@pytest.mark.parametrize("domain,limit", [("apk", 4), ("web", 4), ("android", 4),
                                          ("genel", 2), ("", 2)])
def test_plan_siniri(domain, limit):
    plan = list("abcdef")
    assert cap_plan(plan, domain) == plan[:limit]


def test_kisa_plan_degismez():
    assert cap_plan(["a"], "web") == ["a"]
