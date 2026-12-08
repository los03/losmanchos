"""rea.yml: sabit sürüm, yetki kapısı, girdiler shell'e gömülmez (enjeksiyon), yazma izni yok."""
import re
from pathlib import Path

W = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "rea.yml").read_text(encoding="utf-8")


def test_yaml_gecerli_ve_dispatch():
    try:
        import yaml
    except ImportError:
        return
    d = yaml.safe_load(W)
    on = d.get("on") or d.get(True)
    assert "workflow_dispatch" in on
    assert d["permissions"] == {"contents": "read"}


def test_surum_sabit():
    assert re.search(r'REA_VERSION:\s*"\d+\.\d+\.\d+"', W) and "@latest" not in W


def test_yetki_kapisi_ve_hedef_dogrulama():
    assert '"$YETKI" = "evet"' in W and "yetkim var" in W
    assert "kimlik bilgisi" in W and "/*|*..*" in W


def test_girdiler_run_icine_gomulmez():
    # ${{ inputs.* }} yalnız env: satırlarında/if'te; run bloklarında ASLA (shell enjeksiyonu)
    for blok in re.findall(r"run: \|\n((?:[ ]{10,}.*\n?)+)", W):
        assert "${{" not in blok, blok
