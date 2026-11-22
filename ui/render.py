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
_NIGHT_PALETTE = ["#0b1d3a", "#14315c", "#1c4e80", "#2e6f95", "#d9a441", "#f4c430"]


NIGHT_DEEP = _NIGHT_PALETTE[0]
NIGHT_MID = _NIGHT_PALETTE[3]
NIGHT_GOLD = _NIGHT_PALETTE[4]
NIGHT_BRIGHT = _NIGHT_PALETTE[5]


def _lerp_hex(c1: str, c2: str, t: float) -> str:
    a = tuple(int(c1[i:i+2], 16) for i in (1, 3, 5))
    b = tuple(int(c2[i:i+2], 16) for i in (1, 3, 5))
    m = tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3))
    return f"#{m[0]:02x}{m[1]:02x}{m[2]:02x}"


def _night_color(ratio: float) -> str:
    n = len(_NIGHT_PALETTE) - 1
    pos = ratio * n
    i = min(int(pos), n - 1)
    return _lerp_hex(_NIGHT_PALETTE[i], _NIGHT_PALETTE[i + 1], pos - i)


def _star_line(width: int = 44) -> Text:
    import random
    chars = ["✦", "⋆", "·", "✧"]
    t = Text()
    for i in range(width):
        c = random.choice(chars) if random.random() < 0.3 else " "
        if c != " ":
            col = _night_color(i / max(1, width - 1))
            t.append(c, style=f"bold {col}")
        else:
            t.append(" ")
    return t


def banner(session_id: str = "", work_dir: str = "", model: str = "",
           memory_count: int = 0, token_budget: int = 0):
    """Termux uyumlu, 'Yildizli Gece' paletli banner. ~50 karakter genislik varsayar."""
    console.print()
    console.print(Align.center(_star_line()))

    logo_lines = [
        "██╗     ██████╗ ███████╗",
        "██║    ██╔═══██╗██╔════╝",
        "██║    ██║   ██║███████╗",
        "██║    ██║   ██║╚════██║",
        "███████╗╚██████╔╝███████║",
        "╚══════╝ ╚═════╝ ╚══════╝",
    ]
    n = len(logo_lines) - 1
    art = Text()
    for i, line in enumerate(logo_lines):
        col = _night_color(i / n if n else 0)
        art.append("  " + line + "\n", style=f"bold {col}")
    console.print(Align.center(art))
    console.print(Align.center(_star_line()))
    console.print()

    # Alt baslik (kisa, tek satir)
    t = Text()
    t.append("✦ ", style=f"bold {_NIGHT_PALETTE[-1]}")
    t.append("LOSMANCHOS", style=f"bold {_NIGHT_PALETTE[-1]}")
    t.append("  ·  ", style="dim")
    t.append("Termux Otonom Ajan", style=f"italic {_NIGHT_PALETTE[2]}")
    console.print(Align.center(t))

    # 3) Bilgi panosu (oturum · bütçe · dizin tek bordürlü panoda)
    sid = (session_id[:8] if session_id else "yeni")
    wd = work_dir or "—"
    if len(wd) > 32:
        wd = "…" + wd[-31:]     # 📁 ile aynı satıra sığsın (pano içi ~40 hücre)
    info = Text()
    info.append("🔑 ", style="dim"); info.append(sid, style="bright_white")
    if token_budget > 0:
        info.append("   ⚡ ", style="dim"); info.append(f"{token_budget}", style="bright_white")
    info.append("\n📁 ", style="dim"); info.append(wd, style="bright_white")
    console.print(Align.center(Panel(
        info, box=box.ROUNDED, border_style=f"dim {_NIGHT_PALETTE[2]}",
        padding=(0, 2), width=46,
    )))
    console.print()


