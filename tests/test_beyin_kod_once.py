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
    # kod bitince kamera noron'a atlar; kart: yol, ne yapiyor, kollar, kod
    assert '<div id="jmp" hidden></div>' in T and "function jumpTo(id,from,doing,ck,cb)" in T
    assert "V.x=-n.x*V.k;V.y=-n.y*V.k" in T and "var cb=function(){te0(e)}" in T
    # Termux fonksiyon listesi gibi: yol/dosya/ne ise yarar/gelen/giden/kod satir satir, sonra islem, sonra tamam
    assert 'T=sh?["route","file","does","in","out","code"]' in T and 'ok.textContent="  ✓ "' in T and "JMP_T=setTimeout(jmpHide,1500)" in T
    assert "pulse=function(){if(typeof SHORT" in T and "pulseNow(cb)" in T   # SHORT'ta yalniz sirasi gelen adimin nabzi


def test_atlamalar_ust_uste_binmez_ve_her_noronun_kodu_var():
    assert "JMP_ON=true" in T and "function pulseNow(fn)" in T and "||JMP_ON||(id===JMP_LAST" in T      # tek atlama, kart bitmeden yenisi yok, ayni hedef 5 sn tekrar etmez
    assert 'CODE[ck]||CODE["node:"+id]' in T                           # kendi kodu yoksa noronun gercek kodu
    import sys
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from tools.beyin_graph import _node_code
    c = _node_code(["agent.loop", "ext:LLM", "tool:x"])
    assert "node:agent.loop" in c and c["node:agent.loop"]["f"] == "agent/loop.py" and not any(k.startswith(("node:ext", "node:tool")) for k in c)
