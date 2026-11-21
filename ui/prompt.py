"""Modern girdi satiri: kalici gecmis (ok tuslari), '/' komut tamamlama, alt durum cubugu.

prompt_toolkit YOKSA, TTY degilse veya LOS_SIMPLE_INPUT=1 ise sessizce eski input()'a duser
(zorunlu bagimlilik degil: pip install prompt_toolkit)."""
import os
import sys
from typing import Callable, Optional

# losmanchos.handle_command + intent UI komutlari (tests/test_ui_prompt.py esitligi dogrular)
SLASH_COMMANDS = {
    "/help": "komut listesi", "/status": "durum", "/tokens": "token kullanimi",
    "/files": "dosyalar", "/memory": "bellek", "/hatirla": "belleğe not ekle",
    "/log": "log", "/clear": "ekrani temizle", "/undo": "son degisikligi geri al",
    "/model": "model", "/new": "yeni oturum", "/reset": "oturumu sifirla",
    "/version": "surum", "/upgrade": "yukseltme", "/preflight": "on kontrol",
    "/search": "arama", "/diff": "fark", "/rollback": "geri al", "/snapshots": "anlik goruntuler",
    "/evolve": "evrim", "/exit": "cik", "/quit": "cik", "/q": "cik",
}


def toolbar_text(last_summary: str = "") -> str:
    """Alt cubuk metni (saf fonksiyon, test edilebilir)."""
    parts = ["Los", "/help komutlar", "↑↓ geçmiş", "] çok satır", "Ctrl+D çıkış"]
    if last_summary:
        parts.insert(1, last_summary.replace("📊 ", ""))
    return " · ".join(parts)


class Reader:
    def __init__(self, history_path=None, toolbar: Optional[Callable[[], str]] = None):
        self._toolbar = toolbar or (lambda: "")
        self._session = None
        if os.environ.get("LOS_SIMPLE_INPUT") == "1":
            return
        try:
            if not (sys.stdin.isatty() and sys.stdout.isatty()):
                return
            self._session = self._build(history_path)
        except Exception:
            self._session = None          # her sorunda eski input()

    @property
    def fancy(self) -> bool:
        return self._session is not None

    def _build(self, history_path, **kw):
        from prompt_toolkit import PromptSession
        from prompt_toolkit.auto_suggest import AutoSuggestFromHistory
        from prompt_toolkit.completion import Completer, Completion
        from prompt_toolkit.history import FileHistory, InMemoryHistory
        from prompt_toolkit.styles import Style

        class _Slash(Completer):
            def get_completions(self, document, complete_event):
                text = document.text_before_cursor
                if not text.startswith("/") or " " in text:
                    return
                for name, desc in SLASH_COMMANDS.items():
                    if name.startswith(text.lower()):
                        yield Completion(name, start_position=-len(text), display_meta=desc)

        hist = InMemoryHistory()
        if history_path:
            try:
                history_path.parent.mkdir(parents=True, exist_ok=True)
                hist = FileHistory(str(history_path))
            except Exception:
                pass
        style = Style.from_dict({
            "prompt": "#f4c430 bold",
            "bottom-toolbar": "bg:#0b1d3a #d9a441",
            "completion-menu.completion": "bg:#14315c #ffffff",
            "completion-menu.completion.current": "bg:#d9a441 #0b1d3a",
            "completion-menu.meta.completion": "bg:#14315c #9db4c8",
            "completion-menu.meta.completion.current": "bg:#d9a441 #0b1d3a",
        })
        return PromptSession(
            history=hist, completer=_Slash(), complete_while_typing=True,
            auto_suggest=AutoSuggestFromHistory(), style=style,
            bottom_toolbar=lambda: " " + self._toolbar(), **kw,
        )

    def read(self, prompt: str = "❯ ") -> str:
        """EOFError/KeyboardInterrupt input() ile ayni sekilde yukselir."""
        if self._session is None:
            return input("\n" + prompt)
        print()
        return self._session.prompt([("class:prompt", prompt)])


_reader: Optional[Reader] = None


def get_reader() -> Reader:
    global _reader
    if _reader is None:
        from config import CONFIG
        from tools.meter import get_meter
        _reader = Reader(CONFIG.state_dir / "input_history",
                         toolbar=lambda: toolbar_text(get_meter().last))
    return _reader
