#!/usr/bin/env python3
import sys
import logging

# Ok tuşları düzgün çalışsın
try:
    import readline
except ImportError:
    pass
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


def handle_command(cmd: str, client, loop, agent_state):
    parts = cmd.strip().split(None, 1)
    name = parts[0]
    arg = parts[1] if len(parts) > 1 else ""

    if name in ("/exit", "/quit", "/q"):
        render.info("Görüşürüz!")
        sys.exit(0)
    if name == "/new":
        # Eski oturumu sil
        if client.session_file.exists():
            client.session_file.unlink()
        
        # Yeni oturum aç
        client.session_id = None
        client.create_session()
        
        agent_state["tokens"] = 0
        agent_state["steps"] = 0
        render.success(f"Yeni oturum: {client.session_id[:8]}")
        return True
    if name == "/status":
        render.status(client.session_id or "", agent_state["tokens"], agent_state["steps"])
        return True
    if name == "/tokens":
        render.info(f"Toplam token: ~{agent_state['tokens']}")
        return True
    if name == "/files":
        render.info(f"Dizin: {CONFIG.work_dir}")
        import subprocess
        subprocess.run(["ls", "-lah", str(CONFIG.work_dir)])
        return True
    if name == "/memory":
        m = mem_mod.Memory()
        render.info("Bellek:")
        print(m.summary() or "  (boş)")
        return True
    if name == "/hatirla":
        if arg:
            mem_mod.Memory().add_fact(arg)
            render.success(f"Kaydedildi: {arg}")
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
        render.info(backup.restore_latest())
        return True
    if name == "/token":
        import httpx
        tok = client.token
        render.info(f"Token: {tok[:20]}...{tok[-10:]}")
        try:
            r = httpx.get(
                f"{CONFIG.api_base}/users/current",
                headers=client.headers, timeout=10,
            )
            if r.status_code == 200 and r.json().get("code") == 0:
                render.success("Geçerli")
            else:
                render.error(f"Geçersiz: HTTP {r.status_code}")
                render.info("Yeni token: /sdcard/Download/deepseek_token.txt")
        except Exception as e:
            render.error(f"Kontrol hatası: {e}")
        return True
    if name == "/ozet":
        # LLM ile oturumu özetle
        try:
            hist = agent_state.get("history", [])
            if not hist:
                render.info("Özetlenecek geçmiş yok")
                return True
            summary = "\n".join(hist[-20:])
            chunks = []
            for chunk in client.complete(
                f"Bu oturumu 3-5 madde ile özetle:\n\n{summary[:4000]}",
                task_type="chat"
            ):
                chunks.append(chunk)
            render.info("".join(chunks))
        except Exception as e:
            render.error(f"Özet hatası: {e}")
        return True
    if name == "/stats":
        import json
        stats_file = CONFIG.state_dir / "stats.json"
        st = {"messages": 0, "tasks": 0, "tokens": 0}
        if stats_file.exists():
            try: st = json.loads(stats_file.read_text())
            except: pass
        render.info(f"Mesaj: {st.get('messages',0)} | Görev: {st.get('tasks',0)} | Token: {st.get('tokens',0)}")
        return True
    if name == "/debug":
        CONFIG.quiet_mode = not CONFIG.quiet_mode
        render.info(f"Debug: {'ON' if CONFIG.quiet_mode else 'OFF'}")
        return True
    if name == "/sessiz":
        CONFIG.quiet_mode = not CONFIG.quiet_mode
        render.info(f"Sessiz mod: {'ON' if CONFIG.quiet_mode else 'OFF'}")
        return True
    if name == "/sablonlar":
        from agent.templates import get_templates
        t = get_templates()
        if not t.data:
            render.info("Şablon yok")
        else:
            for x in t.data[-5:]:
                render.info(f"  • {x.get('name','?')} (kullanım: {x.get('uses',1)})")
        return True
    if name == "/gecmis":
        hist = agent_state.get("history", [])
        for h in hist[-10:]:
            render.info(f"  {h}")
        return True
    if name == "/timeline":
        from agent.timeline import get_timeline
        render.info(get_timeline().show(20))
        return True
    if name == "/stats":
        from tools.stats import get_stats
        s = get_stats().summary()
        console_print = render.console.print
        console_print(f"[bold cyan]📊 İstatistikler[/]")
        console_print(f"  Mesaj: {s['messages']} | Görev: {s['tasks']} (✅{s['completed']} ❌{s['failed']})")
        console_print(f"  Token: {s['tokens']} | Komut: {s['commands']} | Hata: {s['errors']}")
        console_print(f"  Başarı: %{s['success_rate']} | Süre: {s['uptime_sec']//60}dk")
        if s['top_commands']:
            console_print("  En çok: " + ", ".join(f"{c}({n})" for c, n in s['top_commands']))
        return True
    if name == "/tekrarla":
        from agent.replay import get_replay
        r = get_replay()
        if not arg:
            for x in r.list()[-10:]:
                render.info(f"  [{x['id']}] {x['date']}  {x['task'][:60]}")
        else:
            try:
                idx = int(arg)
                entry = r.get(idx)
                if entry:
                    render.info(f"Tekrarlanıyor: {entry['task']}")
                    agent_state["history"].append(f"[replay] {entry['task']}")
                    # İlk komutu çalıştır
                    if entry.get("commands"):
                        for c in entry["commands"][:3]:
                            render.command(c)
                else:
                    render.error(f"ID yok: {idx}")
            except ValueError:
                render.error("Kullanım: /tekrarla <id>")
        return True
    if name == "/tools":
        from tools.registry import get_registry
        reg = get_registry()
        tools = reg.list_tools()
        if not tools:
            render.info("Araç yok. tools/ altına .py koy.")
        else:
            for t in tools[:20]:
                render.info(f"  • {t['name']} — {t['doc'][:60]}")
        return True
    if name == "/plugins":
        from agent.plugins import get_commands
        cmds = get_commands()
        if not cmds:
            render.info("Plugin yok. plugins/ altına .py koy.")
        else:
            for c in cmds:
                render.info(f"  • {c}")
        return True
    if name == "/bildirim":
        from tools.notify import notify
        result = notify("Losmanchos", "Test bildirimi")
        render.info(result)
        return True
    if name == "/apk":
        from tools.apk_tools import check_tools, decompile, build, zipalign, sign, verify
        parts = arg.split(None, 1)
        if not parts:
            tools = check_tools()
            render.info("APK araçları:")
            for t, ok in tools.items():
                render.info(f"  {'OK' if ok else 'X'} {t}")
            return True
        sub = parts[0]
        rest = parts[1] if len(parts) > 1 else ""
        if sub == "d" and rest:
            render.info(decompile(rest))
        elif sub == "b" and rest:
            render.info(build(rest))
        elif sub == "zipalign" and rest:
            render.info(zipalign(rest))
        elif sub == "verify" and rest:
            render.info(verify(rest))
        else:
            render.info("Kullanım: /apk [d|b|zipalign|verify] <dosya>")
        return True
    if name == "/debug":
        CONFIG.quiet_mode = not CONFIG.quiet_mode
        render.info(f"Debug: {'ON' if CONFIG.quiet_mode else 'OFF'}")
        return True
    if name == "/logrotate":
        from tools.logs import rotate_if_needed
        r = rotate_if_needed()
        render.info(f"Log rotation: {'yapıldı' if r else 'gerek yok'}")
        return True
    if name == "/file":
        from tools.file_ref import read_file
        if not arg:
            render.info("Kullanım: /file <yol>")
        else:
            render.info(read_file(arg))
        return True
    if name == "/dep":
        from tools.depgraph import affected_by, file_refs
        if not arg:
            render.info("Kullanım: /dep <dosya>")
        else:
            parts = arg.split(None, 1)
            if len(parts) > 1 and parts[0] == "refs":
                render.info(file_refs(parts[1]))
            else:
                render.info(affected_by(parts[0]))
        return True
    if name == "/trace":
        from tools.traceback import get_trace
        render.info(get_trace().show(10))
        return True
    if name == "/paralel":
        from agent.async_exec import run_parallel
        if not arg:
            render.info("Kullanım: /paralel cmd1 | cmd2 | cmd3")
        else:
            cmds = [c.strip() for c in arg.split("|") if c.strip()]
            results = run_parallel(cmds)
            for r in results:
                render.info(f"{'OK' if r['ok'] else 'X'} {r['command'][:60]}")
        return True
    if name == "/model":
        if arg in ("chat", "reasoner"):
            CONFIG.model = f"deepseek-{arg}"
            render.success(f"Model: {CONFIG.model}")
        else:
            render.info(f"Aktif: {CONFIG.model}  (chat|reasoner)")
        return True
    if name == "/self":
        from agent.self_model import get_self_model
        from agent.code_memory import get_code_memory
        parts = arg.split(None, 1)
        sub = parts[0] if parts else ""
        rest = parts[1] if len(parts) > 1 else ""

        if sub == "tree" or sub == "":
            files = get_self_model().scan()
            render.console.print(f"[bold cyan]🧬 Kod Tabanı ({len(files)} dosya)[/]")
            for f in sorted(files.values(), key=lambda x: x["path"]):
                prot = " 🔒" if f["protected"] else ""
                render.console.print(f"  [cyan]{f['path']}[/]{prot}  [dim]({f['lines']} satır)[/]")
            return True

        if sub == "read" and rest:
            render.console.print(get_self_model().describe_file(rest))
            return True

        if sub == "find" and rest:
            render.console.print(get_self_model().find_symbol(rest))
            return True

        if sub == "test":
            from agent.self_test import full_test, format_result
            r = full_test()
            render.console.print(format_result(r))
            return True

        if sub == "memory":
            render.console.print(get_code_memory().summary(20) or "(boş)")
            return True

        if sub == "patches":
            for p in get_code_memory().data["patches"][-10:]:
                render.console.print(f"  • {p['file']} — {p['reason'][:60]}")
            return True

        if sub == "enable":
            CONFIG.evolution_enabled = True
            CONFIG.evolution_require_approval = True
            render.success("Evrim: ON (onay gerekli)")
            return True

        if sub == "yolo":
            CONFIG.evolution_enabled = True
            CONFIG.evolution_require_approval = False
            render.warn("⚠ YOLO MOD: Onay sorulmayacak! (rollback hâlâ var)")
            return True

        if sub == "off":
            CONFIG.evolution_enabled = False
            render.info("Evrim: OFF")
            return True

        render.info("/self [tree|read|find|test|memory|patches|enable|yolo|off]")
        return True
    if name == "/help":
        render.menu()
        return True
    return False


