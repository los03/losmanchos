"""Yalın evrim: TEK LLM çağrısıyla mutasyon (LLM'i az kullan)."""
import pytest


def _loop(client):
    from agent.loop import AgentLoop
    lp = AgentLoop.__new__(AgentLoop)
    lp.on_info = lambda s: None
    lp.on_success = lambda s: None
    lp.on_error = lambda s: None
    lp.client = client
    return lp


def test_tek_cagriyla_iyilestirir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "agent").mkdir(); (tmp_path / "tests").mkdir()
    f = tmp_path / "agent" / "mod.py"
    f.write_text("def topla(a, b):\n    return a + b\n\n\ndef carp(a, b):\n    return a * b\n")
    (tmp_path / "tests" / "test_mod.py").write_text("def test_x():\n    assert 1 == 1\n")
    new_file = 'def topla(a, b):\n    """iki sayıyı topla."""\n    return a + b\n\n\ndef carp(a, b):\n    """çarp."""\n    return a * b\n'
    class C:
        calls = 0
        def complete(self, prompt, task_type="chat"):
            C.calls += 1
            yield f"```python\n{new_file}```"
    lp = _loop(C())
    monkeypatch.setattr(lp, "_git_head", lambda: "")
    ch, note = lp._evolve_once_lean("agent/mod.py")
    assert ch is True and C.calls == 1          # TEK çağrı
    assert "docstring" in f.read_text() or "iki sayıyı" in f.read_text()


def test_NONE_degisiklik_yapmaz(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "agent").mkdir(); (tmp_path / "tests").mkdir()
    f = tmp_path / "agent" / "mod.py"; f.write_text("x = 1\n")
    (tmp_path / "tests" / "test_mod.py").write_text("def test_x():\n    assert True\n")
    class C:
        def complete(self, prompt, task_type="chat"): yield "NONE"
    lp = _loop(C())
    ch, note = lp._evolve_once_lean("agent/mod.py")
    assert ch is False and "yok" in note and f.read_text() == "x = 1\n"


def test_sozdizimi_hatasi_reddedilir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "agent").mkdir(); (tmp_path / "tests").mkdir()
    f = tmp_path / "agent" / "mod.py"; f.write_text("def f():\n    return 1\n" * 3)
    _long = "# dolgu satiri\n" * 20
    (tmp_path / "tests" / "test_mod.py").write_text("def test_x():\n    assert True\n")
    # bozuk ama src ile benzer uzunlukta çıktı (kısa-çıktı kontrolüne takılmasın)
    bozuk = "def f(:\n    return 1\n" + "# dolgu\n" * 5
    class C:
        def complete(self, prompt, task_type="chat"): yield f"```python\n{bozuk}```"
    lp = _loop(C())
    f.write_text("def f():\n    return 1\n" + "# dolgu\n" * 5)   # src de benzer uzunlukta
    ch, note = lp._evolve_once_lean("agent/mod.py")
    assert ch is False and ("sözdizimi" in note or "kısal" in note)


def test_candidates_hakem_disi(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "judge_files", ("agent/guard_like.py",))
    (tmp_path / "agent").mkdir(); (tmp_path / "tests").mkdir()
    for nm in ("iyi", "guard_like"):
        (tmp_path / "agent" / f"{nm}.py").write_text("x=1\n")
        (tmp_path / "tests" / f"test_{nm}.py").write_text("def test_x():\n    assert True\n")
    lp = _loop(None)
    c = lp._lean_candidates()
    assert "agent/iyi.py" in c and "agent/guard_like.py" not in c   # hakem hariç
