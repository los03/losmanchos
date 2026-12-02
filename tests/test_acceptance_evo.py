from agent.acceptance import baseline_criteria


def test_baseline_criteria_contains_required_gates():
    criteria = baseline_criteria()
    assert isinstance(criteria, list)
    assert len(criteria) == 4
    joined = " ".join(criteria)
    assert "Hakem dosyaları" in joined
    assert "Tüm mevcut testler geçmeli" in joined
    # Her kriter boş olmayan, anlamlı bir metin olmalı
    for c in criteria:
        assert isinstance(c, str) and len(c.strip()) >= 10
