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


def test_evrim_bolumu_kritik_kurallari_korur():
    """Bolum sikistirildi; arac biçimi ve zorunlu kurallar kaybolmamali."""
    sec = SYSTEM_BASE_EN[SYSTEM_BASE_EN.index("## SELF-INSPECTION"):]
    for k in ("TOOL: tool_name(", "file_map", "read_range", "patch_file", "grep_symbol",
              "affected_tests", "py_compile", "NEVER delete menu()", "ui/render.py",
              "NEVER `ls -la {work_dir}`", "self_read", "4 steps", "you stopped",
              "EVOLUTION mode", "TASK mode", "{base_dir}", "{work_dir}"):
        assert k in sec, k
    assert sec.count("TOOL:") >= 5


def test_istem_boyut_siniri():
    # her sohbet-disi cagrida gider: sessizce sismesin (≈1650 tok -> sinir ~1800 tok)
    assert len(SYSTEM_BASE_EN) < 6300
