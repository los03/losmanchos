"""SYSTEM_BASE yalın kalsın (her turda gider): boyut sınırı, kritik kurallar, yer tutucular, tek süslü parantez."""
from agent.loop_prompts import SYSTEM_BASE as S


def test_boyut_siniri():
    assert len(S) < 6200, len(S)


def test_yer_tutucular_duruyor():
    for ph in ("{name}", "{tone}", "{work_dir}", "{base_dir}", "{context}", "{brain}"):
        assert ph in S


def test_cift_suslu_ornek_yok():
    # parse_tool_call çift süslüyü reddeder; prompt onu öğretmemeli
    assert "{{" not in S and "}}" not in S


def test_kritik_kurallar_korunuyor():
    for k in ("patch_file", "grep_symbol", "read_range", "file_map", "affected_tests",
              "menu()", "self_edit", "py_compile", "DONE", "termux-change-repo"):
        assert k in S, k
    assert ("GOREV BASARISIZDIR" in S) or ("THE TASK HAS FAILED" in S)   # TR/EN ifadesi
    assert ("TURKISH" in S) or ("Turkce" in S) or ("Türkçe" in S) or ("TURKCE" in S.upper())  # kullaniciya cevap Turkce


def test_tekrar_yok():
    assert S.count("BUYUK DOSYA STRATEJISI") == 0
    assert S.count("self_edit YASAK") == 0


def test_sohbet_istemi_yalin_ve_kritik_kismi_tasir():
    from agent.loop_prompts import SYSTEM_LEAN as L
    assert len(L) < len(S) * 0.55, (len(L), len(S))
    for ph in ("{name}", "{tone}", "{context}", "{brain}"):
        assert ph in L
    assert "DONE" in L
    for kapali in ("termux-change-repo", "patch_file", "github_search"):
        assert kapali not in L, kapali
