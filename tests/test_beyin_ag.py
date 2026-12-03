"""SHORT sinir ağı v3: TÜM nöronlar görünür, katman=BFS derinliği (elle seçim yok), olay yaktığı nöronu parlatır; ?graf eski görünüm."""
from pathlib import Path

T = (Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")


def test_net_v3_tum_noronlar_bfs_katman():
    assert "SINIR AĞI v3" in T and "HEPSİ görünür" in T
    assert "BFS derinliği" in T and "n.nl=l" in T
    assert 'createElement("canvas")' not in T.split("SINIR AĞI v3")[1]


def test_net_graf_ile_kapanir_ve_yalniz_short():
    assert "if(!SHORT||/graf/.test(location.search))return;" in T


def test_net_olaylara_baglanir():
    assert "function runS(e){CARD=cardS(e);solo(o1,e)}" in T and "stageShow=function(e){if(busyC())" in T and "function wave(" not in T


def test_tek_sinyal_ve_bolgeyi_doldur_ve_editor():
    assert "TEK SİNYAL" in T and "arrive=function(q,i)" in T and "if(sup&&used)return" in T
    assert "sk=Math.max(.5,Math.min(2.6" in T.replace("sk=((nw+24)*ah/(W*.99)-24)/nh;","")
    assert "body.short #cw .l{white-space:pre-wrap" in T and "#282c34" in T and "#c678dd" in T


def test_sinematik_v7():
    assert "SİNEMATİK v7" in T and "function cards()" in T and "CAMV" in T and "PS=.55;" in T
    assert "let nc=n=>" in T and "if(SHORT&&!ex&&k<.6)continue;" in T
    assert 'n.kind!=="ext"&&!SHORT){cx.globalAlpha=.18' in T


def test_kart_yolda_kaybolmaz_basa_donmez():
    assert "function busyC()" in T and "QUE.push(e)" in T and "LASTC" in T
    assert "glow={};P=[];" not in T            # yeni olay uçan kartı silmez
    assert "NOP=1;try{o2(s)}" in T             # emit KULLANICI'dan yeni yol başlatmaz


def test_kare_kaldirildi_bosluk_azaldi():
    assert "var oh=drawHUD;drawHUD=function(){try{" in T       # HUD köşe/bant/ızgara çizilmez
    assert "LG=58" in T and "H-36-H*.30" in T and "height:30vh" in T


def test_dosya_gezgini_ve_ortali_etiket():
    assert "function fileTree(act)" in T and "function markFile(f)" in T and "function openFile(f)" in T
    assert "window._goT=setTimeout(go,1100)" in T and "clearTimeout(window._goT)" in T   # önce işaretle → aç → yaz
    assert "VIS[c.f]=1" in T and "LABCEN" in T


def test_bitis_animasyonu_kalici_kart_parcalanma():
    assert "BİTİŞ v8-B" in T and "function finStart()" in T and "function frag()" in T
    assert "if(!busyC()&&LASTC){var nd=byId[LASTC.nid]" in T and "1800" not in T.split("function cards()")[1].split("var of0=frame")[0]   # kart kalıcı, zaman sınırı yok
    assert "function toks(t)" in T and "slice(i,i+3)" in T                      # token/kelime parçalanması
    assert "✔ Görev tamamlandı · " in T and "n.fin=t+(n.nl||0)*FIN.D" in T      # katman katman yeşil dalga + banner
    assert 'e.step==="cevap")FINP=true' in T and 'e.step==="mesaj"){LASTC=null;FIN=null' in T
