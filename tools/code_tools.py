"""Kod tabaninda hedefli calisma araclari — ajana 'benim gibi dusunmeyi' ogretir."""

from agent.self_tools import read_range as _read_range
from agent.self_tools import grep_symbol as _grep_symbol
from agent.self_tools import patch_file as _patch_file
from agent.self_tools import affected_tests as _affected_tests


def read_range(path: str, start: int, end: int) -> str:
    """Dosyanin sadece [start, end] satirlarini oku (1-tabanli). Buyuk dosyada hedefli okuma. Kullanim: read_range('ui/render.py', 131, 140)"""
    return _read_range(path, start, end)


def grep_symbol(name: str, extensions=(".py",), max_results: int = 200) -> str:
    """Bir sembolun (fonksiyon/sinif) TUM gecis noktalarini bul: tanim + cagrilar. Bir fonksiyonu degistirmeden ONCE kullan. Kullanim: grep_symbol('status_bar')"""
    return _grep_symbol(name, extensions=extensions, max_results=max_results)


def patch_file(path: str, old: str, new: str, count: int = 1) -> str:
    """Dosyada 'old' metnini 'new' ile degistir. Tum dosyayi yeniden yazmaz; sadece ilgili blogu degistirir. Syntax kontrolu yapar, yedek alir. Kullanim: patch_file('ui/render.py', 'def menu() -> None:', 'def menu(show_tip=True) -> None:')"""
    return _patch_file(path, old, new, count=count)


def affected_tests(path: str) -> str:
    """Bir kaynak dosyayla ilgili test dosyalarini bul. Kullanim: affected_tests('ui/render.py')"""
    return _affected_tests(path)
