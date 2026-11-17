"""Basit iki bölüm — sohbet ve komut ayrı görünsün."""

import sys
from rich.console import Console
from rich.panel import Panel
from rich.text import Text
from rich import box

console = Console()


class SimpleSplit:
    """Sohbet ve komut ayrı renklerde, ayrı kutularda."""

    def user(self, text: str):
        console.print(f"\n[bold blue]👤 Sen:[/] {text[:200]}")
        sys.stdout.flush()

    def ai(self, text: str):
        if not text.strip():
            return
        console.print(Panel(
            Text(text[:1000], style="bright_white"),
            title="[bold green]🤖 Los[/]",
            title_align="left",
            border_style="green",
            box=box.ROUNDED,
            padding=(0, 1),
        ))

    def cmd(self, command: str):
        console.print(f"\n[yellow]┌─ ⚡ Komut ─────────────────────[/]")
        sys.stdout.flush()
        console.print(f"[yellow]│[/] [bright_white]{command[:200]}[/]")
        sys.stdout.flush()

    def output(self, text: str, ok: bool = True):
        style = "bright_white" if ok else "red"
        icon = "📤" if ok else "❌"
        for line in text.split("\n")[:10]:
            if line.strip():
                console.print(f"[{style}]{icon} {line[:200]}[/]")
                sys.stdout.flush()
        console.print("[yellow]└────────────────────────────────[/]")
        sys.stdout.flush()

    def status(self, msg: str):
        console.print(f"[dim]  ℹ  {msg[:200]}[/]")
        sys.stdout.flush()

    def success(self, msg: str):
        console.print(f"[bold green]  ✅ {msg[:200]}[/]")
        sys.stdout.flush()

    def error(self, msg: str):
        console.print(f"[bold red]  ❌ {msg[:200]}[/]")
        sys.stdout.flush()

    def warn(self, msg: str):
        console.print(f"[bold yellow]  ⚠  {msg[:200]}[/]")
        sys.stdout.flush()


_SPLIT = None


def get_split() -> SimpleSplit:
    global _SPLIT
    if _SPLIT is None:
        _SPLIT = SimpleSplit()
    return _SPLIT
