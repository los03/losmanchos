"""bugbounty_auto: TEK komutla uçtan uca — kapsam onayı, recon/tarama, rapor dosyası, pano bildirimi."""
import json

import agent.bugbounty_auto as A


import pytest


@pytest.fixture(autouse=True)
def _pano_izole(monkeypatch):
    """Testler GERÇEK board/events.jsonl'a (ve sync=True ile git'e) görev yazmasın."""
    monkeypatch.setattr("agent.autopilot.add_task", lambda text, **k: "test-id")


def _stub_expert(monkeypatch, report="## r\n- [CRITICAL] x — http://t.io\n- [HIGH] y — http://t.io\n"):
    import agent.bugbounty as bb
    monkeypatch.setattr(bb, "run_expert_mode", lambda target, client, scanner, log=print: report)


def test_kapsam_dosyasi_yoksa_yes_ile_sormadan_konservatif_yazar(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _stub_expert(monkeypatch)
    monkeypatch.setattr("agent.scanner.ParallelScanner", lambda url: object())
    rep = A.run("t.io", auto_yes=True, use_llm=False, log=lambda *a: None)
    assert rep and (tmp_path / "state" / "scope" / "t.io.json").exists()
    j = json.loads((tmp_path / "state" / "scope" / "t.io.json").read_text())
    assert j["in"] == ["t.io", "*.t.io"]


def test_kapsam_dosyasi_varsa_sormaz_ve_kullanir(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "state" / "scope").mkdir(parents=True)
    (tmp_path / "state" / "scope" / "t.io.json").write_text(json.dumps({"in": ["*.t.io"], "out": []}))
    _stub_expert(monkeypatch)
    monkeypatch.setattr("agent.scanner.ParallelScanner", lambda url: object())

    def patlar(*a, **k):
        raise AssertionError("input() cagrilmamali")
    monkeypatch.setattr("builtins.input", patlar)
    rep = A.run("t.io", auto_yes=False, use_llm=False, log=lambda *a: None)
    assert rep


def test_onay_verilmezse_iptal_ve_tarama_yapilmaz(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr("builtins.input", lambda *_a, **_k: "h")
    called = []
    monkeypatch.setattr("agent.bugbounty.run_expert_mode", lambda *a, **k: called.append(1) or "x")
    rep = A.run("t.io", auto_yes=False, use_llm=False, log=lambda *a: None)
    assert rep == "" and called == []


def test_rapor_dosyaya_yazilir_ve_bulundu_bildirimi(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _stub_expert(monkeypatch)
    monkeypatch.setattr("agent.scanner.ParallelScanner", lambda url: object())
    added = []
    monkeypatch.setattr("agent.autopilot.add_task", lambda text, **k: added.append(text) or "id1")
    rep = A.run("t.io", auto_yes=True, use_llm=False, log=lambda *a: None)
    files = list((tmp_path / "reports" / "bugbounty").glob("t.io-*.md"))
    assert len(files) == 1 and files[0].read_text() == rep
    assert added and "bugbounty" in added[0]


def test_az_bulgu_varsa_bildirim_yok(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    _stub_expert(monkeypatch, report="## r\nbulgu yok\n")
    monkeypatch.setattr("agent.scanner.ParallelScanner", lambda url: object())
    added = []
    monkeypatch.setattr("agent.autopilot.add_task", lambda text, **k: added.append(text) or "id1")
    A.run("t.io", auto_yes=True, use_llm=False, log=lambda *a: None)
    assert added == []


def test_llm_yoksa_client_kurulmaz(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    seen = {}

    def expert(target, client, scanner, log=print):
        seen["client"] = client
        return "## r\n"
    monkeypatch.setattr("agent.bugbounty.run_expert_mode", expert)
    monkeypatch.setattr("agent.scanner.ParallelScanner", lambda url: object())
    A.run("t.io", auto_yes=True, use_llm=False, log=lambda *a: None)
    assert seen["client"] is None
