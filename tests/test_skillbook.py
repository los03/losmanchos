"""Tembel skill sistemi: index/match/load/save, frontmatter ayrıştırma."""
import importlib
import pytest


@pytest.fixture
def sb(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    import agent.skillbook as S
    importlib.reload(S)
    # iki örnek skill
    d = tmp_path / "skills"
    (d / "tema").mkdir(parents=True)
    (d / "tema" / "SKILL.md").write_text(
        "---\nname: tema\ndescription: Termux renk teması değiştir\ntags: renk, tema, background\n---\n\n"
        "Renkleri ~/.termux/colors.properties'e yaz, termux-reload-settings çalıştır.\n")
    (d / "recon").mkdir(parents=True)
    (d / "recon" / "SKILL.md").write_text(
        "---\nname: recon\ndescription: Pasif keşif subdomain wayback\ntags: recon, subdomain, osint\n---\n\n"
        "crt.sh ve wayback kullan.\n")
    return S


def test_index(sb):
    idx = sb.index()
    assert "tema" in idx and "recon" in idx and "YETENEKLER" in idx


def test_match_dogru_skill(sb):
    assert sb.match("arka plan rengini tema olarak değiştir") == ["tema"]
    assert sb.match("hedefte subdomain recon yap") == ["recon"]
    assert sb.match("bugün hava nasıl acaba") == []        # alakasız -> boş


def test_load(sb):
    body = sb.load("tema")
    assert "colors.properties" in body
    assert sb.load("yok") == ""
    assert sb.load("../etc") == ""                          # path traversal temizlenir


def test_save_ve_geri_yukle(sb):
    ok, msg = sb.save("yenibecik", "test yeteneği", "adım 1\nadım 2", tags="test")
    assert ok and "yenibecik" in msg
    assert "adım 1" in sb.load("yenibecik")
    assert "yenibecik" in sb.index()


def test_save_dogrulama(sb):
    assert sb.save("", "x", "y")[0] is False               # boş ad
    assert sb.save("ad", "x", "")[0] is False              # boş gövde


def test_frontmatter_yoksa_govde_tum_metin(sb):
    meta = sb._parse("başlıksız düz metin")
    assert meta["body"] == "başlıksız düz metin"
