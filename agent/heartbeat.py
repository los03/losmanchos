# -*- coding: utf-8 -*-
"""Kalp atışı: guard.py takılmayı (hang/sonsuz döngü) bununla anlar.

Süreç `LOS_HEARTBEAT=<dosya>` ile başlatıldıysa çalışır, yoksa hiçbir şey yapmaz.
  idle(where)  -> kullanıcı girdisi bekleniyor; guard süre saymaz
  busy(where)  -> iş yapılıyor; uzun süre yeni atış gelmezse guard takıldı sayar
  pulse()      -> busy iken "hâlâ ilerliyorum" (LLM token'ı, komut çıktısı vb.)
Ayrıca SIGUSR1 gelince tüm thread'lerin yığınını stderr'e basar (faulthandler);
guard öldürmeden önce bunu ister, böylece takıldığı satır rapora düşer.
Sadece stdlib; repo içinden başka modül import etmez.
"""
import json
import os
import time
from contextlib import contextmanager

HB_PATH = os.environ.get("LOS_HEARTBEAT", "")
_MIN_GAP = 2.0
_last = {"state": None, "where": "", "t": 0.0}


def _install_dump():
    try:
        import faulthandler
        import signal
        import sys
        faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True)
    except Exception:
        pass


if HB_PATH:
    _install_dump()


def _write(state, where):
    now = time.time()
    if state == _last["state"] and where == _last["where"] and now - _last["t"] < _MIN_GAP:
        return
    _last.update(state=state, where=where, t=now)
    tmp = f"{HB_PATH}.{os.getpid()}.tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump({"pid": os.getpid(), "state": state, "where": where[:120], "ts": now}, f)
        os.replace(tmp, HB_PATH)
    except Exception:
        pass


def busy(where=""):
    if HB_PATH:
        _write("busy", where)


def idle(where="input"):
    if HB_PATH:
        _write("idle", where)


def pulse():
    if HB_PATH and _last["state"] == "busy":
        _write("busy", _last["where"])


@contextmanager
def working(where=""):
    busy(where)
    try:
        yield
    finally:
        idle()


def read(path):
    """guard tarafı: dosyayı oku, yoksa/bozuksa None."""
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return None
