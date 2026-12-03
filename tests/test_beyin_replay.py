"""beyin_template.html: tekrar oynatma (replay) — duraklat/durdur/hiz/hata dayanikliligi (Node, sahte kapsam).
Sablondaki GERCEK replay kodu cikarilip calistirilir."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

TPL = Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html"
pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="node yok")


def _run(body: str, hiz: str = "50", fail_on: str = "null"):
    src = TPL.read_text(encoding="utf-8")
    chunk = src[src.index("var RP="):src.index("\nfunction say(id,t,ms)")]
    prog = (
        "let replaying=false,play=true,HIZ=" + hiz + ";const out=[],fed=[];"
        "const REC=[{k:'sig',s:1},{k:'tool',e:2},{k:'sig',s:3}];"
        "function emit(s){if(" + fail_on + "===s)throw new Error('x');out.push('s'+s)}"
        "function toolEv(e){out.push('t'+e)}function feed(t){fed.push(t)}"
        "function $(){return null}function renderTL(){}"
        + chunk +
        "const sleep=ms=>new Promise(r=>setTimeout(r,ms));"
        "(async()=>{" + body + "})();"
    )
    r = subprocess.run(["node", "-e", prog], capture_output=True, text=True, timeout=30)
    assert r.returncode == 0, r.stderr
    return json.loads(r.stdout.strip().splitlines()[-1])


def test_tam_oynatma_sirayla_ve_kilidi_birakir():
    o = _run("replay(0);await sleep(400);console.log(JSON.stringify({out,rp:RP.on,rep:replaying,fed}))")
    assert o["out"] == ["s1", "t2", "s3"] and o["rp"] is False and o["rep"] is False
    assert any("bitti" in f for f in o["fed"])


def test_ortadan_baslama():
    o = _run("replay(1);await sleep(400);console.log(JSON.stringify({out}))")
    assert o["out"] == ["t2", "s3"]


def test_duraklatinca_donar_devam_edince_biter():
    o = _run("replay(0);await sleep(60);play=false;await sleep(30);const n=out.length;await sleep(300);"
             "const dondu=out.length===n;play=true;await sleep(500);"
             "console.log(JSON.stringify({dondu,n,son:out.length}))")
    assert o["dondu"] is True and o["n"] < 3 and o["son"] == 3


def test_durdur_iptal_eder():
    o = _run("replay(0);await sleep(60);replayStop();const n=out.length;await sleep(300);"
             "console.log(JSON.stringify({n,son:out.length,rp:RP.on,rep:replaying,fed}))")
    assert o["son"] == o["n"] and o["n"] < 3 and o["rp"] is False and o["rep"] is False
    assert any("durduruldu" in f for f in o["fed"])


def test_olay_hatasi_oynatmayi_kilitlemez():
    o = _run("replay(0);await sleep(400);console.log(JSON.stringify({out,rep:replaying}))", fail_on="3")
    assert o["rep"] is False and o["out"] == ["s1", "t2"]          # s3 hata verdi, yine de bitti


def test_ikinci_replay_calisirken_yoksayilir():
    o = _run("replay(0);replay(0);await sleep(400);console.log(JSON.stringify({out}))")
    assert o["out"] == ["s1", "t2", "s3"]                           # iki kez degil


def test_hiz_gecikmeyi_olcekler():
    assert _run("console.log(JSON.stringify(replayDelay()))", hiz="1") == 650
    assert _run("console.log(JSON.stringify(replayDelay()))", hiz="2") == 325
    assert _run("console.log(JSON.stringify(replayDelay()))", hiz="100") == 30   # alt sinir
