from rich.console import Console, Group
from rich.markdown import Markdown
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.live import Live
from rich.syntax import Syntax
from rich.rule import Rule
from rich.columns import Columns
from rich.align import Align
from rich import box

from config import CONFIG

console = Console()


# ═══════════════════════════════════════════════════════════
# BANNER — Gradient + modern
# ═══════════════════════════════════════════════════════════
def banner():
    console.print()
    art = Text()
    art.append("  ██╗     ██████╗ ███████╗\n", style="bold cyan")
    art.append("  ██║     ██╔═══██╗██╔════╝\n", style="bold cyan")
    art.append("  ██║     ██║   ██║███████╗\n", style="bold blue")
    art.append("  ██║     ██║   ██║╚════██║\n", style="bold blue")
    art.append("  ███████╗╚██████╔╝███████║\n", style="bold magenta")
    art.append("  ╚══════╝ ╚═════╝ ╚══════╝\n", style="bold magenta")

    console.print(Panel(
        Align.center(art),
        border_style="cyan",
        box=box.DOUBLE,
        padding=(1, 2),
    ))

    subtitle = Text()
    subtitle.append("🧠 LOSMANCHOS", style="bold bright_cyan")
    subtitle.append("  ·  ", style="dim")
    subtitle.append("Termux Otonom Ajan", style="italic bright_white")
    subtitle.append("  ·  ", style="dim")
    subtitle.append("v2.0", style="dim")
    console.print(Align.center(subtitle))
    console.print()


# ═══════════════════════════════════════════════════════════
# STATUS BAR — Oturum, token, model, adım
# ═══════════════════════════════════════════════════════════
def status_bar(session_id: str = "", tokens: int = 0,
               steps: int = 0, model: str = "chat",
               online: bool = True):
    sid = session_id[:8] if session_id else "—"
    net = "ON" if online else "OFF"
    model_short = "reasoner" if "reasoner" in model else "chat"
    line = f"🔑 {sid}  |  {net}  |  {model_short}  |  {tokens} tok  |  {steps} adim"
    console.print(f"[dim]{line}[/]")
    console.print()


def success(text: str):
    console.print(f"  [bold green]✅ {text}[/]")


def error(text: str):
    console.print(f"  [bold red]❌ {text}[/]")


def warn(text: str):
    console.print(f"  [bold yellow]⚠  {text}[/]")


# ═══════════════════════════════════════════════════════════
# PLAN — Görev planı
# ═══════════════════════════════════════════════════════════
def plan(steps: list, current: int = 0):
    if not steps:
        return
    console.print()
    table = Table(
        title="[bold cyan]📋 Plan[/]",
        title_justify="left",
        box=box.ROUNDED,
        border_style="cyan",
        show_header=False,
        padding=(0, 1),
    )
    table.add_column(justify="right", width=3)
    table.add_column()
    for i, s in enumerate(steps, 1):
        if i < current:
            style = "dim green"
            icon = "✅"
        elif i == current:
            style = "bold bright_cyan"
            icon = "▶"
        else:
            style = "dim"
            icon = "○"
        table.add_row(f"[{style}]{icon} {i}[/]", f"[{style}]{s[:70]}[/]")
    console.print(table)


# ═══════════════════════════════════════════════════════════
# ADIM — İlerleme
# ═══════════════════════════════════════════════════════════
def step(n: int, total: int, label: str = ""):
    bar = "▰" * n + "▱" * (total - n)
    console.print()
    console.print(Rule(
        f"[bold bright_cyan]▸ Adım {n}/{total}[/] [dim]{label}[/]",
        style="bright_black",
    ))


# ═══════════════════════════════════════════════════════════
# RAPOR — Görev sonucu
# ═══════════════════════════════════════════════════════════
def report(text: str):
    if not text.strip():
        return
    console.print()
    console.print(Panel(
        Text(text, style="bright_white"),
        title="[bold green]📊 Rapor[/]",
        title_align="left",
        border_style="green",
        box=box.DOUBLE,
        padding=(0, 1),
    ))


# ═══════════════════════════════════════════════════════════
# MENÜ — Alt komut satırı
# ═══════════════════════════════════════════════════════════
def menu():
    """Ana ekranda sadece kısa ipucu göster."""
    console.print()
    hint = Text()
    hint.append("💡 ", style="dim")
    hint.append("Bir şey yaz", style="bright_cyan")
    hint.append(" veya ", style="dim")
    hint.append("/help", style="bright_cyan")
    hint.append(" ile komutları gör", style="dim")
    console.print(Align.center(hint))
    console.print()


def set_theme(name: str) -> bool:
    if name not in THEMES:
        return False
    # Gelecekte tüm renkleri tema bazlı yap
    return True


