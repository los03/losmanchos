import json
import subprocess

import pytest

from agent import autopilot as ap


def _sh(d, *a):
    subprocess.run(["git", *a], cwd=str(d), check=True, capture_output=True, text=True)


def _commit(d, name, msg):
    (d / name).write_text(msg)
    _sh(d, "add", "-A")
    _sh(d, "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "-m", msg)


@pytest.fixture
def repo(tmp_path, monkeypatch):
    _sh(tmp_path, "init", "-q")
    _commit(tmp_path, "a.txt", "ilk commit")
    monkeypatch.setattr(ap, "_root", lambda: tmp_path)
    return tmp_path


def _changes(d):
    p = d / "board" / "events.jsonl"
    if not p.exists():
        return []
    return [json.loads(l) for l in p.read_text(encoding="utf-8").splitlines() if '"change"' in l]


def test_ilk_cagri_olay_yazmaz_sadece_head_kaydeder(repo):
    assert ap.record_changes() == []
    assert _changes(repo) == []
    assert ap._read_last_seen_head() == ap._head() != ""


def test_yeni_commit_icin_change_olayi_yazar(repo):
    ap.record_changes()
    _commit(repo, "b.txt", "ikinci degisiklik")
    out = ap.record_changes()
    assert len(out) == 1
    ch = _changes(repo)
    assert len(ch) == 1 and ch[0]["subject"] == "ikinci degisiklik" and ch[0]["author"] == "t"
    assert ap._read_last_seen_head() == ap._head()
    assert ap.record_changes() == []  # tekrar çağrı yeni olay üretmez


def test_board_commitleri_atlanir(repo):
    ap.record_changes()
    _commit(repo, "c.txt", "board: claim abc123")
    _commit(repo, "d.txt", "gercek is")
    ap.record_changes()
    assert [c["subject"] for c in _changes(repo)] == ["gercek is"]
