from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_kod_once_islem_sonra_kuyrugu():
    assert "function afterCode(f,k)" in T and "var AQ=[]" in T
    # arac ve LLM olaylari once codeShow, sonra afterCode ile sarilir
    assert 'toolEv=function(e){jmpHide();codeShow("tool:"+e.name);afterCode(' in T
    assert "function afterCode(f,k)" in T
    # yazim (CW_BUSY) ve sirali kod istegi (CSQ) bitmeden nabiz yok; replay'de beklemez
    assert "aqOk(j.k)||Date.now()-j.t>12000||replaying" in T
    assert "&&!AQ.length&&!QUE.length)outroStart()" in T


def test_atlama_karti():
    # kod bitince kamera noron'a atlar; kart: yol, ne yapiyor, kollar, kod
    assert '<div id="jmp" hidden></div>' in T and "function jumpTo(id,from,doing,ck)" in T
    assert "V.x=-n.x*V.k;V.y=-n.y*V.k" in T and "setTimeout(function(){te0(e)},650)" in T
    assert 'row(sh?"arms in":"kollar ←"' in T and "JMP_T=setTimeout(jmpHide,3000)" in T
