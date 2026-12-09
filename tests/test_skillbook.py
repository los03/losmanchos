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


def test_readme_indeks(sb):
    md = sb.readme()
    assert md.startswith("# Skills")
    assert "tema" in md and "recon" in md                  # her skill listelenir
    assert "Termux renk teması değiştir" in md             # açıklama geçer
    assert "| Skill |" in md                               # tablo başlığı


def test_write_readme_diske_yazar(sb):
    p = sb.write_readme()
    assert p.name == "README.md" and p.exists()
    assert "recon" in p.read_text(encoding="utf-8")


def test_frontmatter_yoksa_govde_tum_metin(sb):
    meta = sb._parse("başlıksız düz metin")
    assert meta["body"] == "başlıksız düz metin"


def test_match_turkce_ekli_kelime(sb):
    # 'renklerini' ~ etiket 'renk', 'temasını' ~ 'tema', 'subdomainlerini' ~ 'subdomain'
    assert sb.match("renklerini değiştir", k=1) == ["tema"]
    assert sb.match("temasını değiştirir misin", k=1) == ["tema"]
    assert sb.match("subdomainlerini bul", k=1) == ["recon"]


def test_match_buyuk_I_ve_alakasiz(sb):
    assert sb.match("RENK DEĞİŞTİR", k=1) == ["tema"]   # Türkçe büyük harf (I/İ) bozulmasın
    assert sb.match("bugün hava nasıl", k=2) == []


def test_cop_oto_skill_prompta_sizmaz(sb, tmp_path):
    d = tmp_path / "skills" / "oto-cop"
    d.mkdir(parents=True)
    (d / "SKILL.md").write_text("---\nname: oto-cop\ndescription: bir görev\ntags: genel\n---\n\n"
                                "Bu yöntem geçmişte bu görevi ÇÖZDÜ:\n1. echo A\n2. echo B\n")
    assert "oto-cop" not in sb.index()
    assert sb.match("bir görev yap", k=3) == []
    (tmp_path / "skills" / "oto-iyi").mkdir()
    (tmp_path / "skills" / "oto-iyi" / "SKILL.md").write_text(
        "---\nname: oto-iyi\ndescription: nginx kurulumu ve yapılandırma\ntags: nginx\n---\n\n"
        "1. apt install nginx\n2. systemctl enable nginx\n")
    assert "oto-iyi" in sb.index()


def test_index_mesajla_ilgilileri_ayrintili_digerleri_adla(monkeypatch):
    from agent import skillbook as sb
    sk = [{"name": "recon", "description": "pasif kesif araclari"},
          {"name": "apk", "description": "apk tersine muhendislik"},
          {"name": "ekran", "description": "ekran oku"}]
    monkeypatch.setattr(sb, "_usable", lambda: sk)
    monkeypatch.setattr(sb, "match", lambda msg, k=2: ["recon"] if "subdomain" in msg else [])
    tam = sb.index()
    dar = sb.index("subdomain tara")
    assert "pasif kesif araclari" in dar and "apk tersine" not in dar and "- apk\n" in dar + "\n"
    assert len(dar) < len(tam)
    assert sb.index("alakasiz mesaj") == tam          # eslesme yok -> kesif icin tam indeks
    assert sb.index("") == tam and sb.index() == tam   # mesaj yok -> eski davranis


def test_index_match_hata_verirse_tam_indeks(monkeypatch):
    from agent import skillbook as sb
    monkeypatch.setattr(sb, "_usable", lambda: [{"name": "a", "description": "d"}])
    monkeypatch.setattr(sb, "match", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("x")))
    assert sb.index("x") == sb.index()


def _gercek():
    """Fixture'ın tmp base_dir'li yeniden yüklemesinden etkilenmesin: gerçek dizinle tazele."""
    import agent.skillbook as S
    return importlib.reload(S)


@pytest.mark.parametrize("istek,beklenen", [
    ("apk dosyasını tersine mühendislikle incele", "apk-tersine"),
    ("ağ engelini aş tor proxy", "ag-bypass"),
    ("webterm sunucusu kapat autopull", "webterm"),
    ("beyin grafına nokta ekle", "beyin-graf"),
    ("mcp sunucusu kur", "mcp-kur"),
    ("yeni skill yaz", "skill-yaz"),
])
def test_gercek_skiller_dogru_eslesir(istek, beklenen):
    """Gerçek skills/ dizini: yanlış skill açılması token kaybıdır; ilk sonuç doğru olmalı."""
    ad = list(_gercek().match(istek))
    assert ad and ad[0] == beklenen and len(ad) <= 2


def test_selam_skill_yuklemez():
    assert list(_gercek().match("hello")) == []
