# -*- coding: utf-8 -*-
"""crt.sh sonuc onbellegi: recon_crtsh ve scan_subdomains ortak kullanir."""
import time
import threading

TTL = 600
_lock = threading.Lock()
_cache = {}


def get(domain):
    """Taze kayit varsa set dondurur, yoksa None (bos set = basarili ama sonuc yok)."""
    with _lock:
        e = _cache.get(domain.lower())
        if e and time.time() - e[0] < TTL:
            return set(e[1])
    return None


def put(domain, subs):
    with _lock:
        _cache[domain.lower()] = (time.time(), set(subs))


def clear():
    with _lock:
        _cache.clear()
