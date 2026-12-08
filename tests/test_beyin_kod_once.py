from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_kod_once_islem_sonra_kuyrugu():
    assert "function afterCode(f,k)" in T and "var AQ=[]" in T
    # arac ve LLM olaylari once codeShow, sonra afterCode ile sarilir
    assert 'toolEv=function(e){codeShow("tool:"+e.name);afterCode(' in T
    assert "function afterCode(f,k)" in T
    # yazim (CW_BUSY) ve sirali kod istegi (CSQ) bitmeden nabiz yok; replay'de beklemez
    assert "(aqOk(j.k)&&!JMP_ON)||Date.now()-j.t>14000||replaying" in T
    assert "&&!AQ.length&&!QUE.length)outroStart()" in T


def test_atlama_karti():
    # FILM SERIDI: ana gorev hub'dan dallanir; kirmizi giden ok, dal bitince yesil donus oku; kamera sabit
    assert '<div id="jmp" hidden></div>' in T and "function jumpTo(id,from,doing,ck,cb)" in T
    assert 'RED="#ff453a",GRN="#30d158",HUB="agent.loop"' in T and "var ret=from===HUB&&full.length>1" in T
    assert 'className="fr"' in T and 'm.className="fr mk"' in T and "pulse(rp,GRN,2.4)" in T and "pulse(bp,RED,2.4)" in T
    assert 'CODE["edge:"+a+"|"+b]||CODE["edge:"+b+"|"+a]' in T and "var cb=function(){te0(e)}" in T
    i = T.index("function jumpTo("); j = T.index("toolEv=function(e){")
    assert "V.x=" not in T[i:j] and "camT" not in T[i:j]       # atlama kamerayi oynatmaz (arka plan sicramasi yok)
    assert "pulse=function(){if(typeof SHORT" in T and "pulseNow(" in T   # SHORT'ta tek ok


def test_atlamalar_ust_uste_binmez_ve_her_noronun_kodu_var():
    assert "JMP_ON=window.__JMP=true" in T and "function pulseNow(fn)" in T and "||JMP_ON||(id===JMP_LAST" in T      # tek atlama, kart bitmeden yenisi yok, ayni hedef 5 sn tekrar etmez
    assert "CODE[k]||CODE[\"node:\"+x]" in T                           # kendi kodu yoksa noronun gercek kodu
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools.beyin_graph import _node_code
    c = _node_code(["agent.loop", "ext:LLM", "tool:x"])
    assert "node:agent.loop" in c and c["node:agent.loop"]["f"] == "agent/loop.py" and not any(k.startswith(("node:ext", "node:tool")) for k in c)


def test_ambient_kivilcim_varsayilan_kapali_ve_edge_kodu():
    D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")
    assert "if(SHORT&&window.__SPARK)setInterval" in D          # rastgele sicrayan kivilcimlar acik kalmaz
    from tools.beyin_graph import _edge_code
    c = _edge_code([{"s": "agent.loop", "t": "agent.capabilities"}, {"s": "agent.capabilities", "t": "tools.registry"}])
    assert "edge:agent.capabilities|tools.registry" in c and "registry" in c["edge:agent.capabilities|tools.registry"]["t"]


def test_bitis_icin_kart_nabzi_uretilir_ve_beklenir():
    # finStart busyC (kart tasiyan nabiz) dusen kenarina bagli: son halkada olay pulseNow(cb) ile calisir, donus busyC bitince
    assert "cb&&pulseNow(cb)" in T and "wt=function(fn,t0)" in T and "busyC()&&Date.now()-t0<7000" in T


def test_bitis_busyC_kenarina_bagimli_kalmaz():
    # cevap karti nabzi dusurulurse bile zincir bitince finStart cagrilir (video takili kalmaz)
    assert "FINP&&!FIN&&!QUE.length&&!busyC()){FINP=false;finStart()}" in T


def test_canli_mod_film_seridi():
    # B: film seridi CANLI beyinde de (SHORT blogunun disinda, ayri IIFE). Atlama surerken tek ok; yayilma/dinlenme kivilcimi kapali.
    i = T.index("CANLI MOD (LIVE, SHORT degil)")
    blk = T[i:T.index("</script>", i)]
    assert "(function(){if(!LIVE||SHORT)return;" in blk and "function jumpTo(id,from,doing,ck,cb)" in blk
    assert "if(!PUL_ON&&!replaying&&(JMP_ON||(x&&(x.sp||x.rest))))return" in blk       # atlamada tek ok; sp/rest canlida kapali
    assert "if(JMP_ON&&q&&q.rest&&!replaying)return" in blk                          # atlamada dinlenme arrive'i sessiz
    assert "(aqOk(j.k)&&!JMP_ON)||Date.now()-j.t>14000||replaying" in blk              # FIFO, en fazla 14 sn bekle
    assert "toolEv=function(e){codeShow(" in blk and "stageShow=function(e){var m=STGM[e.step]" in blk
    assert "window.__pp" not in blk                                                  # SHORT'a ozgu debug kopyalanmadi


def test_canli_beyin_video_yapisinda():
    # LIVE beyin VARSAYILAN normal tam graf (SHORT_LIVE ?short ile opt-in); video suslemeleri (hook/filigran/CTA/outro) SHORT&&!LIVE'a bagli
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools import beyin_graph as G
    live = G.render({"nodes": [], "edges": []}, live=True)
    assert G.SHORT_LIVE in live and "SHORT=/short/.test(location.search)" not in live
    assert "SHORT=/short/.test(location.search)" in G.render({"nodes": [], "edges": []}, live=False)   # bos demo/sablon degismedi
    assert 'if(SHORT&&!LIVE){const HQ=/[?&]hook=' in T and 'if(SHORT&&!LIVE){const w=document.createElement("div");w.id="wm"' in T   # kanca yalnız ?hook opt-in; filigran korunur
    assert 'if(SHORT&&!LIVE){var cta=' in T and "if(SHORT&&!LIVE&&FIN&&!OUTRO" in T      # outro canlida ekrani kilitlemez
    assert 'body.short.lv #dock{display:block!important' in T and 'document.body.classList.add("lv");rest=false' in T
    assert 'body.short.lv .top{display:block!important' in T and 'body.short.lv .top .r2,body.short.lv .top button' in T   # video gorunumunde kucuk durum satiri (canli + kararlilik), dugmeler gizli


def test_canli_video_acilista_eski_sinyal_oynatmaz():
    # canli + video gorunumunde acilista gecmis son 6 sinyal 'yeni olay' gibi oynatilmaz (bosta sayfa video gibi akmasin); eski gorunum ayni
    assert "(first?(SHORT?[]:fresh.slice(-6)):fresh).forEach(s=>queue.push(s))" in T


def test_atlamada_kamera_sabit_ve_filigran_sagda():
    """Film seridi atlamasinda (window.__JMP) sinematik kamera aktif dugume zip atmaz; filigran USER dugumunden saga kacar."""
    from pathlib import Path
    h = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert "if(window.__JMP)fn=null;" in h
    assert "JMP_ON=window.__JMP=true" in h and "JMP_ON=window.__JMP=false" in h
    assert "color:rgba(255,255,255,.26);left:auto;right:3%;text-align:right}" in h
