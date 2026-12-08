"""Emulator: kod/mesaj girisi 3B kureye; JS Web Worker'da (sonsuz donguye karsi terminate), dosya indirme, Claude araclari."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_emulator_yapisi():
    assert 'id="m3">💻 Kod' in T and "function runJS(" in T and "function runFrame(" in T
    assert "new Worker(" in T and "w.terminate()" in T and "zaman aşımı (6 sn)" in T     # sonsuz dongu sayfayi dondurmaz
    assert 'sandbox","allow-scripts"' in T                                               # worker yoksa sandbox iframe, ust sayfa/ag yok
    assert "async function codeRun(" in T and "function fileChip(" in T
    assert "dl.save({filename:fn,data:text})" in T and 'claude.use("downloads")' in T


def test_emulator_yonlendirme_ve_claude_araclari():
    assert 'if(mode==="code"||/^\\s*(```|kod:|js:)/i.test(q))return codeRun(q);' in T
    assert 'name:"run_js"' in T and 'name:"write_file"' in T and "run_js için" not in T
    assert "kod: console.log(1+1)" in T                                                  # giris kutusu ipucu
