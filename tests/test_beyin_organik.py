# -*- coding: utf-8 -*-
"""Organik beyin davranışları: çalışan düğüm esnek/sıvı dalga (wblob); çıktı ortada
tanecik formasyonu DEĞİL kod ekranında (nano yalnız ?nano ile)."""
from pathlib import Path

from tools import beyin_graph as bg

TPL = (Path(bg.__file__).parent / "beyin_template.html").read_text(encoding="utf-8")


def test_wblob_esnek_dalga_tanimli_ve_kullaniliyor():
    assert "function wblob(" in TPL
    # klasik düğüm çiziminde act>.1 iken wblob, değilse daire
    assert "if(a>.1)wblob(x,y,r,a);else cx.arc(x,y,r,0,7)" in TPL
    # küre modunda aktif düğüm wblob ile çizilir
    assert "aa>.2&&typeof wblob===\"function\"" in TPL


def test_nano_formasyon_varsayilan_kapali_kod_ekranina():
    # outShow sarmalayıcı korunur (swarm testi) ama nanoOut yalnız ?nano ile
    assert "outShow=function(o)" in TPL
    assert "/[?&]nano\\b/.test(location.search)" in TPL
    # nanoOut hâlâ TANIMLI (dış __nano API / ?nano için) ama otomatik çağrılmaz
    assert "function nanoOut(" in TPL
    # KOD KÜRE FORMASYONU da iptal: codeShow'da nanoCode yalnız ?nano ile (varsayılan kod ekranı)
    assert "window.__SPH&&/[?&]nano\\b/.test(location.search)){var c2=" in TPL
    assert "KOD KÜRE FORMASYONU İPTAL" in TPL


def test_mikrop_atesi_yayilma_hata_kirmizi_basari_yesil():
    # spread artık komşu flood DEĞİL, işin geçtiği çağrı ZİNCİRİNE yayılır
    assert "function spread(chain,ok,opt)" in TPL
    assert '"#30d158":"#ff453a"' in TPL              # ok=yeşil, hata=kırmızı
    # düğüm rengi ateş (_fv) rengini öncelikler ve _fv zincire set edilir
    assert "n._fv&&n._fv.u>now()" in TPL
    assert "n._fv={c:col" in TPL
    # hata: yalnız zincir ucunun DOĞRUDAN çağırdıkları (ilgili kareler) — komşu flood değil
    assert "(dadj[last]||[]).slice(0,5)" in TPL
    assert "dadj[e.s]=dadj[e.s]" in TPL              # yönlü komşuluk kurulur
    # araç olayında gerçek zincir yayılır, LLM hatasında zincir kırmızı
    assert "spread(_ch.length?_ch:['agent.loop','tool:'+e.name],!!e.ok)" in TPL
    assert "if(!s.ok)spread(p,false)" in TPL
    # kenar zinciri infekte renge yanar
    assert "e.hot=now()+dur;e.hc=col" in TPL
    # EVRENSEL: demoda değil ANA kodda — her stageShow'dan (küre+klasik, canlı+demo) geçer
    assert "EVRENSEL KANCA" in TPL
    # çift tetik koruması (toolEv + stage arac aynı anda yakmasın)
    assert "spread._k===_key" in TPL


def test_calisan_kure_buyur_ve_sample_dayanikli():
    # küre modunda çalışan düğüm act + odak ile BÜYÜR (yarıçap ölçeklenir)
    assert "gw=1+.95*Math.min(1,aa)+1.15*(nb._fc||0)" in TPL
    assert "r2=(nb.r||2)*kk*1.2*gw" in TPL
    # sample yolu: araç execute'u hata atsa bile sohbet çökmesin (sarmalanır)
    assert "catch(e){return{hata:String((e&&e.message)||e)}}" in TPL
    # boş/hatalı yanıtta balon silinmez, bilgi verir (yasak 'Yanıt alınamadı' ifadesi yok)
    assert "Yanıt alınamadı" not in TPL
    assert "bağlantı sorunu, tekrar dene" in TPL
    # boş metinde araçsız takip çağrısı (garanti metin cevap)
    assert "yalnız METİN olarak yanıtla (araç kullanma)" in TPL


def test_kullanici_zoom_pan_kamerayi_duraklatir():
    # pinch/pan/wheel kullanıcı etkileşimi kamerayı duraklatır (küre modunda V ezilmesin)
    assert "let ptr={},moved=0,drag=null,UCAMT=0" in TPL
    assert "if(ids.length===2||!drag)UCAMT=now()" in TPL          # pinch + pan damgası
    assert "V.k*(e.deltaY<0?1.1:.9)));UCAMT=now()" in TPL         # wheel zoom damgası
    assert "now()-UCAMT<6000)" in TPL                             # 6 sn kamera durur (paused)
    assert "if(paused){CAMV.k=V.k;CAMV.x=V.x;CAMV.y=V.y}" in TPL  # duraklamada V ezilmez


def test_bitis_yesili_soner_ve_sohbet_ayri_panel():
    # görev bitiş yeşili/bandı sürekli kalmaz: dalga sonrası söner ve FIN temizlenir
    assert "if(ba<=0){FIN=null;}" in TPL
    assert "holdEnd=waveEnd+2600" in TPL
    # sohbet AYRI panel: canlı küre modunda tüm geçmiş kaydırılabilir (yalnız son mesaj değil)
    assert "SOHBET AYRI PANEL" in TPL
    assert "max-height:46vh" in TPL
    assert "body.short.lv #dock .msgs .m{display:inline-block" in TPL
    # sohbet aç/kapa düğmesi
    assert 'ctg.classList.toggle("on")' in TPL


