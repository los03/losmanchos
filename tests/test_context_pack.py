"""context_pack: genel görev bağlamı (skill+graf+obs)."""
from agent import context_pack


def test_for_task_returns_string():
    text = context_pack.for_task("dosya ara python", budget_chars=2500)
    assert isinstance(text, str)
    # skill dosya-ara veya graf veya boş (ortam bağımlı değil — hata atmamalı)
    assert len(text) < 3000


def test_observe_no_crash():
    context_pack.observe("test", "unit test observe")
