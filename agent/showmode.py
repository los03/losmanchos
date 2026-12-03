# -*- coding: utf-8 -*-
"""Güvenli gösteri modu: canlı yayında izleyici mesajı araç/shell/dosya yazımı TETİKLEYEMESİN.

Aktif olunca (fail-closed):
  - executor.run          -> komut ÇALIŞMAZ (skipped)
  - ToolRegistry.call     -> hiçbir araç çalışmaz (LOS_SHOW_TOOLS ile açıkça izin verilenler hariç)
  - SelfEditor.propose    -> dosya yazımı reddedilir
  - '/komut' girdileri    -> webterm'de izleyiciden kabul edilmez

Etkinleştirme:
  LOS_SHOW=1                  -> süreç boyunca (yayın makinesi)
  viewer() bağlam yöneticisi  -> yalnız o istek boyunca (webterm /ask {"viewer": true})
İşçi iş parçacığı ayrı thread olduğundan bayrak süreç-geneli sayaçtır (tek görev/tek seferde).
"""
import contextlib
import os
import threading

ENV_VAR = "LOS_SHOW"
ENV_TOOLS = "LOS_SHOW_TOOLS"      # virgüllü araç adları; varsayılan boş = hiçbiri
MSG = "gösteri modu: izleyici isteği araç/komut/dosya yazımı çalıştıramaz"

_lock = threading.Lock()
_depth = 0


def active():
    """Gösteri modu açık mı (env VEYA bir viewer() isteği sürüyor)."""
    if str(os.environ.get(ENV_VAR, "")).strip().lower() in ("1", "true", "yes", "on"):
        return True
    return _depth > 0


@contextlib.contextmanager
def viewer():
    global _depth
    with _lock:
        _depth += 1
    try:
        yield
    finally:
        with _lock:
            _depth = max(0, _depth - 1)


def allowed_tools():
    return {x.strip() for x in str(os.environ.get(ENV_TOOLS, "")).split(",") if x.strip()}


def tool_allowed(name):
    return (not active()) or name in allowed_tools()
