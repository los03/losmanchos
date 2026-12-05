# -*- coding: utf-8 -*-
"""Ajan katkı rengi: her modül, git'te en çok kim değiştirdiyse o ajanın rengiyle boyanır;
ortak havuz (squash) -> karışık renk. 3 ajan: user(siz)/claude(sen)/termux(cihaz)."""
from pathlib import Path

from tools import beyin_graph as bg

TPL = (Path(bg.__file__).parent / "beyin_template.html").read_text(encoding="utf-8")


def test_agent_siniflandirma():
    assert bg._agent_cls("los03@users.noreply.github.com", "los03") == "user"
    assert bg._agent_cls("34426628+los03@users.noreply.github.com", "GitHub") == "user"
    assert bg._agent_cls("noreply@anthropic.com", "Claude") == "claude"
    assert bg._agent_cls("claude@anthropic.com", "Claude") == "claude"
    # cihaz/otomasyon = termux (bilinmeyen dahil)
    assert bg._agent_cls("claude@local", "claude") == "termux"
    assert bg._agent_cls("actions@users.noreply.github.com", "github-actions") == "termux"
    assert bg._agent_cls("", "") == "termux"


def test_hexblend_oranla_karisir():
    # tamamen tek ajan -> o rengin aynısı
    assert bg._hexblend({"user": 1, "claude": 0, "termux": 0}) == bg.AG_COL["user"]
    assert bg._hexblend({"user": 0, "claude": 1, "termux": 0}) == bg.AG_COL["claude"]
    # karışım -> üç rengin arasında (saf hiçbirine eşit değil)
    mix = bg._hexblend({"user": 1, "claude": 1, "termux": 1})
    assert mix not in bg.AG_COL.values() and mix.startswith("#") and len(mix) == 7


def test_build_dugumlere_agc_iler():
    d = bg.build()
    mods = [n for n in d["nodes"] if n["kind"] == "mod" and not n.get("custom")]
    withc = [n for n in mods if "agc" in n]
    # squash geçmişi yüzünden kapsama düşük olabilir; renklenenler GERÇEK commit'ten gelir
    if withc:
        for n in withc:
            assert n["agent"] in ("user", "claude", "termux")
            assert set(n["amix"]) == {"user", "claude", "termux"}
            assert abs(sum(n["amix"].values()) - 1.0) < 0.02
            assert n["agc"].startswith("#") and len(n["agc"]) == 7
        # yüzdeler ANLAMLI olmalı: hepsi ~%33 (squash eşit-üçleme) OLMAMALI
        uniform = sum(1 for n in withc
                      if abs(n["amix"]["user"] - 1 / 3) < 0.03
                      and abs(n["amix"]["claude"] - 1 / 3) < 0.03
                      and abs(n["amix"]["termux"] - 1 / 3) < 0.03)
        assert uniform <= len(withc) * 0.1  # neredeyse hiç biri sahte-33 değil


def test_mega_commit_atlanir_esit_ucleme_yok():
    # _MEGA üstü (squash/geçmiş sıkıştırma) commit TAMAMEN atlanır; eski 3-ajana-eşit mantığı kaldırıldı
    src = Path(bg.__file__).read_text(encoding="utf-8")
    assert "if len(files) > _MEGA:" in src and "return" in src
    assert "for a in AG_COL:" not in src.split("def flush")[1].split("flush()")[0]  # eşit-üçleme döngüsü yok


def test_sablon_ajan_rengi_ve_yanit_alinamadi_kaldirildi():
    # düğüm rengi ajan katkısını kullanıyor
    assert "agMode&&n.agc&&n.kind===" in TPL
    assert 'const AGC={user:"#ff6482",claude:"#ffd60a",termux:"#ff9f0a"}' in TPL
    # ajan filtresi + gösterge
    assert 'filt.startsWith("ag:")' in TPL and 'mk("ag:"+a[0]' in TPL
    # "Yanıt alınamadı" artık basılmıyor
    assert "Yanıt alınamadı" not in TPL
