"""SYSTEM_BASE yalın kalsın (her turda gider): boyut sınırı, kritik kurallar, yer tutucular, tek süslü parantez."""
from agent.loop_prompts import SYSTEM_BASE as S


def test_boyut_siniri():
    assert len(S) < 8500, len(S)


def test_yer_tutucular_duruyor():
    for ph in ("{name}", "{tone}", "{work_dir}", "{base_dir}", "{context}", "{brain}"):
        assert ph in S


def test_cift_suslu_ornek_yok():
    # parse_tool_call çift süslüyü reddeder; prompt onu öğretmemeli
    assert "{{" not in S and "}}" not in S


def test_kritik_kurallar_korunuyor():
    for k in ("patch_file", "grep_symbol", "read_range", "file_map", "affected_tests",
              "menu()", "self_edit", "py_compile", "GOREV BASARISIZDIR", "DONE", "termux-change-repo"):
        assert k in S, k


def test_tekrar_yok():
    assert S.count("BUYUK DOSYA STRATEJISI") == 0
    assert S.count("self_edit YASAK") == 0
