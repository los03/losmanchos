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


def test_handoff_serbest_bicim_acik_satirlari_gosterir(tmp_path, monkeypatch):
    from agent import durum
    (tmp_path / "HANDOFF.md").write_text(
        "<!-- OPEN:BEGIN -->\n- [2026-12-04] [~] yarim is A\n- [2026-12-04] [x] biten is\n<!-- OPEN:END -->\n",
        encoding="utf-8")
    monkeypatch.setattr(durum, "BASE", tmp_path)
    out = durum.handoff_lines()
    assert out == ["açık [~]: yarim is A"]


def test_arsivle_kapali_satirlari_tasir(tmp_path):
    from agent import durum
    h, a = tmp_path / "HANDOFF.md", tmp_path / "ARSIV.md"
    h.write_text("baslik\n- [2026-12-03] [x] bitti\n- [2026-12-04] [~] acik\n", encoding="utf-8")
    a.write_text("eski\n", encoding="utf-8")
    assert durum.arsivle(h, a) == 1
    assert h.read_text(encoding="utf-8") == "baslik\n- [2026-12-04] [~] acik\n"
    assert "- [2026-12-03] [x] bitti" in a.read_text(encoding="utf-8")
    assert durum.arsivle(h, a) == 0