def main():
    # Self-evolution onay callback
    try:
        from agent.evolution_gate import set_approval_callback

        def _approval_cb(file, action, diff, reason):
            render.console.print(f"\n[bold yellow]🧬 KENDİ KODUNU DEĞİŞTİRMEK İSTİYOR[/]")
            render.console.print(f"  Dosya: [cyan]{file}[/]")
            render.console.print(f"  Eylem: [yellow]{action}[/]")
            if reason:
                render.console.print(f"  Sebep: {reason[:200]}")
            render.console.print(f"\n[dim]{diff[:1500]}[/]\n")
            try:
                ans = input("Onaylıyor musun? [e/H] ▸ ").strip().lower()
                return ans in ("e", "evet", "y", "yes")
            except (EOFError, KeyboardInterrupt):
                return False

        set_approval_callback(_approval_cb)
    except Exception:
        pass

    setup_logging()

    if not CONFIG.token_file.exists():
        render.error(f"Token yok: {CONFIG.token_file}")
        render.info("echo 'TOKEN' > state/token && chmod 600 state/token")
        sys.exit(1)

    try:
        client = DeepSeekClient()
    except DeepSeekError as e:
        render.error(str(e))
        sys.exit(1)

    # Token geçerlilik kontrolü
    render.info("🔍 Token kontrol ediliyor...")
    try:
        import httpx
        r = httpx.get(
            f"{CONFIG.api_base}/users/current",
            headers=client.headers, timeout=10,
        )
        if r.status_code == 200:
            data = r.json()
            if data.get("code") == 0:
                render.success("Token geçerli")
            else:
                render.error(f"Token geçersiz: {data.get('msg', data)}")
                sys.exit(1)
        elif r.status_code == 401:
            render.error("Token süresi dolmuş — yeni token gerekli")
            render.info("Token: /sdcard/Download/deepseek_token.txt")
            sys.exit(1)
        else:
            render.warn(f"Token kontrolü: HTTP {r.status_code} (devam ediliyor)")
    except Exception as e:
        render.warn(f"Token kontrol edilemedi: {e}")

    if not client.session_id:
        try:
            client.create_session()
        except Exception as e:
            render.error(f"Oturum açılamadı: {e}")
            sys.exit(1)

    def on_token(t):
        pass  # Panel zaten gösteriyor, ham stream gerekmiyor

    def on_info(t):
        render.info(t)

    loop = AgentLoop(
        client,
        on_token=on_token,
        on_info=on_info,
    )

    agent_state = {"tokens": 0, "steps": 0, "history": []}

    from tools.net import is_online
    online = is_online(timeout=2)

    # İki panelli TUI
    render.banner()
    render.status_bar(
        session_id=client.session_id or "",
        tokens=0, steps=0,
        model=CONFIG.model,
        online=online,
    )
    render.menu()

    split = get_split()

    # AgentLoop'a TUI callback'leri bağla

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
            try:
                if handle_command(line, client, loop, agent_state):
                    continue
            except SystemExit:
                raise
            except Exception as e:
                render.error(f"Komut hatası: {e}")
                continue
            # Bilinmeyen / komut → dosya yolu mu kontrol et
            import os
            first_word = line.split()[0] if line.split() else ""
            is_path = (
                first_word.startswith("/") and (
                    os.path.exists(first_word) or
                    any(x in first_word.lower() for x in [
                        ".apk", ".zip", ".py", ".sh", ".txt", ".json",
                        "download", "sdcard", "storage", "dahili", "los_work"
                    ])
                )
            )
            if is_path:
                # Dosya yolu → normal görev olarak devam et
                pass
            else:
                render.error(f"Bilinmeyen komut: {line}")
                continue

        if line.strip().lower() == "/paste":
            pasted = cmd_paste()
            if pasted:
                line = pasted
                render.info(f"📋 Panodan {len(pasted)} karakter alındı")
            else:
                render.warn("Pano boş veya termux-api yok")
                continue

        try:
            print()  # stream'den sonra boş satır
            result = loop.run(line)
            print()
            agent_state["tokens"] = loop.memory.data.get("_tokens", agent_state["tokens"])
            
            # Sonucu ekrana bas
            if result:
                if "📌" in result or "Mevcut çalışma dizinimiz" in result:
                    print(f"  ℹ  {result}")
                elif "✅ Görev:" in result or "Tamamlandı" in result:
                    print(f"\n{result}\n")
                elif "DONE" in result:
                    print(f"\n  ✅ Görev tamamlandı.\n")
                else:
                    print(f"  ℹ  {result}")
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
