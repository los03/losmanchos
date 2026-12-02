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


# ── test kalitesi kuralı ──
REAL = "def test_{n}():\n    v = [1]\n    assert len(v) == 1\n"
TRIV = "def test_{n}():\n    assert True\n"


def _commit(r, msg):
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-qm", msg], check=True)


def _repo_with(tmp_path, src):
    r = tmp_path / "r"; (r / "tests").mkdir(parents=True)
    (r / "tests" / "test_x.py").write_text(src)
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    _commit(r, "base")
    return r


def test_kalite_degisiklik_yok(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a"))
    q = A.test_quality_delta(r)
    assert q == {"rev": "HEAD", "meaningful_delta": 0, "trivial_delta": 0}


def test_kalite_anlamsiz_test_artisi(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a"))
    (r / "tests" / "test_x.py").write_text(REAL.format(n="a") + TRIV.format(n="b") + TRIV.format(n="c"))
    q = A.test_quality_delta(r)
    assert q["trivial_delta"] == 2 and q["meaningful_delta"] == 0


def test_kalite_test_silme(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a") + REAL.format(n="b"))
    (r / "tests" / "test_x.py").write_text(REAL.format(n="a"))
    assert A.test_quality_delta(r)["meaningful_delta"] == -1


def test_kalite_yeni_test_dosyasi_ve_artis_ok(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a"))
    (r / "tests" / "test_y.py").write_text(REAL.format(n="z"))
    q = A.test_quality_delta(r)
    assert q["meaningful_delta"] == 1 and q["trivial_delta"] == 0


def test_baseline_evrim_commit_ise_head1(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a"))
    (r / "tests" / "test_x.py").write_text(REAL.format(n="a") + TRIV.format(n="b"))
    _commit(r, "evrim: tests/test_x.py (patch)")
    assert A._baseline_rev(r) == "HEAD~1"
    q = A.test_quality_delta(r)          # degisiklik zaten commit'li; HEAD~1'e gore fark gorulur
    assert q["rev"] == "HEAD~1" and q["trivial_delta"] == 1


def test_baseline_normal_commit_ise_head(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a"))
    assert A._baseline_rev(r) == "HEAD"


def test_git_yoksa_none(tmp_path):
    (tmp_path / "tests").mkdir()
    assert A.test_quality_delta(tmp_path) is None


def test_ilk_committe_head1_yok_none(tmp_path):
    r = _repo_with(tmp_path, REAL.format(n="a"))
    assert A.test_quality_delta(r, rev="HEAD~1") is None


def test_verify_kalite_ihlalini_reddeder(tmp_path, monkeypatch):
    import config
    r = _repo_with(tmp_path, REAL.format(n="a"))
    monkeypatch.setattr(config.CONFIG, "judge_files", ("guard.py",))
    monkeypatch.setattr(A, "run_full_suite", lambda b=None, timeout=180: (True, "ok"))
    ok, rep = A.verify(r)
    assert ok and "Test kalitesi korunmuş" in rep
    (r / "tests" / "test_x.py").write_text(REAL.format(n="a") + TRIV.format(n="b"))
    ok, rep = A.verify(r)
    assert not ok and "Anlamsız test eklendi" in rep
    (r / "tests" / "test_x.py").write_text("")
    ok, rep = A.verify(r)
    assert not ok and "Anlamlı test sayısı azaldı" in rep