def banner_compact(session_id: str = ""):
    """Cok kisa banner (yeniden baslatmalarda)."""
    t = Text()
    t.append("  ✦ ", style=f"bold {NIGHT_GOLD}")
    t.append("LOSMANCHOS", style="bold bright_white")
    t.append("  ·  ", style="dim")
    sid = (session_id[:8] if session_id else "")
    if sid:
        t.append(f"oturum {sid}", style="dim")
    console.print(t)


def status_bar(session_id: str = "", tokens: int = 0,
               steps: int = 0, model: str = "chat",
               online: bool = True):
    sid = session_id[:8] if session_id else "—"
    net = "ON" if online else "OFF"
    model_short = "reasoner" if "reasoner" in model else "chat"
    line = f"🔑 {sid}  |  {net}  |  {model_short}  |  {tokens} tok  |  {steps} adim"
    console.print(f"[dim]{line}[/]")
    console.print()


def done_divider(ok: bool = True, elapsed: float = None, note: str = ""):
    """İşlem bitti göstergesi: net bir çizgi + durum. Kullanıcı bitişi anlasın."""
    import shutil
    w = min(shutil.get_terminal_size((50, 20)).columns, 50)
    icon = "✓" if ok else "✗"
    col = NIGHT_GOLD if ok else "red"
    label = "İŞLEM BİTTİ" if ok else "İŞLEM DURDU"
    extra = (f"  ·  {elapsed:.1f}s" if elapsed else "") + (f"  ·  {note}" if note else "")
    console.print()
    console.print(Text("─" * w, style=f"dim {NIGHT_MID}"))
    console.print(Text(f"{icon} {label}{extra}", style=f"bold {col}"))
    console.print(Text("─" * w, style=f"dim {NIGHT_MID}"))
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
        title=f"[bold {NIGHT_GOLD}]📋 Plan[/]",
        title_justify="left",
        box=box.ROUNDED,
        border_style=NIGHT_MID,
        show_header=False,
        padding=(0, 1),
    )
    table.add_column(justify="right", width=5, no_wrap=True)
    table.add_column()
    for i, s in enumerate(steps, 1):
        if i < current:
            style = "dim green"
            icon = "✅"
        elif i == current:
            style = f"bold {NIGHT_GOLD}"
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
        f"[bold {NIGHT_GOLD}]▸ Adım {n}/{total}[/] [dim]{label}[/]",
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
        box=box.ROUNDED,
        padding=(0, 1),
    ))


# ═══════════════════════════════════════════════════════════
# MENÜ — Alt komut satırı
# ═══════════════════════════════════════════════════════════
def capabilities_panel():
    """Ajanın ne yapabildiğini gösteren temiz, bordürlü pano (başlangıç + /help)."""
    rows = [
        ("🛡️", "Bug bounty", "pasif recon + aktif tarama"),
        ("📁", "Dosya & sistem", "dosya, komut, Termux ayarı"),
        ("🎨", "Arayüz", "renk/tema değiştir (kalıcı)"),
        ("🧬", "Evrim", "kodunu güvenle geliştirir"),
        ("🧠", "Öğrenme", "bulgu & stratejiyi hatırlar"),
        ("🔒", "Güvenlik", "yıkıcı komutlar engelli"),
    ]
    t = Table(box=box.SIMPLE, show_header=False, pad_edge=False, padding=(0, 1))
    t.add_column(justify="center", width=3)
    t.add_column(style=f"bold {NIGHT_GOLD}", no_wrap=True)
    t.add_column(style="bright_white")
    for icon, name, desc in rows:
        t.add_row(icon, name, desc)
    tip = Text()
    tip.append("💡 ", style="dim")
    tip.append("Doğal dilde yaz", style=f"bold {NIGHT_GOLD}")
    tip.append("  ·  ", style="dim")
    tip.append("!", style="bold bright_white")
    tip.append(" ile ham geç", style="dim")
    tip.append("  ·  ", style="dim")
    tip.append("/help", style="bold bright_white")
    tip.append(" komutlar", style="dim")
    tip.append("  ·  ", style="dim")
    tip.append("/hakkinda", style="bold bright_white")
    tip.append(" bu nedir?", style="dim")
    console.print(Panel(
        Group(t, Text(), tip),
        title=f"[bold {NIGHT_GOLD}]NELER YAPABİLİRİM[/]",
        border_style=NIGHT_MID, box=box.ROUNDED, padding=(1, 2),
    ))


