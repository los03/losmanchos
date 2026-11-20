"""Kullanıcı onay kapısı. Terminal + bildirim."""

import logging

log = logging.getLogger("los.gate")

_approval_callback = None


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
    print(f"\n⚠ KENDİ KODUNU DEĞİŞTİRMEK İSTİYOR")
    print(f"  Dosya: {file}")
    print(f"  Eylem: {action}")
    if reason:
        print(f"  Sebep: {reason}")
    print(f"\n{diff}\n")
    try:
        ans = input("Onaylıyor musun? [e/H] ▸ ").strip().lower()
        return ans in ("e", "evet", "y", "yes")
    except (EOFError, KeyboardInterrupt):
        return False
