"""Kod/renkli gosterim yardimcilari — agent calisirken ne yaptigini gosterir."""

import sys
import time
import threading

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
_BG_GRAY = "\033[48;5;236m"


def _c(code, text):
    return f"{code}{text}{_RESET}"


# ---------------------------------------------------------------- dil algila
_EXT_LANG = {
    ".py": "python", ".pyw": "python",
    ".js": "javascript", ".jsx": "javascript",
    ".ts": "typescript", ".tsx": "typescript",
    ".sh": "bash", ".bash": "bash", ".zsh": "bash",
    ".json": "json", ".yaml": "yaml", ".yml": "yaml",
    ".md": "markdown", ".html": "html", ".css": "css",
    ".java": "java", ".c": "c", ".h": "c",
    ".cpp": "cpp", ".hpp": "cpp", ".rs": "rust",
    ".go": "go", ".rb": "ruby", ".php": "php",
    ".sql": "sql", ".toml": "toml", ".xml": "xml",
}


def lang_for(path):
    for ext, lang in _EXT_LANG.items():
        if path.endswith(ext):
            return lang
    return "text"


# ---------------------------------------------------------------- basit syntax
# LLM'e gitmeden sadece terminalde renklendirme (token bazli, hafif)
_KEYWORDS = {
    "python": {"def", "class", "return", "if", "else", "elif", "for", "while",
               "import", "from", "as", "try", "except", "finally", "with",
               "lambda", "yield", "async", "await", "pass", "break",
               "continue", "and", "or", "not", "in", "is", "None", "True",
               "False", "self", "raise", "global", "nonlocal", "del"},
    "javascript": {"function", "return", "if", "else", "for", "while", "const",
                   "let", "var", "class", "import", "export", "from",
                   "async", "await", "try", "catch", "finally", "new",
                   "this", "null", "undefined", "true", "false"},
    "bash": {"if", "then", "else", "elif", "fi", "for", "while", "do", "done",
             "case", "esac", "function", "return", "echo", "cd", "export",
             "source", "local", "exit"},
}


def _highlight_line(line, lang):
    """Basit token bazli renklendirme."""
    stripped = line.lstrip()
    indent = line[: len(line) - len(stripped)]

    # yorum
    if lang in ("python", "bash") and stripped.startswith("#"):
        return indent + _c(_DIM + _GREEN, stripped)
    if lang in ("javascript", "typescript") and stripped.startswith("//"):
        return indent + _c(_DIM + _GREEN, stripped)

    # docstring / string kabaca (tirnak icindekiler)
    parts = []
    i = 0
    while i < len(stripped):
        ch = stripped[i]
        # string
        if ch in ('"', "'"):
            quote = ch
            j = i + 1
            while j < len(stripped) and stripped[j] != quote:
                if stripped[j] == "\\":
                    j += 1
                j += 1
            parts.append(_c(_YELLOW, stripped[i:j + 1]))
            i = j + 1
            continue
        # kelime
        if ch.isalpha() or ch == "_":
            j = i
            while j < len(stripped) and (stripped[j].isalnum() or stripped[j] == "_"):
                j += 1
            word = stripped[i:j]
            if word in _KEYWORDS.get(lang, set()):
                parts.append(_c(_CYAN + _BOLD, word))
            elif word in ("True", "False", "None", "null", "true", "false"):
                parts.append(_c(_MAGENTA, word))
            else:
                parts.append(word)
            i = j
            continue
        # sayi
        if ch.isdigit():
            j = i
            while j < len(stripped) and (stripped[j].isdigit() or stripped[j] == "."):
                j += 1
            parts.append(_c(_BLUE, stripped[i:j]))
            i = j
            continue
        parts.append(ch)
        i += 1
    return indent + "".join(parts)


# ---------------------------------------------------------------- kod blogu
def code_block(path, content, max_lines=60, show_line_no=True):
    """Dosya icerigini renkli, cerceveli, satir numarali bas."""
    lang = lang_for(path)
    lines = content.splitlines()
    total = len(lines)
    shown = lines[:max_lines]

    # baslik
    bar = "─" * 60
    print(_c(_DIM, f"┌{bar}┐"))
    print(_c(_DIM, "│ ") + _c(_BOLD + _CYAN, f"{path}") + _c(_DIM, f"  ({lang}, {total} satir)"))
    print(_c(_DIM, f"├{bar}┤"))

    for i, ln in enumerate(shown, 1):
        if show_line_no:
            num = _c(_DIM, f"{i:>4}│ ")
        else:
            num = ""
        colored = _highlight_line(ln, lang)
        print(_c(_BG_GRAY, num + colored))

    if total > max_lines:
        print(_c(_DIM, f"│ ... {total - max_lines} satir daha (read_range ile al)"))
    print(_c(_DIM, f"└{bar}┘"))


# ---------------------------------------------------------------- durum gostergesi
_ACTIVE = set()   # dönen tüm spinner'lar (girdi öncesi durdurulsun)


def stop_all_activities():
    """Girdi almadan önce çağrılır: arka planda dönen sayaç kalıp
    kullanıcının yazdığı metni \\r ile silmesin."""
    for a in list(_ACTIVE):
        try:
            a.stop()
        except Exception:
            pass


class Activity:
    """Uzun suren islemlerde canli durum: ne yapiyor + spinner + gecen sure."""

    FRAMES = ["⠋", "⠙", "⠹", "⠸", "⠼", "⠴", "⠦", "⠧", "⠇", "⠏"]

    def __init__(self, what="calisiyor"):
        self.what = what
        self._stop = threading.Event()
        self._thread = None
        self._start = None

    def __enter__(self):
        self.start()
        return self

    def __exit__(self, *exc):
        self.stop()
        return False

    def start(self):
        self._start = time.perf_counter()
        _ACTIVE.add(self)
        self._thread = threading.Thread(target=self._spin, daemon=True)
        self._thread.start()

    def _spin(self):
        try:
            from agent import heartbeat as _hb   # spinner dönerken bekçi takıldı sanmasın
        except Exception:
            _hb = None
        i = 0
        while not self._stop.is_set():
            if _hb is not None:
                _hb.pulse()
            elapsed = time.perf_counter() - self._start
            frame = self.FRAMES[i % len(self.FRAMES)]
            sys.stdout.write(
                f"\r  {_c(_CYAN, frame)} {_c(_WHITE, self.what)} "
                f"{_c(_DIM, f'({elapsed:.1f}s)')}   "
            )
            sys.stdout.flush()
            i += 1
            time.sleep(0.08)

    def stop(self, final=None):
        self._stop.set()
        _ACTIVE.discard(self)
        if self._thread:
            self._thread.join(timeout=1)
        elapsed = time.perf_counter() - self._start if self._start else 0
        sys.stdout.write("\r" + " " * 70 + "\r" + _RESET)  # satırı temizle + biçimi sıfırla
        sys.stdout.flush()
        if final:
            print(_c(_GREEN, f"  ✓ {final}") + _c(_DIM, f"  ({elapsed:.1f}s)"))


def activity(what="calisiyor"):
    return Activity(what)


def reading(path, start=None, end=None):
    """'Okuyorum' gostergesi — hangi dosya, hangi satirlar."""
    if start and end:
        return Activity(f"okuyorum: {path} [{start}-{end}]")
    return Activity(f"okuyorum: {path}")


def writing(path):
    return Activity(f"yaziyorum: {path}")


def thinking(msg="LLM yanit bekleniyor"):
    return Activity(msg)
