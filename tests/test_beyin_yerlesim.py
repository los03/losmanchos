from pathlib import Path
T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")

def test_filigran_gorunur():
    # tuvalin ustunde (z 1), panellerin (z 40+) altinda; video sikistirmasinda kaybolmayacak kadar opak
    assert "#wm{position:fixed;left:0;right:0;top:42%;z-index:1;" in T
    assert "color:rgba(255,255,255,.27)" in T

def test_short_tek_yolculuk_tekrar_yok():
    assert "if(!SHORT)setTimeout(play,9000);return" in D and "setTimeout(play,SHORT?3000" not in D

def test_kod_okuma_fazi():
    assert 'classList.add("rd")' in T and "#cw .rd{" in T

def test_yerlesim_cakismasi_yok():
    assert "function lay()" in T and "st.style.maxHeight" in T

def test_demo_yavas():
    assert "const ST=SHORT?6000:4000;" in D and "window.CW_BUSY" in D

def test_short_paneller_kompakt():
    assert "body.short #cw{left:10px;right:56px;bottom:36px!important;height:24vh;" in T
    assert "SHORT||sph?W*.99:W" in T and "lay.k=k;fit()" in T

def test_short_paneller_altta_llm_buyuk():
    assert 'st.style.top="auto";st.style.bottom=' in T
    assert 'n.id==="ext:LLM"?(SHORT?48:38)' in T

def test_bitis_video_suresine_gore():
    # ?dur=SN -> son adim (cevap) bitisten TAIL once; adim araligi kalan sureden hesaplanir
    assert "TAIL=9000" in D and "DL=Date.now()+1800+DUR*1000-TAIL" in D and "ST2" in D
    R = (Path(__file__).resolve().parent.parent / "tools" / "render_short.mjs").read_text(encoding="utf-8")
    assert '"?short&dur=" + SECS' in R


def test_arac_adimi_gercek_arac_dosyasini_acar():
    assert "function toolKey(a)" in D and "tool:patch_file" in D and "codeShow(k)" in D

def test_hiz_katsayisi_ve_senaryo_secimi():
    assert "var HIZ=SHORT" in T and "PS=.55*HIZ" in T
    assert "SELQ" in D and "?gorev" not in D and "GOREV" in D


def test_video_hatti_coklu_senaryo():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sc = json.loads((root / "tools" / "senaryolar.json").read_text(encoding="utf-8"))
    assert sc and all(x["ad"] and x["adimlar"][-1][0] == "cevap" for x in sc)
    wf = (root / ".github" / "workflows" / "short.yml").read_text(encoding="utf-8")
    assert "senaryo:" in wf and "VIDEO_S" in wf and "env.NAME" in wf
    assert (root / "scripts" / "video.sh").exists()
    assert "VIDEO_HIZ" in (root / "tools" / "render_short.mjs").read_text(encoding="utf-8")


def test_bitis_video_suresine_gore():
    assert "TAIL=9000" in D and "DL=Date.now()+1800+DUR*1000-TAIL" in D and "late=" in D


def test_seri_senaryolari_gecerli_ve_araclar_var():
    import json, sys
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sys.path.insert(0, str(root))
    from tools import beyin_graph
    sc = [x for x in json.loads((root / "tools" / "senaryolar.json").read_text(encoding="utf-8")) if x.get("seri")]
    assert len(sc) == 80 and len({x["ad"] for x in sc}) == 80          # seri 1 (True) + 2 + 3 + 4 + 5 + hata-duzelt
    assert sum(1 for x in sc if x["seri"] is True) == 10 and sum(1 for x in sc if x["seri"] == 2) == 10
    assert sum(1 for x in sc if x["seri"] == 3) == 20 and sum(1 for x in sc if x["seri"] == 4) == 19
    assert sum(1 for x in sc if x["seri"] == 5) == 21
    names = [str(n.get("id"))[5:] for n in beyin_graph.build()["nodes"] if str(n.get("id", "")).startswith("tool:")]
    idx = beyin_graph.code_index(names)
    for x in sc:
        assert x["baslik"].endswith("#Shorts") and len(x["baslik"]) <= 100 and x["aciklama"] and x["etiketler"]
        assert x["adimlar"][0][0] == "mesaj" and x["adimlar"][-1][0] == "cevap"
        for a in x["adimlar"]:
            if a[0] == "arac":
                assert a[4] in idx, (x["ad"], a[4])


def test_baslik_videoya_ozel_ve_video_gorevle_biter():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    sc = json.loads((root / "tools" / "senaryolar.json").read_text(encoding="utf-8"))
    assert all(x["hook"].startswith("What happens inside an AI's brain") and x["hook"].endswith("?") for x in sc)
    assert len({x["hook"] for x in sc}) == len(sc)
    assert "HOOKS[ORD[0]]" in D and "baslik=" in D
    R = (root / "tools" / "render_short.mjs").read_text(encoding="utf-8")
    assert "window.__fin" in R and "HOLD" in R and "String(REAL)" in R


def test_devir5_bitis_ekrani_ve_sonuc_gosterimi():
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    T = (root / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert "body.outro>*:not(#wm)" in T and "window.__outro" in T and "function outShow" in T
    assert 'cwK="";codeShow("stage:"' in T                      # (C) ardisik ayni arac sifirlanir
    for t in ("liste", "gorsel", "ansi"):   # metin/dosya ayni daktilo dalini kullanir
        assert f'"{t}"' in T
    R = (root / "tools" / "render_short.mjs").read_text(encoding="utf-8")
    assert "window.__outro" in R and "OUTRO_HOLD" in R
    sc = json.loads((root / "tools" / "senaryolar.json").read_text(encoding="utf-8"))
    kinds = set()
    for x in sc:
        for a in x["adimlar"]:
            if len(a) > 5:
                assert a[0] in ("arac", "cevap") and a[5]["t"] in ("liste", "metin", "dosya", "gorsel", "ansi", "tablo", "grafik", "harita", "kod", "duzelt"), (x["ad"], a)
                kinds.add(a[5]["t"])
    assert {"liste", "gorsel", "ansi", "dosya", "tablo", "grafik", "harita", "kod", "duzelt"} <= kinds


def test_kod_paneli_sirali_yazim_yarida_kesilmez():
    from pathlib import Path
    T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert "CSQ=k" in T and "if(!CW_BUSY)cwK=\"\"" in T and "&&!CSQ" in T


def test_cta_bitis_karti():
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    T = (root / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert 'id="cta"' in T or 'cta.id="cta"' in T
    assert "Following" in T and "Turn on notifications" in T and "window.__next" in T
    assert ":not(#cta)" in T
    assert "NEXTS" in (root / "tools" / "beyin_demo.py").read_text(encoding="utf-8")


def test_sonuc_turleri_sayfada_var():
    from pathlib import Path
    T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    for t in ("tablo", "grafik", "harita", "kod"):
        assert f'tp==="{t}"' in T


def test_hata_duzelt_senaryosu_ve_sonuc_turu():
    """hata -> duzeltme yazim demosu: sablonda 'duzelt' dali + senaryoda b/e/f alanlari."""
    import json
    from pathlib import Path
    root = Path(__file__).resolve().parent.parent
    T = (root / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert 'tp==="duzelt"' in T and "tests passed" in T
    sc = json.loads((root / "tools" / "senaryolar.json").read_text(encoding="utf-8"))
    x = next(s for s in sc if s["ad"] == "hata-duzelt")
    r = [a[5] for a in x["adimlar"] if len(a) > 5][0]
    assert r["t"] == "duzelt" and r["b"] != r["f"] and r["e"]
