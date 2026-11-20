#!/usr/bin/env python3
import sys
import argparse
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from config import CONFIG
from agent.client import DeepSeekClient, DeepSeekError
from agent.loop import AgentLoop
from agent import memory as mem_mod
from ui import render
from ui.split import get_split


def setup_logging():
    logging.basicConfig(
        filename=str(CONFIG.log_dir / "losmanchos.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def cmd_paste() -> str:
    import subprocess
    try:
        r = subprocess.run(["termux-clipboard-get"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip()
    except Exception:
        return ""


def read_multiline() -> str:
    render.info("Çok satırlı mod — bitirmek için tek satır ']]]' yaz:")
    lines = []
    while True:
        try:
            line = input()
        except EOFError:
            break
        if line.strip() == "]]]":
            break
        lines.append(line)
    return "\n".join(lines)


def handle_command(cmd: str, client, loop, agent_state, split):
    parts = cmd.strip().split(None, 1)
    name = parts[0]
    arg = parts[1] if len(parts) > 1 else ""

    if name in ("/exit", "/quit", "/q"):
        render.info("Görüşürüz!")
        sys.exit(0)
    if name == "/new":
        if client.session_file.exists():
            client.session_file.unlink()
        client.session_id = None
        client.create_session()
        agent_state["tokens"] = 0
        agent_state["steps"] = 0
        split.success(f"Yeni oturum: {client.session_id[:8]}")
        return True
    if name == "/status":
        render.status_bar(client.session_id or "", agent_state["tokens"], agent_state["steps"])
        return True
    if name == "/tokens":
        split.status(f"Toplam token: ~{agent_state['tokens']}")
        return True
    if name == "/files":
        import subprocess
        split.status(f"Dizin: {CONFIG.work_dir}")
        subprocess.run(["ls", "-lah", str(CONFIG.work_dir)])
        return True
    if name == "/memory":
        m = mem_mod.Memory()
        split.status("Bellek:")
        print(m.summary() or "  (boş)")
        return True
    if name == "/hatirla":
        if arg:
            mem_mod.Memory().add_fact(arg)
            split.success(f"Kaydedildi: {arg}")
        return True
    if name == "/log":
        log_file = CONFIG.log_dir / "losmanchos.log"
        if log_file.exists():
            import subprocess
            subprocess.run(["tail", "-n", "20", str(log_file)])
        return True
    if name == "/clear":
        import os
        os.system("clear")
        render.banner()
        render.menu()
        return True
    if name == "/undo":
        from tools import backup
        split.status(backup.restore_latest())
        return True
    if name == "/model":
        if arg in ("chat", "reasoner"):
            CONFIG.model = f"deepseek-{arg}"
            split.success(f"Model: {CONFIG.model}")
        else:
            split.status(f"Aktif: {CONFIG.model}  (chat|reasoner)")
        return True
    if name == "/help":
        from rich.table import Table
        from rich import box
        render.console.print()
        grid = Table.grid(padding=(0, 2))
        grid.add_column(style="bright_cyan", no_wrap=True)
        grid.add_column(style="dim", no_wrap=True)
        grid.add_column(style="bright_cyan", no_wrap=True)
        grid.add_column(style="dim", no_wrap=True)
        cmds = [
            ("/exit", "çıkış"), ("/new", "yeni oturum"),
            ("/status", "durum"), ("/files", "dosyalar"),
            ("/log", "loglar"), ("/memory", "bellek"),
            ("/tokens", "token"), ("/clear", "temizle"),
            ("/undo", "geri al"), ("/paste", "panodan"),
            ("/hatirla", "hatırla"), ("/model", "model"),
        ]
        per = (len(cmds) + 1) // 2
        for i in range(per):
            row = []
            for c in range(2):
                idx = c * per + i
                if idx < len(cmds):
                    row.extend([cmds[idx][0], cmds[idx][1]])
                else:
                    row.extend(["", ""])
            grid.add_row(*row)
        render.console.print(grid)
        render.console.print()
        return True
    return False


def main():
    import argparse
    ap = argparse.ArgumentParser(add_help=False)
    ap.add_argument('-c', '--command', type=str, default=None)
    ap.add_argument('-h', '--help', action='store_true')
    args, _ = ap.parse_known_args()

    if args.help:
        print('Kullanim: python losmanchos.py [-c gorev]')
        print('  -c, --command : Tek seferlik gorev calistir ve cik')
        print('  (argumansiz)  : Interaktif mod')
        return

    setup_logging()

    if not CONFIG.token_file.exists():
        render.error(f"Token yok: {CONFIG.token_file}")
        sys.exit(1)

    try:
        client = DeepSeekClient()
    except DeepSeekError as e:
        render.error(str(e))
        sys.exit(1)

    if not client.session_id:
        try:
            client.create_session()
        except Exception as e:
            render.error(f"Oturum açılamadı: {e}")
            sys.exit(1)

    split = get_split()
    loop = AgentLoop(
        client,
        on_token=lambda t: None,
        on_info=lambda t: split.status(t),
        on_command=lambda c: split.cmd(c),
        on_output=lambda o, ok: split.output(o, ok),
    )

    agent_state = {"tokens": 0, "steps": 0}

    render.banner()
    render.status_bar(client.session_id, 0, 0)
    render.menu()

    if args.command:
        split.user(args.command)
        print()
        try:
            result = loop.run(args.command)
            if result:
                print(f'  i  {result[:500]}')
        except Exception as e:
            render.error(f'Hata: {e}')
        return

    while True:
        try:
            prompt = "👤 Sen ▸ " if not CONFIG.quiet_mode else "▸ "
            line = input(prompt)
        except (EOFError, KeyboardInterrupt):
            print()
            render.info("Görüşürüz!")
            break

        if not line.strip():
            continue

        if line.strip() == "[[[":
            line = read_multiline()
            if not line.strip():
                continue

        if line.startswith("/"):
            # Once dosya yolu mu kontrol et (orn: /sdcard/Download ...)
            import os as _os
            _first = line.split()[0] if line.split() else ""
            _is_path = (
                _first.startswith("/") and (
                    _os.path.exists(_first) or
                    any(x in _first.lower() for x in [
                        ".apk", ".zip", ".py", ".sh", ".txt", ".json",
                        "download", "sdcard", "storage", "los_work",
                        "losmanchos_work", "dcim", "pictures"
                    ])
                )
            )
            if not _is_path:
                # Slash komutu (/help, /exit, /new ...)
                try:
                    if handle_command(line, client, loop, agent_state, split):
                        continue
                except SystemExit:
                    raise
                except Exception as e:
                    split.error(f"Komut hatası: {e}")
                    continue
                split.error(f"Bilinmeyen komut: {line}")
                continue
            # else: dosya yolu -> normal gorev olarak devam et

        if line.strip().lower() == "/paste":
            pasted = cmd_paste()
            if pasted:
                line = pasted
                split.status(f"📋 Panodan {len(pasted)} karakter alındı")
            else:
                split.warn("Pano boş veya termux-api yok")
                continue

        split.user(line)
        print()

        try:
            result = loop.run(line)
            agent_state["tokens"] = loop.memory.data.get("_tokens", agent_state["tokens"])
            
            # Sadece normal görev sonuçları için düz metin bas
            # Raporlar zaten loop.py içinde renkli kutuda gösterildi.
            # loop.py zaten on_info ile basiyor; sadece uzun raporlari ekrana ver
            if result and len(result) > 200:
                if not any(x in result[:100] for x in ["# Güvenlik Test Sonuçları", "📊 GÜVENLİK RAPORU", "## 1. SQL Injection"]):
                    print(f"  ℹ  {result[:500]}...")
        except DeepSeekError as e:
            render.error(f"API hatası: {e}")
        except KeyboardInterrupt:
            loop.stop_requested = True
            render.warn("Durduruldu")
        except Exception as e:
            render.error(f"Beklenmeyen hata: {e}")
            logging.exception("main loop")


if __name__ == "__main__":
    main()
