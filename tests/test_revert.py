"""/geridon: los-good etiketi yoksa uyarır (reset gerçek repoda test edilmez)."""
def test_etiket_yoksa_uyarir(tmp_path, monkeypatch):
    import subprocess, config
    r = tmp_path / "r"; (r).mkdir()
    subprocess.run(["git", "init", "-q", str(r)], check=True)
    (r / "x.txt").write_text("a")
    subprocess.run(["git", "-C", str(r), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(r), "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "x"], check=True)
    monkeypatch.setattr(config.CONFIG, "base_dir", r)
    from agent.loop import AgentLoop
    lp = AgentLoop.__new__(AgentLoop)
    assert "los-good" in lp.revert_to_good() and "yok" in lp.revert_to_good()
