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
import subprocess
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


def communicate(proc, timeout=None, step=5.0):
    """proc.communicate(timeout) gibi, ama beklerken `step` sn'de bir heartbeat atar.

    Komutun KENDİ zaman aşımı (timeout) gerçek takılmayı sınırlar: süre dolunca
    subprocess.TimeoutExpired yükselir (çağıran öldürür). Meşru uzun komut (pip install,
    sleep 60) guard tarafından 'takıldı' sanılmaz.
    """
    deadline = None if timeout is None else time.time() + timeout
    while True:
        beat()
        wait = step if deadline is None else min(step, max(deadline - time.time(), 0.01))
        try:
            return proc.communicate(timeout=wait)
        except subprocess.TimeoutExpired:
            if deadline is not None and time.time() >= deadline:
                raise
