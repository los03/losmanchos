# -*- coding: utf-8 -*-
"""Ajan tarafı heartbeat: guard.py takılmayı (hang) buradan anlar.

Guard LOS_HEARTBEAT=<dosya> verir. Ajan:
  beat()  -> "çalışıyorum" (busy) damgası; olay yayınlayınca ve her adımda çağrılır
  idle()  -> kullanıcı girdisi beklerken (input) takılma sayılmaz
SIGUSR1 gelince tüm iş parçacığı yığınları stderr'e dökülür (guard kök neden için ister).
Env yoksa her şey no-op. Sadece stdlib.
"""
import faulthandler
import os
import signal
import sys
import time
from contextlib import contextmanager

_PATH = os.environ.get("LOS_HEARTBEAT", "")
_last = 0.0


def _write(state):
    if not _PATH:
        return
    try:
        with open(_PATH, "w") as f:
            f.write(f"{state} {time.time():.3f}")
    except Exception:
        pass


def beat():
    """Busy damgası. Saniyede en fazla bir yazım (olay fırtınasında ucuz kalsın)."""
    global _last
    now = time.time()
    if now - _last >= 1.0:
        _last = now
        _write("busy")


def install():
    if not _PATH:
        return
    if hasattr(signal, "SIGUSR1"):
        try:
            faulthandler.register(signal.SIGUSR1, file=sys.stderr, all_threads=True, chain=False)
        except Exception:
            pass
    _write("busy")


@contextmanager
def idle():
    """with idle(): input(...)  — girdi beklerken guard hang saymaz."""
    _write("idle")
    try:
        yield
    finally:
        global _last
        _last = 0.0
        beat()
