"""Agent'in 'dusunme' akisini renkli, ayrismis, kaymayan sekilde gosterir."""

import sys
import textwrap

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_BLUE = "\033[34m"
_MAGENTA = "\033[35m"
_CYAN = "\033[36m"
_WHITE = "\033[37m"
_GRAY = "\033[90m"


def _c(code, text):
    return f"{code}{text}{_RESET}"


def _term_width(default=80):
    try:
        import shutil
        return max(40, shutil.get_terminal_size((default, 24)).columns)
    except Exception:
        return default


def _wrap(text, prefix="", width=None):
    """Uzun metni terminal genisligine gore kaydirmadan sar."""
    width = width or (_term_width() - 4)
    lines = text.splitlines() or [""]
    out = []
    for ln in lines:
        if not ln.strip():
            out.append("")
            continue
        for chunk in textwrap.wrap(
            ln, width=max(20, width - len(prefix)),
            break_long_words=True, break_on_hyphens=False,
        ):
            out.append(prefix + chunk)
    return out


# ---------------------------------------------------------------- bloklar
def header(title, color=_CYAN):
    """Bolum basligi — ust/alt cizgili."""
    w = _term_width()
    bar = "─" * (w - 2)
    print()
    print(_c(color, "┌" + bar + "┐"))
    print(_c(color, "│ ") + _c(_BOLD + color, title))
    print(_c(color, "└" + bar + "┘"))


def thought(text):
    """Agent'in dusuncesi — sarmalanmis, soluk, girintili."""
    print(_c(_GRAY, "  💭 dusunuyor:"))
    for ln in _wrap(text, prefix="     "):
        print(_c(_DIM + _WHITE, ln))


def plan_step(n, total, text):
    """Plan adimi — numarali, renkli."""
    print(_c(_CYAN, f"  [{n}/{total}] ") + _c(_WHITE, text))


def action(text):
    """Agent bir eylem yapiyor (okuyor, yaziyor, ariyor)."""
    print(_c(_YELLOW, "  ⚡ ") + _c(_WHITE, text))


def result_ok(text):
    print(_c(_GREEN, "  ✓ ") + _c(_WHITE, text))


def result_err(text):
    print(_c(_RED, "  ✗ ") + _c(_WHITE, text))


def result_info(text):
    print(_c(_BLUE, "  i ") + _c(_WHITE, text))


def tool_call(name, kwargs=None):
    """Arac cagrisi — cerceveli, parametreleriyle."""
    kw = ""
    if kwargs:
        kw = ", ".join(f"{k}={v!r}" for k, v in kwargs.items())
        if len(kw) > 60:
            kw = kw[:57] + "..."
    print(_c(_MAGENTA, f"  🛠 {name}(") + _c(_DIM, kw) + _c(_MAGENTA, ")"))


def tool_result(name, text, max_lines=20):
    """Arac sonucu — cerceveli, kisaltilmis, kaymadan."""
    w = min(_term_width(), 100)
    bar = "─" * (w - 4)
    print(_c(_DIM, "  ┌" + bar + "┐"))
    lines = text.splitlines()
    shown = lines[:max_lines]
    for ln in shown:
        # uzun satirlari sar
        for chunk in textwrap.wrap(ln, width=w - 6) or [""]:
            print(_c(_DIM, "  │ ") + chunk)
    if len(lines) > max_lines:
        print(_c(_DIM, f"  │ ... {len(lines) - max_lines} satir daha"))
    print(_c(_DIM, "  └" + bar + "┘"))


def separator(label=""):
    """Ince ayirici — bolumler arasi nefes."""
    w = _term_width()
    if label:
        mid = f" {label} "
        side = max(0, (w - len(mid) - 2) // 2)
        print(_c(_DIM, "─" * side + mid + "─" * side))
    else:
        print(_c(_DIM, "─" * w))


def blank():
    print()


def final(text):
    """Agent'in nihai cevabi — belirgin, sarmalanmis."""
    print()
    print(_c(_GREEN, "  ┌─ yanit " + "─" * max(0, _term_width() - 12) + "┐"))
    for ln in _wrap(text, prefix="  │ "):
        print(_c(_WHITE, ln))
    print(_c(_GREEN, "  └" + "─" * max(0, _term_width() - 4) + "┘"))
    print()
