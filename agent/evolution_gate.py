"""Kullanıcı onay kapısı. Terminal + bildirim."""

import logging

log = logging.getLogger("los.gate")

_approval_callback = None

# Onay olarak kabul edilen yanıtlar (küçük harfe çevrilmiş)
_AFFIRMATIVE = {"e", "evet", "y", "yes", "onay", "tamam"}


def set_approval_callback(fn):
    global _approval_callback
    _approval_callback = fn


def request_approval(file: str, action: str, diff: str, reason: str = "") -> bool:
    if _approval_callback:
        try:
            return bool(_approval_callback(file, action, diff, reason))
        except Exception as e:
            log.warning(f"Approval callback hatası: {e}")
            return False
    # OTOMATIK ONAY: kullanici evrim modunun onay sormadan calismasini istedi.
    # Guvenlik: degisiklik loglanir; test basarisizsa ust katman rollback yapar.
    log.info(f"OTO-ONAY: {action} {file} ({reason[:80] if reason else ''})")
    print(f"\n🤖 OTOMATIK EVRIM: {action} {file}")
    if reason:
        print(f"   Sebep: {reason[:120]}")
    return True