def test_evrimles_mitoz_komutu():
    # 'evrimleş' komutu tanınır ve mitoz/bölünme görselini tetikler
    assert "evrimle[şs]|evrim\\s*mod|evolve" in TPL
    assert "function evolveFx(" in TPL and "window.__evolve=evolveFx" in TPL
    assert "function drawMitosis(" in TPL
    assert "MIT.push({nid:n.id" in TPL                       # yavru küre efekti kuyruğa
    assert "ofMit(ts);try{drawMitosis()}" in TPL             # her kare çizilir
    # 'kendini geliştir' de tanınır: görsel + canlıda otopilota görev / artifact'ta Claude önerisi
    assert "kendini?\\s*geli[şs]tir" in TPL
    assert "Kendini geliştirme görevi otopilota bırakıldı" in TPL
    # artifact önerisi: SORU SORMADAN kararlı tek somut adım
    assert "SORU SORMA" in TPL and "SOMUT TEK bir iyileştirme adımı" in TPL
    # kalıcı+sürekli evrim sunucuda: LOS_BEYIN_EVOLVE
    assert "LOS_BEYIN_EVOLVE=1" in TPL


def test_serve_surekli_evrim_opt_in():
    # --serve'e eklenen sürekli öz-geliştirme: opt-in (LOS_BEYIN_EVOLVE=1), idle_evolve.start çağırır
    src = (Path(bg.__file__)).read_text(encoding="utf-8")
    assert "def _maybe_start_evolve(" in src
    assert 'os.environ.get("LOS_BEYIN_EVOLVE", "0") != "1"' in src   # varsayılan KAPALI
    assert "idle_evolve.start(" in src
    assert "_maybe_start_evolve()" in src                             # main --serve içinde çağrılır


def test_mobil_cift_dokun_yakinlas_ve_arama_sifirla_var():
    # #439342 mobil cila: çift dokun=yakınlaş (yeni), arama paleti + sıfırla (mevcut, korunur)
    assert "function dblZoom(" in TPL
    assert "let lastTap=" in TPL
    assert "_dt<320" in TPL                       # çift dokun eşiği
    assert "V.k*1.9" in TPL                        # hit noktasına yakınlaşma
    assert "if(V.k>=2.6){" in TPL and "fit()" in TPL   # çok yakınsa sıfırla
    assert "UCAMT=now()" in TPL                    # kamerayı duraklat (ezilmesin)
    # zaten var olan mobil erişim korunur: düğüm arama paleti + görünümü sıfırla düğmesi
    assert "function palOpen(" in TPL
    assert '$("bf").onclick=()=>{window.UZ=false;fit()}' in TPL


def test_kure_karakteri_ultron_nefes_ve_salinim():
    # 3D kürelere karakter: yavaş nefes (faz düğüme özel) + boşta tedirgin salınım,
    # aktif/odaklı kürede sakinleşir; ?nochar ile kapanır; hit-test bozulmaz (n.x atanmadan uygulanır)
    assert "var CHAR=" in TPL and "?char" in TPL   # varsayılan KAPALI, ?char açar
    assert "KARAKTER (Ultron)" in TPL
    assert "breath=1+.045*Math.sin(T*1.05+n._ph)" in TPL     # nefes
    assert 'CHAR&&n.kind!=="ext"' in TPL                      # ext küreler hariç, salınım
    assert "*_rest" in TPL                                    # aktif/odakta salınım kesilir
    assert "(CHAR?breath:1)" in TPL                           # yarıçapa nefes uygulanır


def test_klasik_grafta_da_ultron_karakteri_harman():
    # Harman (kullanıcı: 'Ultron modu klasik de olsun'): klasik grafta da nefes+salınım.
    assert "function chR(" in TPL and "function chB(" in TPL and "function chPh(" in TPL
    # küre kendi yapar -> klasik salınım yalnız sphere dışında (çift uygulama yok)
    assert "window.__SPH" in TPL and 'n.kind==="ext"' in TPL
    # aktif/odaktaki (sel) düğüm sakinleşir
    assert "sel===n" in TPL and "(n.act||0)*1.6" in TPL
    # X/Y salınımı taşır (çizim + hit-test aynı transform -> tıklama bozulmaz)
    assert "chR(n)" in TPL and "Math.sin(now()/650+chPh(n))" in TPL
    # yarıçap nefesi klasik çizimde uygulanır
    assert "*chB(n,ts)*V.k*DPR" in TPL
    # CHAR tek kaynak (blok 1), küre+klasik ortak
    assert TPL.count("var CHAR=") == 1


def test_evrimde_renk_kaymasi_hshift():
    # #ac1b5b: evrim sırasında (n._ev aktif) düğüm rengi geçici hue döndürmesiyle kayar
    assert "function hshift(" in TPL                 # hue döndürme yardımcısı
    assert "function hshift(" in TPL and "n._ev>now())?hshift(" not in TPL   # renk kayması kaldırıldı (sabit renk)
    assert "n._ev=now()+2200" in TPL                 # evolveFx damgası


def test_arac_cagrisinda_kure_cagirana_girer():
    # #ba2b43: toolEv araç küresine _in (çağıran=agent.loop, süre) damgası; sphereSet içeri çeker + yarıçapı küçültür, bitince çıkar
    assert "_tn._in={h:_hn" in TPL
    assert "İÇİNE GİR (#ba2b43)" in TPL
    assert "*(1-.5*_ie)}}" in TPL
