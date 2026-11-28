"""agent/livesync.py: canlı git senkronu (bare 'sunucu' + klon)."""
import subprocess

import pytest

from agent import livesync as ls
from config import CONFIG

TOK = "ghp_" + "A" * 36


def sh(cwd, *a):
    return subprocess.run(a, cwd=str(cwd), capture_output=True, text=True, check=True).stdout


@pytest.fixture
def env(tmp_path, monkeypatch):
    bare = tmp_path / "srv.git"
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", ls.BRANCH, str(bare))
    r = tmp_path / "r"
    sh(tmp_path, "git", "clone", "-q", str(bare), str(r))
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        sh(r, "git", "config", k, v)
    sh(r, "git", "checkout", "-q", "-b", ls.BRANCH)
    (r / "README.md").write_text("x")
    sh(r, "git", "add", "-A")
    sh(r, "git", "commit", "-q", "-m", "init")
    sh(r, "git", "push", "-q", "origin", ls.BRANCH)
    sh(r, "git", "branch", "-q", f"--set-upstream-to=origin/{ls.BRANCH}")
    monkeypatch.setattr(CONFIG, "base_dir", r)
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setenv("GH_TOKEN", TOK)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)  # token() yedeği; host env sızmasın
    return r, bare


def remote_files(bare):
    return sh(bare, "git", "ls-tree", "-r", "--name-only", ls.BRANCH).split()


def test_yeni_dosya_pushlanir(env):
    r, bare = env
    (r / "notes.md").write_text("merhaba")
    res = ls.sync("not", run_tests=False)
    assert res["action"] == "pushed" and "canlı:" in res["msg"]
    assert "notes.md" in remote_files(bare)
    assert sh(bare, "git", "log", "-1", "--format=%s", ls.BRANCH).strip() == "live: not"
    assert ls.sync("", run_tests=False)["action"] == "nochange"


def test_yerel_commit_de_pushlanir_evrim_senaryosu(env):
    r, bare = env
    (r / "evrim.py").write_text("x = 1\n")
    sh(r, "git", "add", "-A")
    sh(r, "git", "commit", "-q", "-m", "evrim: x")
    assert ls.sync("", run_tests=False)["action"] == "pushed"
    assert "evrim.py" in remote_files(bare)


def test_hakem_dosyasi_ve_sirlar_cikarilir(env):
    r, bare = env
    (r / "guard.py").write_text("x = 1\n")
    (r / ".env").write_text("A=1")
    (r / "my_token.txt").write_text("sir")
    (r / "ok.md").write_text("ok")
    res = ls.sync("x", run_tests=False)
    assert res["action"] == "pushed" and "hariç" in res["msg"]
    got = remote_files(bare)
    assert "ok.md" in got and "guard.py" not in got and ".env" not in got and "my_token.txt" not in got


def test_sozdizimi_hatasi_kapida_durur(env):
    r, bare = env
    (r / "bozuk.py").write_text("def (:\n")
    res = ls.sync("x", run_tests=False)
    assert res["action"] == "gated" and "sözdizimi" in res["msg"]
    assert "bozuk.py" not in remote_files(bare)
    assert sh(r, "git", "diff", "--cached", "--name-only").strip() == ""   # unstage edildi, dosya duruyor
    assert (r / "bozuk.py").exists()


def test_dal_yanlissa_ve_token_yoksa_atlar(env, monkeypatch):
    r, _ = env
    monkeypatch.delenv("GH_TOKEN")
    assert "token yok" in ls.sync("x")["msg"]
    monkeypatch.setenv("GH_TOKEN", TOK)
    sh(r, "git", "checkout", "-q", "-b", "baska")
    assert ls.sync("x")["action"] == "skip"


def test_token_env_sonra_dosya(env, monkeypatch):
    assert ls.token() == TOK
    monkeypatch.delenv("GH_TOKEN")
    assert ls.token() == ""
    ls.save_token(TOK + "\n")
    assert ls.token() == TOK
    assert oct((CONFIG.state_dir / "gh_token").stat().st_mode)[-3:] == "600"


def test_work_yansitma_boyut_ve_uzanti_siniri(env):
    r, _ = env
    w = CONFIG.work_dir
    (w / "sub").mkdir(parents=True)
    (w / "sub" / "a.svg").write_text("<svg/>")
    (w / "app.apk").write_bytes(b"x")
    (w / "big.txt").write_bytes(b"x" * (ls.MIRROR_MAX + 1))
    (w / "state_token.json").write_text("{}")
    assert ls.mirror_work() == ["sub/a.svg"]
    assert (r / "live" / "work" / "sub" / "a.svg").exists()
    assert ls.mirror_work() == []                      # değişmeyen tekrar kopyalanmaz


def test_work_ciktisi_syncle_gider(env):
    r, bare = env
    CONFIG.work_dir.mkdir(parents=True)
    (CONFIG.work_dir / "cizim.svg").write_text("<svg/>")
    assert ls.sync("", run_tests=False)["action"] == "pushed"
    assert "live/work/cizim.svg" in remote_files(bare)


def test_gunluk_satiri_redakte(env):
    r, _ = env
    ls.log_line(f"komut {TOK} calistir", True, "ok " + TOK)
    txt = (r / "live" / "log.md").read_text(encoding="utf-8")
    assert TOK not in txt and "✓" in txt and "komut" in txt


def test_push_reddedilirse_rebase_ile_toparlar(env, tmp_path):
    r, bare = env
    o = tmp_path / "o"
    sh(tmp_path, "git", "clone", "-q", "-b", ls.BRANCH, str(bare), str(o))
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        sh(o, "git", "config", k, v)
    (o / "baskasi.md").write_text("b")
    sh(o, "git", "add", "-A")
    sh(o, "git", "commit", "-q", "-m", "baska oturum")
    sh(o, "git", "push", "-q", "origin", ls.BRANCH)
    (r / "benim.md").write_text("m")
    assert ls.sync("x", run_tests=False)["action"] == "pushed"
    got = remote_files(bare)
    assert "baskasi.md" in got and "benim.md" in got


def test_gecerli_py_kapidan_gecer_ve_pushlanir(env):
    """Regresyon: py_compile(cfile=devnull) geçerli kodu da reddediyordu (py3.12)."""
    r, bare = env
    (r / "yeni_modul.py").write_text("def f():\n    return 1\n")
    assert ls.sync("py", run_tests=False)["action"] == "pushed"
    assert "yeni_modul.py" in remote_files(bare)