def menu():
    """Ana ekranda yetenekler panosunu göster."""
    console.print()
    try:
        capabilities_panel()
    except Exception:
        # Güvenli yedek: panoda hata olursa eski tek satırlık ipucu
        hint = Text()
        hint.append("💡 ", style="dim")
        hint.append("Bir şey yaz", style=f"bold {NIGHT_GOLD}")
        hint.append(" veya ", style="dim")
        hint.append("/help", style=f"bold {NIGHT_GOLD}")
        hint.append(" ile komutları gör", style="dim")
        console.print(Align.center(hint))
    console.print()


THEMES = {
    "dark": {"primary": "bright_cyan", "accent": "bright_magenta"},
    "mono": {"primary": "white", "accent": "bright_white"},
}
_current_theme = "dark"


def set_theme(name: str) -> bool:
    global _current_theme
    if name not in THEMES:
        return False
    _current_theme = name
    return True


def current_theme() -> dict:
    return THEMES[_current_theme]


# ═══════════════════════════════════════════════════════════
# KOMUT GEÇMİŞİ TABLOSU
# ═══════════════════════════════════════════════════════════
def command_history(history: list):
    if not history:
        console.print("[dim]Geçmiş boş[/]")
        return
    table = Table(
        title=f"[bold {NIGHT_MID}]📜 Komut Geçmişi[/]",
        box=box.ROUNDED,
        border_style=NIGHT_MID,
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
        title=f"[bold {NIGHT_MID}]📁 Dosyalar[/]",
        box=box.ROUNDED,
        border_style=NIGHT_MID,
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
        title=f"[bold {NIGHT_MID}]💾 Yedekler[/]",
        box=box.ROUNDED,
        border_style=NIGHT_MID,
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
        title=f"[bold {NIGHT_MID}]👤 Sen[/]",
        title_align="left",
        border_style=NIGHT_MID,
        box=box.ROUNDED,
        padding=(0, 1),
    ))


def ai_text(text: str):
    if not text.strip():
        return
    console.print()
    console.print(Panel(
        Markdown(text),
        title=f"[bold {NIGHT_GOLD}]🤖 Los[/]",
        title_align="left",
        border_style=NIGHT_GOLD,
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
        title=f"[bold {NIGHT_GOLD}]⚡ Komut[/]",
        title_align="left",
        border_style=NIGHT_GOLD,
        box=box.ROUNDED,
        padding=(0, 1),
    ))


def report_box(text: str, title: str = "📊 GÜVENLİK RAPORU", bg: str = "on grey11"):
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

    import re as _re
    _SEV_STYLE = {"critical": "bold bright_red", "high": "bold red",
                  "medium": "bold yellow", "low": "bold blue", "info": "dim"}
    def _sev_sub(m):
        from rich.markup import escape as _esc
        sev = m.group(1)
        style = _SEV_STYLE.get(sev, "white")
        return f"[{style}]{_esc(m.group(0))}[/]"
    styled_text = _re.sub(r"\[(critical|high|medium|low|info)\|%\d+\]", _sev_sub, styled_text)
    styled_text = styled_text.replace(" OLASI", " [bold yellow]OLASI[/]")

    console.print()
    # LLM metnindeki { } karakterleri rich format specifier sanilmasin
    safe_text = styled_text.replace("{", "{{").replace("}", "}}")
    console.print(Panel(
        Text.from_markup(safe_text),
        title=f"[bold bright_white on {NIGHT_DEEP}] {title} [/]",
        title_align="center",
        border_style=NIGHT_GOLD,
        box=box.ROUNDED,
        padding=(1, 2),
        style=bg,
    ))
    console.print()

