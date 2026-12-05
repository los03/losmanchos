"""git_analyzer birim testleri: ajanın kendini-geliştirme için kod/git analizi.

full_report evrim yoluna 'neye bakmalı' bağlamı verir (sık değişen dosyalar,
TODO, testsiz modüller). Yanlış analiz evrimi yanlış hedefe yönlendirir."""
import subprocess
from pathlib import Path
import pytest
from agent import git_analyzer as GA


# ─── git gerektirmeyen dosya taramaları ───

def test_todo_scan_bulur_ve_dislar(tmp_path):
    (tmp_path / "a.py").write_text("x = 1  # TODO: şunu düzelt\ndef f():\n    pass  # FIXME acil\n",
                                   encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "c.py").write_text("# TODO: görünmemeli\n", encoding="utf-8")
    out = GA.todo_scan(tmp_path)
    assert "TODO" in out and "şunu düzelt" in out and "FIXME" in out
    assert "görünmemeli" not in out          # __pycache__ dışlandı


def test_todo_scan_yoksa_mesaj(tmp_path):
    (tmp_path / "temiz.py").write_text("x = 1\n", encoding="utf-8")
    assert "TODO/FIXME yok" in GA.todo_scan(tmp_path)


def test_todo_scan_max_results(tmp_path):
    lines = "\n".join(f"# TODO: iş {i}" for i in range(20))
    (tmp_path / "cok.py").write_text(lines, encoding="utf-8")
    out = GA.todo_scan(tmp_path, max_results=5)
    assert len(out.splitlines()) == 5


def test_missing_tests(tmp_path):
    (tmp_path / "agent").mkdir()
    (tmp_path / "tests").mkdir()
    (tmp_path / "agent" / "var.py").write_text("x=1\n", encoding="utf-8")
    (tmp_path / "agent" / "yok.py").write_text("y=1\n", encoding="utf-8")
    (tmp_path / "agent" / "__init__.py").write_text("", encoding="utf-8")
    (tmp_path / "tests" / "test_var.py").write_text("def test(): pass\n", encoding="utf-8")
    out = GA.missing_tests(tmp_path)
    assert "yok.py" in out and "var.py" not in out and "__init__" not in out


def test_missing_tests_agent_yoksa(tmp_path):
    assert "agent dizini yok" in GA.missing_tests(tmp_path)


def test_run_hatali_komut_yakalar(tmp_path):
    out = GA._run(["git", "bu-komut-yok-xyz"], tmp_path)
    # ya stderr'li çıktı ya da hata string'i; çökmez
    assert isinstance(out, str)


# ─── gerçek geçici git deposu ───

@pytest.fixture
def gitrepo(tmp_path):
    def g(*args):
        subprocess.run(["git", *args], cwd=tmp_path, check=True,
                       capture_output=True, text=True)
    try:
        g("init", "-q")
        g("config", "user.email", "t@t.t")
        g("config", "user.name", "t")
        (tmp_path / "f.py").write_text("v = 1\n", encoding="utf-8")
        g("add", "-A")
        g("commit", "-q", "-m", "ilk commit")
        (tmp_path / "f.py").write_text("v = 2\n", encoding="utf-8")
        g("add", "-A")
        g("commit", "-q", "-m", "ikinci commit")
    except Exception:
        pytest.skip("git yok veya çalışmadı")
    return tmp_path


def test_git_summary_repo_yoksa(tmp_path):
    assert "git repo yok" in GA.git_summary(tmp_path)


def test_git_summary_commitleri_gosterir(gitrepo):
    out = GA.git_summary(gitrepo)
    assert "ilk commit" in out and "ikinci commit" in out


def test_recent_patterns_git_yoksa(tmp_path):
    assert "git yok" in GA.recent_patterns(tmp_path)


def test_recent_patterns_degisen_dosya(gitrepo):
    out = GA.recent_patterns(gitrepo, days=3650)
    assert "f.py" in out


def test_full_report_birlesik(gitrepo):
    (gitrepo / "agent").mkdir()
    (gitrepo / "agent" / "m.py").write_text("# TODO: bir şey\n", encoding="utf-8")
    out = GA.full_report(gitrepo)
    assert "GIT GECMISI" in out and "TODO/FIXME" in out and "TESTI OLMAYAN" in out


def test_missing_tests_test_adli_modulu_dogru_eslestirir(tmp_path):
    """tests/test_test_runner.py, agent/test_runner.py'nin testidir ('test_' onekini yalniz basta sil)."""
    (tmp_path / "agent").mkdir(); (tmp_path / "tests").mkdir()
    (tmp_path / "agent" / "test_runner.py").write_text("x=1\n", encoding="utf-8")
    (tmp_path / "agent" / "baska.py").write_text("x=1\n", encoding="utf-8")
    (tmp_path / "tests" / "test_test_runner.py").write_text("", encoding="utf-8")
    out = GA.missing_tests(tmp_path)
    assert "test_runner" not in out and "baska.py" in out
