"""beyin_template.html: seg/segM/segC/hlSet renklendirme mantigi (Node ile, sahte DOM).
Sablondaki GERCEK kod parcasi cikarilip calistirilir; kopya yok."""
import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

TPL = Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node yok")


def _run(js_body: str):
    src = TPL.read_text(encoding="utf-8")
    a = src.index("var KW=")
    b = src.index("function dots(){")
    chunk = src[a:b]
    prog = (
        "const mk=()=>({children:[],className:'',textContent:'',appendChild(c){this.children.push(c)}});"
        "globalThis.document={createElement:mk};"
        + chunk + js_body
    )
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout)


def test_seg_siniflari():
    out = _run('console.log(JSON.stringify(seg("def f(x): return \\"a\\" # not")))')
    d = {t: c for c, t in out if c}
    assert d["def"] == "kw" and d["f"] == "fn" and d["return"] == "kw"
    assert d['"a"'] == "st" and d["# not"] == "cm"


def test_segM_cok_satir_yorum_ve_tirnak_satira_sizmaz():
    # tek tirnak acik kalan satir sonraki satiri yutmamali; yorum her satirda taninmali
    out = _run('console.log(JSON.stringify(segM("a = \'x\\n# yorum\\nreturn 1")))')
    cls = {t: c for c, t in out if c}
    assert cls["# yorum"] == "cm" and cls["return"] == "kw" and cls["1"] == "nu"
    assert "".join(t for _, t in out) == "a = 'x\n# yorum\nreturn 1"


def test_hlSet_n_karakterle_sinirlar():
    out = _run('const e=mk();hlSet(e,segM("if x:\\n  pass"),4);'
               'console.log(JSON.stringify({t:e.children.map(c=>c.textContent).join(""),k:e.children.length}))')
    assert out["t"] == "if x"


def test_segC_onbellek_ayni_nesne():
    out = _run('const a=segC("k","x = 1"),b=segC("k","degisti");console.log(JSON.stringify(a===b))')
    assert out is True


def test_exec_ve_kod_yolu_renklendirmeyi_kullanir():
    src = TPL.read_text(encoding="utf-8")
    assert re.search(r"hlSet\(cs,segC\(", src), "execRender renklendirmiyor"
    assert "SX=tp===\"kod\"?segM(X)" in src and "hlSet(bd,SX,n)" in src
