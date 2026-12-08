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
    assert 'if(mode==="code"||/^\\s*(```|kod:|js:|py:|python:)/i.test(q))return codeRun(q);' in T
    assert 'name:"run_js"' in T and 'name:"write_file"' in T and "run_js için" not in T
    assert "kod: console.log(1+1)" in T                                                  # giris kutusu ipucu


def test_emulator_v2_ozellikler():
    # 1 kalici calisma alani, 2 kure tepkisi, 5 dosya dugumu, 3 python koprusu, 4 ajan dongusu, 6 mikrofon, 7 oda
    assert 'persist("calisma"' in T and 'persist("dosyalar"' in T and "async function restoreWork(" in T
    assert 'orderBy("ts","desc")' in T and "ts:t0" in T                                   # cevap sirasi korunur
    assert "hk={log:function(){" in T and 'light("agent.loop"' in T and '"#ff453a"' in T   # log=sinyal, hata=kirmizi
    assert 'addCustom(name.slice(0,30),"#30d158"' in T                                    # dosya -> kalici nano dugum
    assert "async function runPy(" in T and 'post("/py"' in T and 'name:"run_python"' in T
    assert "en çok 3 kez tekrar dene" in T and "🧬 nesil" in T
    assert 'claude.use("dictation")' in T and 'id="mic"' in T
    assert 'claude.use("room")' in T and 'room.on("calis"' in T and "m.isMe" in T
    assert "py:|python:" in T


def test_emulator_v2_py_sunucu_ucu():
    w = (Path(__file__).resolve().parent.parent / "agent" / "webterm.py").read_text(encoding="utf-8")
    assert 'self.path == "/py"' in w and "run_python(d.get" in w


def test_dugum_tiklaninca_dosya_acilir():
    assert "var FILES={};var _info=info;info=function(n){_info(n);" in T and 'FILES[name.slice(0,30)]=text' in T
    assert "tamamı için ⬇ indir" in T


def test_kisisel_kayit_gecmis_ve_saglik():
    assert 'function pcol(n){return db&&UID?db.collection("data/users/"+UID+"/lists/"+n):null}' in T
    assert 'db.collection("calisma")' not in T and 'db.collection("dosyalar")' not in T      # paylasilan alana yazma yok
    assert "içerik kişisel kayıtta" in T and 'persist("kodlar"' in T                           # dugum notuna dosya icerigi sizmaz
    assert "async function showHistory(" in T and "async function health(" in T
    assert "ge[çc]mi[şs]|kodlar" in T and "sa[ğg]l[ıi]k|health" in T
    assert 'via:"worker"' in T and 'via:"iframe"' in T
