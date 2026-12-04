from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_kod_once_islem_sonra_kuyrugu():
    assert "function afterCode(f)" in T and "var AQ=[]" in T
    # arac ve LLM olaylari once codeShow, sonra afterCode ile sarilir
    assert 'toolEv=function(e){codeShow("tool:"+e.name);afterCode(' in T
    assert 'emit=function(s){codeShow("stage:llm");afterCode(' in T
    # yazim (CW_BUSY) ve sirali kod istegi (CSQ) bitmeden nabiz yok; replay'de beklemez
    assert "(!CW_BUSY&&!CSQ)||Date.now()-j.t>9000||replaying" in T
    assert "&&!AQ.length&&!QUE.length)outroStart()" in T
