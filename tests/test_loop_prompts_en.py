"""agent/loop_prompts_en.py: Ingilizce sistem istemi — yer tutucular ve lean modun ihtiyaci olan bolumler."""
from agent.loop_prompts import _make_lean
from agent.loop_prompts_en import SYSTEM_BASE_EN


def test_yer_tutucular_mevcut():
    for ph in ("{name}", "{tone}", "{work_dir}", "{base_dir}", "{context}", "{brain}"):
        assert ph in SYSTEM_BASE_EN, ph


def test_lean_zorunlu_bolumleri_korur_ve_kisalir():
    lean = _make_lean(SYSTEM_BASE_EN)
    assert "RULES (ABSOLUTE)" in lean
    assert len(lean) < len(SYSTEM_BASE_EN) * 0.4          # lean mod gercekten kisa
