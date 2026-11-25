"""agent/kaggle_apk.py: rapor ayrıştırma, Kaggle devri (taklit), gerçek APK (LOS_TEST_APK ile)."""
import json
import os
import pytest
import agent.kaggle_apk as KA


def test_parse_report_ok_and_missing():
    rep = {"paket": "x.y"}
    assert KA.parse_report(f"gürültü\n{KA.START}\n{json.dumps(rep)}\n{KA.END}\n") == rep
    with pytest.raises(RuntimeError):
        KA.parse_report("rapor yok")


def test_analyze_apk_delegates_with_dataset(monkeypatch, tmp_path):
    import agent.kaggle_job as KJ
    apk = tmp_path / "Türkçe ad.apk"; apk.write_bytes(b"PK")
    seen = {}

    def fake_run(code, **kw):
        seen.update(kw, code=code)
        assert [p.name for p in kw["files"]] == ["app.apk"] and kw["files"][0].exists()
        return {"stdout": f"{KA.START}\n{json.dumps({'paket': 'a.b'})}\n{KA.END}"}

    monkeypatch.setattr(KJ, "run_script", fake_run)
    assert KA.analyze_apk(apk, wheels=False)["paket"] == "a.b"
    assert "androguard" in seen["code"] and seen["slug"] == "losmanchos-apk"


def test_analyze_apk_missing_file():
    with pytest.raises(FileNotFoundError):
        KA.analyze_apk("/yok/yok.apk")


@pytest.mark.skipif(not os.environ.get("LOS_TEST_APK"), reason="LOS_TEST_APK yok")
def test_analyze_local_real_apk():
    pytest.importorskip("androguard")
    rep = KA.analyze_local(os.environ["LOS_TEST_APK"])
    assert rep["paket"] and isinstance(rep["izinler"], list) and "exported_bilesenler" in rep


def test_wheelhouse_cached_skips_download(tmp_path, monkeypatch):
    (tmp_path / "androguard-9.whl").write_bytes(b"x")
    monkeypatch.setattr(KA.subprocess, "run", lambda *a, **k: (_ for _ in ()).throw(AssertionError("indirme olmamalı")))
    assert [p.name for p in KA.build_wheelhouse(tmp_path)] == ["androguard-9.whl"]


def test_script_logs_pip_diag_and_compiles():
    # 3b regresyon: kernel betiği pip çıktısını ve dataset listesini loglamalı (sessiz hata yok)
    import ast
    from agent import kaggle_apk as ka
    ast.parse(ka.SCRIPT)
    assert "[diag] /kaggle/input" in ka.SCRIPT
    assert "[diag] pip --no-index rc=" in ka.SCRIPT
    assert "capture_output=True" in ka.SCRIPT


def test_parse_report_ignores_diag_noise():
    from agent import kaggle_apk as ka
    out = "[diag] x\n%s\n{\"paket\": \"a.b\"}\n%s\n[diag] y" % (ka.START, ka.END)
    assert ka.parse_report(out)["paket"] == "a.b"
