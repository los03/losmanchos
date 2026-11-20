"""Terminal render yardimcilari — banner, durum, spinner, adim gostergesi."""

import sys
import time
import threading
from datetime import datetime

_RESET = "\033[0m"
_BOLD = "\033[1m"
_DIM = "\033[2m"
_RED = "\033[31m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_BLUE = "\033[34m"
_CYAN = "\033[36m"


def _c(code, text):
    return f"{code}{text}{_RESET}"


def banner():
    art = [
        "  _                     _",
        " | | ___  ___ _ __ ___  _ __ | |__   ___  _ __  ___",
        " | |/ _ \\/ __| '_ ` _ \\| '_ \\| '_ \\ / _ \\| '_ \\/ __|",
        " | | (_) \\__ \\ | | | | | |_) | | | | (_) | | | \\__ \\",
        " |_|\\___/|___/_| |_| |_| .__/|_| |_|\\___/|_| |_|___/",
        "                       |_|",
    ]
    print(_c(_CYAN, "\n".join(art)))
    print(_c(_DIM, "  losmanchos — kendi kodunu gelistiren ajan\n"))


def status_bar(session_id="", step=0, total=0, model="", extra="", show_clock=False):
    """Durum cubugu.

    show_clock=True verilirse sagda (veya son ogede) HH:MM:SS biciminde
    anlik saat gosterilir.
    """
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
        parts.append(str(extra))
    if show_clock:
        parts.append(datetime.now().strftime("%H:%M:%S"))
    if parts:
        line = "  " + _c(_DIM, " | ").join(_c(_BLUE, p) for p in parts)
        print(line)


def menu(show_tip=True):
    """Kullaniciya kullanilabilir komutlari ve kullanim ipucunu gosterir.

    Iki bolumden olusur:
      1. Komut listesi: /help, /exit, /reset, /model, /search
      2. Kullanim ipucu (show_tip=True ise)

    Args:
        show_tip (bool): True ise altta kullanim ipucu basilir.

    Returns:
        None: Cikti stdout'a yazilir.
    """
    print(_c(_DIM, "  komutlar: /help  /exit  /reset  /model  /search"))
    if show_tip:
        print(_c(_DIM, "  yaz ve Enter'a bas — cikmak icin /exit"))
    print()


def success(msg):
    print(_c(_GREEN, f"  ✓ {msg}"))


def error(msg):
    print(_c(_RED, f"  ✗ {msg}"))


def warn(msg):
    print(_c(_YELLOW, f"  ! {msg}"))


def info(msg):
    print(_c(_BLUE, f"  i {msg}"))


def plan(msg):
    print(_c(_CYAN, f"  → {msg}"))


class Spinner:
    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, msg="calisiyor"):
        self.msg = msg
        self._stop = threading.Event()
        self._thread = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()
        return False

    def start(self):
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self):
        i = 0
        while not self._stop.is_set():
            frame = self.FRAMES[i % len(self.FRAMES)]
            sys.stdout.write(f"\r  {_c(_CYAN, frame)} {self.msg}...")
            sys.stdout.flush()
            i += 1
            time.sleep(0.1)

    def stop(self, final=None):
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)
        sys.stdout.write(chr(13) + chr(32) * 60 + chr(13))
        sys.stdout.flush()
        if final:
            print(_c(_GREEN, f"  ok {final}"))
