"""archify skill'i (Claude skill uyarlaması) — var, ayrışıyor, doğru eşleşiyor."""
import re
from pathlib import Path

from agent import skillbook as S
from config import CONFIG


def test_archify_var_ve_frontmatter_tam():
    body = S.load("archify")
    assert body and len(body) > 400
    md = (Path(CONFIG.base_dir) / "skills" / "archify" / "SKILL.md").read_text(encoding="utf-8")
    for alan in ("name", "description", "tags"):
        assert re.search(rf"^{alan}:\s*\S", md, re.M), f"{alan} yok"
    assert "archify" in S.index("")


def test_stil_onayarlari_ve_turler_yazili():
    body = S.load("archify")
    for s in ("Classic", "Blueprint", "Signal Flow"):
        assert s in body
    for t in ("architecture", "sequence", "dataflow", "lifecycle", "erd"):
        assert t in body


def test_dogru_eslesme():
    for q in ("mimari diyagramı çiz", "sequence diyagramı oluştur", "veri akışı şeması blueprint stilinde"):
        assert "archify" in S.match(q, k=2), (q, S.match(q, k=2))


def test_archify_dosya_arama_istegini_calmaz():
    # "tek dosya" gibi yaygın kelime description'a girerse dosya-ara'nın önüne geçer (gerçek regresyon)
    assert S.match("dosyaları arar mısın", k=1) == ["dosya-ara"]