# ═══════════════════════════════════════════════════════════
# KOMUT GEÇMİŞİ TABLOSU
# ═══════════════════════════════════════════════════════════
def command_history(history: list):
    if not history:
        console.print("[dim]Geçmiş boş[/]")
        return
    table = Table(
        title="[bold cyan]📜 Komut Geçmişi[/]",
        box=box.ROUNDED,
        border_style="cyan",
    )
    table.add_column("#", style="dim", width=3)
    table.add_column("Komut", style="bright_white")
    table.add_column("Durum", style="green", width=8)
    for i, item in enumerate(history[-15:], 1):
        cmd = item.get("cmd", "?")[:60]
        ok = item.get("ok", True)
        table.add_row(
            str(i),
            cmd,
            "[green]✅[/]" if ok else "[red]❌[/]",
        )
    console.print(table)


# ═══════════════════════════════════════════════════════════
# DOSYA LİSTESİ TABLOSU
# ═══════════════════════════════════════════════════════════
def file_list(files: list):
    if not files:
        console.print("[dim]Dosya yok[/]")
        return
    table = Table(
        title="[bold cyan]📁 Dosyalar[/]",
        box=box.ROUNDED,
        border_style="cyan",
    )
    table.add_column("Ad", style="bright_white")
    table.add_column("Boyut", style="yellow", justify="right")
    table.add_column("Tarih", style="dim")
    for f in files[:20]:
        table.add_row(
            f.get("name", "?"),
            f"{f.get('size', 0):,} B",
            f.get("date", "—"),
        )
    console.print(table)


# ═══════════════════════════════════════════════════════════
# YEDEK LİSTESİ TABLOSU
# ═══════════════════════════════════════════════════════════
def backup_list(backups: list):
    if not backups:
        console.print("[dim]Yedek yok[/]")
        return
    table = Table(
        title="[bold cyan]💾 Yedekler[/]",
        box=box.ROUNDED,
        border_style="cyan",
    )
    table.add_column("#", style="dim", width=3)
    table.add_column("Dosya", style="bright_white")
    table.add_column("Tarih", style="dim")
    for i, b in enumerate(backups[:10], 1):
        table.add_row(str(i), b.get("name", "?"), b.get("date", "—"))
    console.print(table)


def info(text: str):
    console.print(f"  [dim]ℹ  {text}[/]")


def user_msg(text: str):
    console.print()
    console.print(Panel(
        Text(text, style="bright_white"),
        title="[bold blue]👤 Sen[/]",
        title_align="left",
        border_style="blue",
        box=box.ROUNDED,
        padding=(0, 1),
    ))


def ai_text(text: str):
    if not text.strip():
        return
    console.print()
    console.print(Panel(
        Markdown(text),
        title="[bold green]🤖 Los[/]",
        title_align="left",
        border_style="green",
        box=box.ROUNDED,
        padding=(0, 1),
    ))


def output(text: str, ok: bool = True):
    if not text.strip():
        return
    style = "bright_white" if ok else "red"
    icon = "📤" if ok else "❌"
    console.print(Panel(
        Text(text, style=style),
        title=f"[bold {'green' if ok else 'red'}]{icon} {'Çıktı' if ok else 'Hata'}[/]",
        title_align="left",
        border_style="green" if ok else "red",
        box=box.ROUNDED,
        padding=(0, 1),
    ))


def command(text: str):
    console.print()
    console.print(Panel(
        Syntax(text, "bash", theme="monokai", line_numbers=False),
        title="[bold yellow]⚡ Komut[/]",
        title_align="left",
        border_style="yellow",
        box=box.ROUNDED,
        padding=(0, 1),
    ))


def report_box(text: str):
    """Raporu renkli, çerçeveli bir kutu içinde göster."""
    if not text.strip():
        return
    
    # Rapor içeriğini renklendirmek için basit işaretlemeler
    styled_text = text
    styled_text = styled_text.replace("ZAFİYET BULUNDU", "[bold red]ZAFİYET BULUNDU[/]")
    styled_text = styled_text.replace("Açık bulunamadı", "[bold green]Açık bulunamadı[/]")
    styled_text = styled_text.replace("Reflected XSS", "[bold yellow]Reflected XSS[/]")
    styled_text = styled_text.replace("SQL Injection", "[bold yellow]SQL Injection[/]")
    styled_text = styled_text.replace("Çözüm Önerileri", "[bold cyan]Çözüm Önerileri[/]")
    styled_text = styled_text.replace("Etkisi", "[bold magenta]Etkisi[/]")
    styled_text = styled_text.replace("Kök Neden", "[bold magenta]Kök Neden[/]")

    console.print()
    console.print(Panel(
        Text.from_markup(styled_text),
        title="[bold bright_white on blue] 📊 GÜVENLİK RAPORU [/]",
        title_align="center",
        border_style="bright_green",
        box=box.DOUBLE,
        padding=(1, 2),
    ))
    console.print()

