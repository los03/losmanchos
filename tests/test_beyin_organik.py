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


def test_mikrop_atesi_yayilma_hata_kirmizi_basari_yesil():
    # spread: BFS halka halka bulaşma; hata kırmızı (uzun), başarı yeşil (kısa)
    assert "function spread(startId,ok,opt)" in TPL
    assert '"#30d158":"#ff453a"' in TPL              # ok=yeşil, hata=kırmızı
    # düğüm rengi ateş (_fv) rengini öncelikler
    assert "n._fv&&n._fv.u>now()" in TPL
    # araç olayında başarı/hata yayılır, LLM hatasında kırmızı yayılır
    assert "spread('tool:'+e.name,!!e.ok)" in TPL
    assert 'if(!s.ok)spread(' in TPL
    # kenar zinciri infekte renge yanar
    assert "e.hot=now()+dur;e.hc=col" in TPL
