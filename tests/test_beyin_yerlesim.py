from pathlib import Path
T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
D = (Path(__file__).resolve().parent.parent / "tools" / "beyin_demo.py").read_text(encoding="utf-8")

def test_filigran_arkada():
    assert "#wm{position:fixed;left:0;right:0;top:44%;z-index:-1;" in T

def test_yerlesim_cakismasi_yok():
    assert "function lay()" in T and "st.style.maxHeight" in T

def test_demo_yavas():
    assert "const ST=SHORT?6000:4000;" in D and "window.CW_BUSY" in D

def test_short_paneller_kompakt():
    assert "body.short #cw{left:10px;right:56px;bottom:96px!important;height:24vh;" in T
    assert "SHORT?W*.99:W" in T and "lay.k=k;fit()" in T

def test_short_paneller_altta_llm_buyuk():
    assert 'st.style.top="auto";st.style.bottom=' in T
    assert 'n.id==="ext:LLM"?(SHORT?48:38)' in T
