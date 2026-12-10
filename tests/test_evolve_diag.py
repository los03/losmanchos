"""agent/evolve_diag.py: ders defteri + testsiz modül + uzun fonksiyon kanıtı (sahte depo, LLM yok)."""
from agent import evolve_diag as D


def _repo(tmp_path):
    (tmp_path / "agent").mkdir()
    (tmp_path / "tools").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "agent" / "guard.py").write_text("x = 1\n" * 500)           # hakem: listeye girmez
    (tmp_path / "agent" / "_gizli.py").write_text("x = 1\n" * 500)          # _ önekli: girmez
    (tmp_path / "agent" / "testli.py").write_text("def a():\n    return 1\n")
    (tmp_path / "agent" / "testsiz_buyuk.py").write_text("y = 1\n" * 300)
    (tmp_path / "tools" / "testsiz_kucuk.py").write_text("y = 1\n" * 10)
    (tmp_path / "tests" / "test_a.py").write_text("from agent import testli\n")
    return tmp_path


def test_untested_hakem_ve_gizli_haric_buyukten_kucuge(tmp_path):
    r = _repo(tmp_path)
    u = D.untested(r)
    assert u == ["agent/testsiz_buyuk.py (300 sat)", "tools/testsiz_kucuk.py (10 sat)"]


def test_long_functions_ast_esik(tmp_path):
    r = _repo(tmp_path)
    body = "def kisa():\n    pass\n\ndef uzun():\n" + "    x = 1\n" * 120
    (r / "agent" / "uzunmod.py").write_text(body)
    (r / "agent" / "bozuk.py").write_text("def (:\n")                        # SyntaxError atlanır
    lf = D.long_functions(r)
    assert len(lf) == 1 and lf[0].startswith("agent/uzunmod.py:uzun (")


def test_lessons_fikirsizleri_atar_ve_sinirlar():
    rows = [{"action": "hata", "msg": "LLM yok", "idea": ""}] + [
        {"action": "revert", "msg": "test kırıldı", "idea": "fikir %d" % i} for i in range(10)]
    ls = D.lessons(rows, limit=3)
    assert len(ls) == 3 and ls[-1].startswith("[revert] fikir 9") and "LLM yok" not in " ".join(ls)


def test_diagnose_kisa_ve_hata_toleransli(tmp_path):
    r = _repo(tmp_path)
    t = D.diagnose(r, [{"action": "done", "idea": "x", "msg": "ok"}])
    assert "SON DENEMELER" in t and "TESTSİZ MODÜLLER" in t and len(t) <= D.MAX_CHARS
    assert D.diagnose(tmp_path / "yok", None) == ""                          # olmayan dizin → boş, istisna yok


def test_lessons_ayni_fikri_toplar():
    rows = [{"action": "done", "idea": "testsiz modüle test ekle", "msg": ""}] * 5 + [{"action": "revert", "idea": "b", "msg": "x"}]
    ls = D.lessons(rows)
    assert ls == ["[done] testsiz modüle test ekle ×5 ()", "[revert] b (x)"]


def test_open_handoff_acik_maddeler(tmp_path):
    (tmp_path / "HANDOFF.md").write_text(
        "- [2026-12-05] [x] bitti\n- [2026-12-05] [ ] yarim is A\n- [2026-12-04] [~] kismi is B\n")
    assert D.open_handoff(tmp_path) == ["yarim is A", "kismi is B"]
    assert D.open_handoff(tmp_path / "yok") == []


def test_dead_code_hakem_haric(tmp_path):
    nodes = {"agent/olu.py": {"kind": "src", "imported_by": [], "dynamic": False},
             "agent/guard.py": {"kind": "src", "imported_by": [], "dynamic": False},
             "agent/canli.py": {"kind": "src", "imported_by": ["x"], "dynamic": False}}
    assert D.dead_code(tmp_path, nodes=nodes) == ["agent/olu.py"]


def test_broken_tests_toplama_hatasi(tmp_path):
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_ok.py").write_text("def test_a():\n    assert True\n")
    (tmp_path / "tests" / "test_kirik.py").write_text("import yok_boyle_modul\n")
    D._BT.update(at=0.0, v=[])
    assert D.broken_tests(tmp_path, ttl=0) == ["tests/test_kirik.py"]
    D._BT.update(at=0.0, v=[])


def test_oto_evrim_istemi_gercek_kaniti_tasir(monkeypatch):
    """Uçtan uca: idle_evolve.propose → LLM'e giden istem diagnose kanıtını (açık HANDOFF) içerir."""
    from agent import idle_evolve as IE
    D._BT.update(at=9e12, v=["tests/test_sahte_kirik.py"])         # önbellekte kırık test: pytest koşmasın
    monkeypatch.setattr(D, "open_handoff", lambda *a, **k: ["sahte açık iş"])   # gerçek HANDOFF'a bağımlı olma
    seen = []

    class Fake:
        def complete(self, prompt, task_type="chat"):
            seen.append(prompt)
            return iter(["loop.py uzun fonksiyonu böl"])

    assert IE.propose(client=Fake()) == "loop.py uzun fonksiyonu böl"
    assert "KIRIK TEST (toplanamıyor): tests/test_sahte_kirik.py" in seen[0]
    assert "AÇIK HANDOFF" in seen[0]
    D._BT.update(at=0.0, v=[])


def test_open_handoff_kullanici_tarafi_maddeleri_elenir(tmp_path):
    (tmp_path / "HANDOFF.md").write_text(
        "- [2026-12-03] [~] TERMUX DOGRULAMA (kullanici telefonda): git pull\n"
        "- [2026-12-04] [~] sizdirilan token iptal edilmeli\n"
        "- [2026-12-04] [~] loop.py'yi bol\n")
    assert D.open_handoff(tmp_path) == ["loop.py'yi bol"]
