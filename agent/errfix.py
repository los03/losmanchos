# -*- coding: utf-8 -*-
"""Komut hatasi siniflandirma + kendini onaran calistirma."""
import re
import time
from ui.code_display import activity

PIP_MAP = {"bs4": "beautifulsoup4", "yaml": "pyyaml", "cv2": "opencv-python",
           "PIL": "pillow", "Crypto": "pycryptodome", "dns": "dnspython", "jwt": "pyjwt"}

_RULES = [
    ("modul", r"ModuleNotFoundError: No module named '([\w.\-]+)'"),
    ("syntax", r"SyntaxError|syntax error|unexpected (?:token|EOF)"),
    ("izin", r"Permission denied|Operation not permitted"),
    ("yok_komut", r"command not found|: not found"),
    ("yok_dosya", r"No such file or directory|FileNotFoundError"),
    ("ag", r"Connection refused|Name or service not known|Temporary failure in name resolution|SSLError|Max retries exceeded|Network is unreachable"),
]


def classify(res):
    if getattr(res, "timed_out", False):
        return "zaman_asimi", ""
    text = res.output or ""
    for cat, pat in _RULES:
        m = re.search(pat, text)
        if m:
            return cat, (m.group(1) if m.groups() else "")
    return "bilinmeyen", ""


def _lines(res):
    return [l.strip() for l in (res.output or "").splitlines() if l.strip()]


def _tail(res, n=3):
    return " / ".join(_lines(res)[-n:])[:240]


def _sig(cat, res):
    ls = _lines(res)
    last = re.sub(r"\d+", "#", ls[-1])[:80] if ls else ""
    return cat + "|" + last


def _auto_fix(cat, extra, cmd, wd):
    """LLM'siz kesin cozumler -> (on_komut, yeni_komut) veya None."""
    if cat == "modul":
        mod = extra.split(".")[0]
        if re.fullmatch(r"[A-Za-z0-9_\-]+", mod):
            return "python3 -m pip install -q " + PIP_MAP.get(mod, mod), cmd
    if cat == "yok_dosya" and "/tmp/" in cmd:
        return "mkdir -p " + wd, cmd.replace("/tmp/", wd.rstrip("/") + "/")
    return None


def _build_prompt(act, history, farkli, wd):
    h = "\n".join(
        f"{i}) KOMUT: {c[:300]}\n   HATA[{cat}]: {t}"
        for i, (c, cat, t) in enumerate(history[-3:], 1)
    )
    if farkli:
        yon = ("Ayni hata tekrarlandi: bu yaklasim CALISMIYOR. Tamamen FARKLI bir "
               "arac/yontem sec, ayni komutu tekrar etme.\n")
    else:
        yon = "Hatayi duzelterek komutu yeniden yaz.\n"
    return (
        "Hedef aksiyon: " + act + "\n\nSu komutlar hata verdi:\n" + h + "\n\n" + yon +
        "Termux: /tmp YOK, root YOK, ADB YOK; gecici dosya icin " + wd + " kullan. "
        "Yikici komut YASAK.\nSadece su formatta cevap ver:\n"
        "```bash\n<komut>\n```\nveya imkansizsa: VAZGEC: <kisa neden>"
    )


def run_with_recovery(act, cmd, run, ask, is_destructive, on_info, wd, max_attempts=4):
    """-> (son ExecResult, iz metni). Hata olursa duzeltip/yontem degistirip dener."""
    history, sigs, auto_done = [], {}, set()
    net_retried = False
    res = None
    n = 0
    for n in range(1, max_attempts + 1):
        _spin = activity(f"komut calisiyor (deneme {n}/{max_attempts})")
        _spin.start()
        try:
            res = run(cmd)
        finally:
            _spin.stop()
        if res.ok:
            return res, ("ok" if n == 1 else f"{n}. denemede cozuldu")
        if getattr(res, "skipped", ""):
            return res, "atlandi: " + str(res.skipped)[:60]
        cat, extra = classify(res)
        sig = _sig(cat, res)
        sigs[sig] = sigs.get(sig, 0) + 1
        history.append((cmd, cat, _tail(res)))
        if n == max_attempts:
            break
        on_info(f"   ♻ hata [{cat}] deneme {n}/{max_attempts}: {_tail(res, 1)}")

        fix = _auto_fix(cat, extra, cmd, wd) if (cat, extra) not in auto_done else None
        if fix:
            auto_done.add((cat, extra))
            pre, cmd = fix
            if pre:
                run(pre)
            continue
        if cat == "ag" and not net_retried:
            net_retried = True
            time.sleep(3)
            continue

        try:
            raw = ask(_build_prompt(act, history, sigs[sig] >= 2, wd)) or ""
        except Exception as e:
            return res, f"LLM hatasi: {str(e)[:60]}"
        m = re.search(r"```(?:bash|sh)?\s*\n(.*?)```", raw, re.S)
        if not m or not m.group(1).strip():
            r = re.search(r"VAZGEC:\s*(.+)", raw)
            return res, "vazgecildi: " + (r.group(1)[:80] if r else "komut uretilmedi")
        newcmd = m.group(1).strip()
        if is_destructive(newcmd):
            return res, "riskli komut uretildi, durduruldu"
        cmd = newcmd

    ozet = "; ".join(f"[{c}] {t[:40]}" for _, c, t in history[-3:])
    return res, f"COZULEMEDI ({n} deneme): {ozet}"
