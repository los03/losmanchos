from agent import durum


def test_durum_kisa_ve_alanlari_icerir():
    out = durum.build()
    assert out.startswith("dal:")
    assert "pano:" in out
    assert len(out.splitlines()) <= 25
    assert len(out) < 3000


def test_handoff_lines_alanlari_okur(tmp_path, monkeypatch):
    (tmp_path / "HANDOFF.md").write_text(
        "<!-- OPEN:BEGIN -->\n**Görev:** abc\n**Durum:** YARIM\n<!-- OPEN:END -->\n", encoding="utf-8")
    monkeypatch.setattr(durum, "BASE", tmp_path)
    assert durum.handoff_lines() == ["Görev: abc", "Durum: YARIM"]
