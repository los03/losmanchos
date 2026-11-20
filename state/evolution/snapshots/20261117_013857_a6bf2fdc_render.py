"""Terminal render yardimcilari — banner, durum, spinner, adim gostergesi."""

import sys
import time
import threading

# ---------------------------------------------------------------- renkler
_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_BLUE = "\033[34m"
_CYAN = "\033[36m"


def _c(code: str, text: str) -> str:
    return f"{code}{text}{_RESET}"


# ---------------------------------------------------------------- banner
def banner() -> None:
    art = r"""
  _                     _
 | | ___  ___ _ __ ___  _ __ | |__   ___  _ __  ___
 | |/ _ \/ __| '_ ` _ \| '_ \| '_ \ / _ \| '_ \/ __|
 | | (_) \__ \ | | | | | |_) | | | | (_) | | | \__ \
 |_|\___/|___/_| |_| |_| .__/|_| |_|\___/|_| |_|___/
                       |_|
"""
    print(_c(_CYAN, art))
    print(_c(_DIM, "  losmanchos — kendi kodunu gelistiren ajan\n"))


def status_bar(session_id: str = "", step: int = 0, total: int = 0,
               model: str = "", extra: str = "") -> None:
    """Durum cubugu. Eski cagri: status_bar(session_id, step, total)"""
    parts = []
    if session_id:
        sid = str(session_id)
        if len(sid) > 8:
            sid = sid[:8] + "..."
        parts.append(f"oturum: {sid}")
    if total:
        parts.append(f"adim: {step}/{total}")
    elif step:
        parts.append(f"adim: {step}")
    if model:
        parts.append(f"model: {model}")
    if extra:
        parts.append(extra)
    line = " | ".join(parts) if parts else "hazir"
    print(_c(_DIM, f"[{line}]"))


# ---------------------------------------------------------------- temel mesajlar
def success(msg: str) -> None:
    print(_c(_GREEN, f"  ✓ {msg}"))


def error(msg: str) -> None:
    print(_c(_RED, f"  ✗ {msg}"))


def warn(msg: str) -> None:
    print(_c(_YELLOW, f"  ! {msg}"))


def info(msg: str) -> None:
    print(_c(_BLUE, f"  i {msg}"))


def plan(msg: str) -> None:
    print(_c(_CYAN, f"  → {msg}"))


def step(n: int, total: int, msg: str) -> None:
    """Adim gostergesi: 'calisiyor mu?' sorusunu onler."""
    print(_c(_CYAN, f"  [{n}/{total}] {msg}"))


# ---------------------------------------------------------------- spinner
class Spinner:
    """Uzun suren islemlerde canli donen gosterge. Terminal sessiz kalmasin."""

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, msg: str = "calisiyor"):
        self.msg = msg
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()
        return False

    def start(self) -> None:
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self) -> None:
        i = 0
        while not self._stop.is_set():
            frame = self.FRAMES[i % len(self.FRAMES)]
            sys.stdout.write(f"\r  {_c(_CYAN, frame)} {self.msg}...")
            sys.stdout.flush()
            i += 1
            time.sleep(0.1)

    def stop(self, final: str | None = None) -> None:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)
        # satiri temizle
        sys.stdout.write("\r" + " " * 60 + "\r")
        sys.stdout.flush()
        if final:
            print(_c(_GREEN, f"  ✓ {final}"))


def thinking(msg: str = "dusunuyorum") -> Spinner:
    """Kullanim: with thinking('LLM yanit bekleniyor'): ..."""
    return Spinner(msg)


def menu() -> None:
    """Ana menu kisayollari ve ipucu."""
    print(_c(_DIM, "  komutlar: /help  /exit  /reset  /model  /search"))
    print(_c(_DIM, "  yaz ve Enter'a bas — cikmak icin /exit"))
    print()
