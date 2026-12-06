"""Claude'un popüler skill'lerinden uyarlanan 20 skill — var, ayrışıyor, doğru eşleşiyor.

Bunlar ajanın yeteneği (skillbook tembel yükler); kaybolmasın diye kilit test.
"""
from agent import skillbook as S

YENI = [
    "derin-arastirma", "veri-gorsel", "kod-inceleme", "sadelestir", "guvenlik-inceleme",
    "pdf-isle", "belge-yaz", "tablo-excel", "sunum-yap", "web-sayfa",
    "test-yaz", "hata-ayikla", "git-akis", "prompt-iyilestir", "mcp-kur",
    "api-tasarim", "performans", "dokuman-yaz", "tarayici-oto", "gorev-plani",
]


def test_yirmi_skill_var_ve_ayrisir():
    idx = S.index("")
    for ad in YENI:
        body = S.load(ad)
        assert body and len(body) > 120, f"{ad} boş/eksik"
        assert ad in idx, f"{ad} index'te yok"


def test_frontmatter_tam():
    import re
    from pathlib import Path
    from config import CONFIG
    for ad in YENI:
        md = (Path(CONFIG.base_dir) / "skills" / ad / "SKILL.md").read_text(encoding="utf-8")
        assert re.search(r"^name:\s*\S", md, re.M), f"{ad} name yok"
        assert re.search(r"^description:\s*\S", md, re.M), f"{ad} description yok"
        assert re.search(r"^tags:\s*\S", md, re.M), f"{ad} tags yok"


def test_dogru_eslesme():
    # kullanıcı isteği -> ilgili skill ön sıraya gelmeli
    senaryo = {
        "siteye giriş yapıp fiyat bilgisi al": "tarayici-oto",
        "bu değişikliği güvenlik açısından incele": "guvenlik-inceleme",
        "pdf den metin çıkar": "pdf-isle",
        "excel tablosu oluştur": "tablo-excel",
        "bu kodu sadeleştir tekrarı azalt": "sadelestir",
        "konuyu derinlemesine araştır": "derin-arastirma",
    }
    for q, bek in senaryo.items():
        assert bek in S.match(q, k=2), f"{q!r} -> {bek} beklendi, {S.match(q, k=2)} geldi"


def test_mevcut_skiller_korundu():
    # uyarlama eskiyi ezmemeli
    for ad in ("kod-kalite", "skill-yaz", "web-vuln", "recon-pasif"):
        assert S.load(ad), f"{ad} kayboldu"
