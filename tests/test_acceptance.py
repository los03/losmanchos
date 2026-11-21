"""Kabul kapısı: kriter üretimi, tüm-takım doğrulaması, hakem dosyası koruması."""
import subprocess
from pathlib import Path
from agent import acceptance as A


def test_baseline_ve_expertise_kriterleri():
    base = A.baseline_criteria()
    assert any("test" in c.lower() for c in base)
    exp = {"steps": [{"done_when": "dosya oluştu"}, {"done_when": "-"}, {"action": "x"}]}
    crit = A.criteria_from_expertise(exp)
    assert crit == ["dosya oluştu"]


def _git_repo(tmp_path):
    r = tmp_path / "r"; (r / "tests").mkdir(parents=True)
    (r / "tests" / "test_x.py").write_text("def test_ok():\n    assert 1 == 1\n")
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-qm", "x"], check=True)
    return r


def test_full_suite_gecer(tmp_path):
    r = _git_repo(tmp_path)
    ok, summary = A.run_full_suite(r)
    assert ok, summary


def test_full_suite_basarisizi_yakalar(tmp_path):
    r = _git_repo(tmp_path)
    (r / "tests" / "test_x.py").write_text("def test_ko():\n    assert 1 == 2\n")
    ok, summary = A.run_full_suite(r)
    assert not ok and ("fail" in summary.lower() or "assert" in summary.lower())


def test_judge_files_degisikligi_yakalanir(tmp_path, monkeypatch):
    import config
    r = _git_repo(tmp_path)
    (r / "guard.py").write_text("# degisiklik\n")
    monkeypatch.setattr(config.CONFIG, "judge_files", ("guard.py",))
    touched = A.judge_files_touched(r)
    assert "guard.py" in touched


def test_verify_temiz_repoda_ok(tmp_path, monkeypatch):
    import config
    r = _git_repo(tmp_path)
    monkeypatch.setattr(config.CONFIG, "judge_files", ("guard.py",))
    ok, report = A.verify(r)
    assert ok and "Hakem dosyaları korunmuş" in report
