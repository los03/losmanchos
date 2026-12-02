"""Buyuk dosya haritasi — LLM'e dosyanin yapisal ozetini verir."""
from agent.file_map import file_map as _file_map, find_in_file as _find_in_file


def file_map(path: str) -> str:
    """Bir Python dosyasinin yapisal haritasini cikar: import'lar, siniflar, fonksiyonlar ve satir araliklari. Buyuk dosyalarda LLM'in ilgili yeri hizlica bulmasini saglar. Kullanim: file_map('agent/loop.py')"""
    return _file_map(path)


def find_in_file(path: str, needle: str) -> str:
    """Bir dosyada kelime/ifade ara, satir numaralariyla dondur. read_range ile hedefli okuma icin kullan. Kullanim: find_in_file('agent/loop.py', 'def _ask')"""
    return _find_in_file(path, needle)
