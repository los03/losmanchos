# -*- coding: utf-8 -*-
"""Beyin sayfası mercekleri: ısı / zayıflık / bölge / etki (şablonda ayrı <script> bloğu)."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_mercek_blogu_ve_kancalar():
    for k in ("function lensCalc", "function impactCalc", "function drawZones", "LNAMES", 'id="lens"' if False else 'b.id="lens"'):
        assert k in T, k
    assert 'if(typeof drawZones==="function")drawZones();drawBrain();' in T      # bolge halkalari dugumlerin altinda
    assert 'LENS===4?IMP[n.id]!=null:nb.has(n.id)' in T                          # etki: dolayli bagimlilar sonmez
    assert T.rstrip().endswith("</body></html>") and T.count("<script>") == T.count("</script>")


def test_mercek_hata_yutar_ana_sayfayi_bozmaz():
    """Mercek kodu ayri <script>: ana betikten SONRA gelir (nc/info/X/Y/feed global)."""
    i_main = T.index("</script>")
    assert T.index("function lensCalc") > i_main


def test_video_modu_beyin_silueti_ve_bolge_renkleri():
    """Video: silüet ve halo yok; sinematik tek renk turkuaz ağ."""
    assert "function drawBrain(){if(SHORT||window.__SPH)return drawHUD();if(BRAIN3D)return drawBrain3D();" in T   # videoda VE küre modunda silüet (iki yarım küre) yok
    assert "KK=.9*rh" not in T                       # videoda beyin silüeti çizilmez
    assert 'n.kind==="ext"?onc(n):"#8fdcff"' in T   # video: sinematik tek renk turkuaz ag geri (bolge renkleri bozuyordu)
    assert "if(SHORT)LENS=3;" not in T               # videoda bolge halkasi yok


def test_video_etiketleri_ingilizce_ve_okunur_panel():
    """Video İngilizce: ajan:→agent:, çalıştı→ran, bölge etiketleri; kod panelinde dar dosya ağacı, küçük filigran."""
    assert 'r.replace(/^ajan:/,"agent:")' in T and "'ran'" in T and "'ERROR'" in T
    assert 'LBLE={agent:"agent",tools:"tool code",arac:"LLM tools"' in T and "SHORT&&LBLE[r]" in T
    assert "body.short #cw .ft{flex:0 0 auto;width:auto;max-width:24%" in T
    assert "body.short #wm{top:auto;bottom:1.2%;font-size:min(18px,3.4vw)" in T


def test_video_merkez_dugum_etiketleri_short_ile():
    assert 't:(SHORT&&n.kind==="ext"?short(n.id)' in T


def test_video_kod_paneli_goreve_ait():
    """Video: panel loop.py ic kodu yerine kosunun adimlarindan uretilen task.py + gercek arac kodu gosterir."""
    D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")
    for k in ("function taskCode", "function okc(k)", "if(SHORT)taskCode(a);", "window.__okc", "TL.length=0;", '[/retry|error fed/,"tool:web_ac"]'):
        assert k in D, k
    assert "if(c.pre)for(let q=0;q<c.pre" in T                        # onceki satirlar aninda gorunur
    assert 'SHORT?[...new Set(["task.py"].concat(Object.keys(VIS),[act]))]' in T   # agac: yalniz acilan dosyalar


def test_video_sakin_kod_yazimi_ve_kisa_kapak():
    D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")
    assert "const INTRO=SHORT?3500:0;" in D and "setTimeout(play,600+INTRO);" in D
    assert 'CODE["task:0"]' in D and "calm:1" in D                    # panel bos baslamaz: baslik satirlari
    assert "const cps=c.calm?24:" in T and "&&!c.calm" in T           # sabit hiz, yazim-hatasi ve okuma atlamasi yok


def test_video_sakin_mod_bekleme_kisa():
    assert "setTimeout(go,c.calm?150:1100)" in T and "c.calm?1200:1800" in T   # atlama karti okuma suresini ustlenir
    D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")
    assert "pre:HDR.length-1,calm:1" in D                              # baslik satirlari yazilmadan aninda gorunur


def test_video_editor_v2_ve_hareketli_noktalar():
    D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")
    # editor: sekmeler + durum cubugu + kirpma + jargonsuz baslik
    for k in ("function edDecor", "function edTrim", "if(SHORT)edDecor(c,k);", "if(c&&SHORT&&!c.calm)c=edTrim(c);",
              "body.short #cw .tabs{", "body.short #cw .sb{", "body.short #cw .ft{display:none}", '"agent plan"'):
        assert k in T, k
    # acilista sizan sahte olaylar (list_skills/mcp_listele) videoda kapali
    assert "if(SHORT)evq.length=0;" in T
    # hareketli noktalar: iz (comet) + surekli kivilcim. Kivilcim pulse() sarmalayicisindan GECMEMELI (aktif kart yapisir -> busyC kilitlenir, hikaye donar)
    assert "const ff=f-kk*.06" in T and "q.spark" in T
    assert "P.push({p:[e.a.id,e.b.id],t:0,c:\"#7fe3ff\"" in D and "spark:1" in D
    assert "pulse([e.a.id,e.b.id]" not in D
