"""autopilot: `status --kisa` (<=8 satır) ve her turda reports/son.md (<=10 satır)."""
import subprocess

import pytest

from agent import autopilot as ap
from config import CONFIG


def sh(cwd, *a):
    return subprocess.run(a, cwd=str(cwd), capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repo(tmp_path, monkeypatch):
    """Gerçekçi düzen: bare 'sunucu' + klon (pano commit/push akışı çalışsın)."""
    bare = tmp_path / "srv.git"
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", ap.BRANCH, str(bare))
    r = tmp_path / "r"
    sh(tmp_path, "git", "clone", "-q", str(bare), str(r))
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        sh(r, "git", "config", k, v)
    sh(r, "git", "checkout", "-q", "-b", ap.BRANCH)
    (r / ".gitignore").write_text("state/\n")
    (r / ".gitattributes").write_text("board/events.jsonl merge=union\n")
    (r / "board").mkdir()
    (r / "board" / "events.jsonl").write_text("")
    sh(r, "git", "add", "-A")
    sh(r, "git", "commit", "-q", "-m", "init")
    sh(r, "git", "push", "-q", "origin", ap.BRANCH)
    monkeypatch.setattr(CONFIG, "base_dir", r)
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path / "state")
    return r


def test_kisa_ozet_en_cok_8_satir_ve_icerik(repo):
    for i in range(20):
        ap.add_task(f"görev {i}")
    ap.append_event("claim", id=next(iter(ap.fold(ap.read_events()))), who="A")
    out = ap.kisa_ozet()
    lines = out.splitlines()
    assert len(lines) <= 8
    assert "açık 19" in lines[0] and "sahipli 1" in lines[0]
    assert any(ln.startswith("▶ ") for ln in lines) and any(ln.startswith("○ ") for ln in lines)
    assert any(ln.startswith("son olay: claim") for ln in lines)
    assert any(ln.startswith("son commit: ") and "board" in ln for ln in lines)


def test_status_kisa_cli(repo, monkeypatch, capsys):
    monkeypatch.setattr(ap, "pull", lambda: True)
    ap.add_task("tek görev")
    assert ap.main(["status", "--kisa"]) == 0
    out = capsys.readouterr().out.strip().splitlines()
    assert 2 <= len(out) <= 8 and out[0].startswith("pano:")


def test_done_raporu_yazilir_ve_ana_commite_girer(repo):
    tid = ap.add_task("dosya ekle")
    runner = lambda p: ((repo / "yeni.txt").write_text("x") or True, "ok")
    r = ap.run_once(runner=runner, gate=lambda: (True, ""), who="A")
    assert r["action"] == "done"
    rep = (repo / "reports" / "son.md").read_text(encoding="utf-8")
    assert len(rep.splitlines()) <= 10
    assert tid in rep and "done" in rep and "yeni.txt" in rep and "sn" in rep
    assert "reports/son.md" in sh(repo, "git", "ls-files")
    assert sh(repo, "git", "status", "--porcelain").strip() == ""


def test_fail_raporu_yazilir_agac_temiz_kalir(repo):
    tid = ap.add_task("kötü iş")
    runner = lambda p: ((repo / "cop.txt").write_text("x") or True, "ok")
    r = ap.run_once(runner=runner, gate=lambda: (False, "yeni kırık"), who="A")
    assert r["action"] == "fail"
    rep = (repo / "reports" / "son.md").read_text(encoding="utf-8")
    assert len(rep.splitlines()) <= 10
    assert tid in rep and "fail" in rep and "cop.txt" in rep       # geri alınan dosya raporda görünür
    assert not (repo / "cop.txt").exists()
    assert sh(repo, "git", "status", "--porcelain").strip() == ""  # sonraki tur 'yerel değişiklik' diye atlamaz


def test_rapor_hatasi_otopiloti_bozmaz(repo, monkeypatch):
    ap.add_task("iş")
    monkeypatch.setattr(ap.Path, "write_text", lambda *a, **k: (_ for _ in ()).throw(OSError("disk")))
    r = ap.run_once(runner=lambda p: (True, ""), gate=lambda: (True, ""), who="A")
    assert r["action"] == "fail"           # değişiklik yok → fail; ama istisna fırlamadı
