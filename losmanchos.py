#!/usr/bin/env python3
import sys
import argparse
import logging
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

__version__ = "0.1.0"

from config import CONFIG
from agent.client import make_client, DeepSeekError
from agent.loop import AgentLoop
from agent import memory as mem_mod
from ui import render
from ui.split import get_split


def _restore_tty():
    """Terminal echo'sunu (yazdığını ekrana basma) geri aç. Bir ekran işlemi
    echo/canonical modu kapatıp bıraktıysa, kullanıcı yazarken metni görsün."""
    try:
        import termios
        fd = sys.stdin.fileno()
        attrs = termios.tcgetattr(fd)          # non-tty'de hata verir -> except
        attrs[3] = attrs[3] | termios.ECHO | termios.ICANON | termios.ISIG
        termios.tcsetattr(fd, termios.TCSANOW, attrs)
    except Exception:
        pass
from agent import heartbeat


def _self_update(root=None):
    """Açılışta GitHub'dan en güncel kodu çek (kullanıcı dal/pull ile uğraşmasın).
    GÜVENLİ: sadece fast-forward (--ff-only); yerel commit sapması/çakışma varsa
    DOKUNMAZ; ağ yoksa sessizce geçer. Yeni kod gelirse süreci BİR KEZ yeniden
    başlatır (eski kod bellekte kalmasın). Kapatmak: LOS_AUTOUPDATE=0."""
    import os
    import subprocess
    # Zaten yeniden başlatıldıysa (sonsuz döngü koruması) veya kapalıysa çık
    if os.environ.get("LOS_UPDATED") == "1":
        return
    if os.environ.get("LOS_AUTOUPDATE", "1") == "0":
        return
    root = root or str(Path(__file__).resolve().parent)
    if not (Path(root) / ".git").exists():
        return

    def _git(*a, timeout=25):
        return subprocess.run(["git", *a], cwd=root, capture_output=True,
                              text=True, timeout=timeout)

    try:
        # Yerel TAKİPLİ değişiklik varsa dokunma (kullanıcının düzenlemesini ezme)
        st = _git("status", "--porcelain", "--untracked-files=no", timeout=10)
        if st.returncode == 0 and st.stdout.strip():
            print("  ℹ  otomatik güncelleme atlandı: yerel değişiklik var "
                  "(git stash/commit sonrası tekrar dene)", flush=True)
            return
        # Uzaktan getir
        f = _git("fetch", "--quiet")
        if f.returncode != 0:
            return  # ağ yok / uzak erişilemez -> sessizce devam
        # Üst-akışa göre geride miyiz?
        cnt = _git("rev-list", "--count", "HEAD..@{u}", timeout=10)
        if cnt.returncode != 0:
            return  # upstream yok
        behind = int((cnt.stdout or "0").strip() or "0")
        if behind <= 0:
            return  # zaten güncel
        print(f"  ⬇ GitHub'dan {behind} yeni commit — güncelleniyor...", flush=True)
        pull = _git("pull", "--ff-only", "--quiet", timeout=60)
        if pull.returncode != 0:
            print("  ⚠ otomatik güncelleme atlandı (ff-only değil / çakışma): "
                  + (pull.stderr or pull.stdout or "").strip()[:160], flush=True)
            return
        head = _git("rev-parse", "--short", "HEAD", timeout=10).stdout.strip()
        print(f"  ✅ Güncellendi → {head}. Yeni kodla yeniden başlatılıyor...", flush=True)
        os.environ["LOS_UPDATED"] = "1"   # tekrar güncelleme denemesin (döngü koruması)
        os.execv(sys.executable, [sys.executable] + sys.argv)
    except Exception as e:
        print(f"  ℹ  otomatik güncelleme atlandı: {type(e).__name__}", flush=True)


def setup_logging():
    logging.basicConfig(
        filename=str(CONFIG.log_dir / "losmanchos.log"),
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )


def cmd_paste() -> str:
    """Termux panosundan metin okur. Pano bos/erişilemezse boş string döner."""
    import subprocess
    try:
        r = subprocess.run(["termux-clipboard-get"], capture_output=True, text=True, timeout=5)
        return r.stdout.strip()
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return ""
    except Exception:
        return ""


def read_multiline() -> str:
    render.info("Çok satırlı mod — bitirmek için tek satır ']]]' yaz:")
    lines = []
    _restore_tty()
    while True:
        try:
            line = input("\033[0m")   # biçimi sıfırla ki yazdığın görünsün
        except EOFError:
            break
        if line.strip() == "]]]":
            break
        lines.append(line)
    return "\n".join(lines)


def _cmd_exit(client, loop):
    """/exit: oturum günlüğünü yaz, çık."""
    try:
        from agent import diary as _diary
        _s = _diary.write_session_summary(client, loop._get_history())
        if _s:
            render.info("📔 Oturum günlüğe yazıldı.")
    except Exception:
        pass
    render.info("Görüşürüz!")
    sys.exit(0)


def _cmd_edin(arg, client, split):
    """/edin <repo>: özellik edinme (feature_transplant)."""
    if not arg.strip():
        split.error("Kullanım: /edin <git-repo-url veya yerel-yol> (sadece izinli lisans)")
        return True
    try:
        import tempfile, subprocess, shutil
        from pathlib import Path as _P
        from config import CONFIG as _C
        from agent.feature_transplant import transplant_from_repo
        src = arg.strip()
        _llm = lambda pr: "".join(client.complete(pr, task_type="chat"))
        if src.startswith(("http://", "https://", "git@")):
            _tmp = tempfile.mkdtemp(prefix="los_edin_")
            split.status(f"klonlanıyor: {src}")
            r = subprocess.run(["git", "clone", "--depth", "1", src, _tmp],
                               capture_output=True, text=True, timeout=180)
            if r.returncode != 0:
                split.error(f"klonlanamadı: {r.stderr[-150:]}"); shutil.rmtree(_tmp, ignore_errors=True); return True
            _repo_dir = _tmp
        else:
            _repo_dir = src; _tmp = None
        res = transplant_from_repo(_repo_dir, _llm, _C.base_dir, repo_url=src, log=split.status)
        if res.get("ok"):
            split.success(f"🧬 Özellik edinildi: {res['module']} ({res.get('name')}). use_ext ile çağırabilirsin.")
            try:  # yatay gen = evrim nesli: fitness ölç, soyağacına ekle
                from agent import evolution_engine as _ee
                _fit = _ee.measure_fitness(_C.base_dir)
                if _fit.get("tests_failed", 0) == 0:
                    _e = _ee.accept_generation(_fit, note=f"edin: {res['module']}")
                    split.success(f"🧬 NESİL {_e['generation']} → v{_e['version']} (yatay gen, fitness {_e['fitness']})")
            except Exception:
                pass
        else:
            split.warn(f"Edinilemedi: {res.get('reason','?')} ({res.get('tried',0)} aday denendi)")
        if _tmp: shutil.rmtree(_tmp, ignore_errors=True)
    except Exception as e:
        split.error(f"Edin hatası: {e}")


def _cmd_upgrade(loop, split):
    """/upgrade: preflight + otomatik yükseltme."""
    try:
        from agent.preflight import run_preflight, format_preflight
        from agent.selfupgrade import auto_upgrade, format_auto_result
        split.status("🔍 Preflight calisiyor...")
        pres = run_preflight()
        split.status(f"   {len(pres.issues)} sorun bulundu")
        if pres.issues:
            print(format_preflight(pres)[:1500])
            split.status("🤖 Otomatik yukseltme basliyor...")
            res = auto_upgrade(loop, max_suggestions=3, auto_medium=True)
            print(format_auto_result(res)[:2000])
        else:
            split.success(format_preflight(pres))
    except Exception as e:
        split.error(f"/upgrade hata: {e}")


def handle_command(cmd: str, client, loop, agent_state, split):
    parts = cmd.strip().split(None, 1)
    name = parts[0]
    arg = parts[1] if len(parts) > 1 else ""

    if name in ("/exit", "/quit", "/q"):
        _cmd_exit(client, loop)
    if name in ("/new", "/reset"):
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
            split.status(f"Model: {CONFIG.model} (chat|reasoner)")
        return True
    if name in ("/komutlar", "/commands"):
        try:
            from agent.commands_help import commands_text
            print(commands_text(), flush=True)
        except Exception as e:
            split.error(str(e))
        return True
    if name == "/help":
        render.menu()
        return True
    if name in ("/evrimles", "/evolve"):
        try:
            _n = int(arg.strip()) if arg.strip().isdigit() else 3
        except Exception:
            _n = 3
        try:
            print(loop.evolve_generations(_n), flush=True)
        except Exception as e:
            split.error(f"Evrim hatası: {e}")
        return True
    if name in ("/edin", "/transplant"):
        _cmd_edin(arg, client, split)
        return True
    if name in ("/geridon", "/revert"):
        try:
            print(loop.revert_to_good(), flush=True)
        except Exception as e:
            split.error(str(e))
        return True
    if name in ("/evrimgecmis", "/soyagaci", "/lineage"):
        try:
            from agent.evolution_engine import history_text
            print(history_text(), flush=True)
        except Exception as e:
            split.error(str(e))
        return True
    if name in ("/hakkinda", "/nedir", "/about"):
        try:
            from agent.about import about_text
            print(about_text(), flush=True)
        except Exception as e:
            split.error(str(e))
        return True
    if name in ("/doktor", "/doctor"):
        try:
            from agent.doctor import run_checks, format_report
            print(format_report(run_checks(net="--net" in cmd)), flush=True)
        except Exception as e:
            split.error(f"Doktor hatası: {e}")
        return True
    if name in ("/araclar", "/toolset", "/toolsets"):
        try:
            from agent.toolsets import status_text
            print(status_text(), flush=True)
        except Exception as e:
            split.error(f"Toolset hatası: {e}")
        return True
    if name in ("/yetenek", "/yetenekler", "/caps"):
        try:
            from agent.capabilities import selfcheck, format_report, awareness
            print(format_report(selfcheck()) + "\n\n" + (awareness() or ""), flush=True)
        except Exception as e:
            split.error(f"Yetenek denetimi hatası: {e}")
        return True
    if name == "/durum":
        try:
            from agent.status import build_status
            print(build_status(), flush=True)
        except Exception as e:
            split.error(f"Durum hatası: {e}")
        return True
    if name == "/compact":
        try:
            loop.compactor.compact(client, loop.memory, loop._get_history(), split.status)
            split.success("Bağlam sıkıştırıldı.")
        except Exception as e:
            split.error(f"Özetleme hatası: {e}")
        return True
    if name == "/version":
        split.status(f"Losmanchos v{__version__}")
        return True
    if name == "/upgrade":
        _cmd_upgrade(loop, split)
        return True
    if name == "/preflight":
        try:
            from agent.preflight import run_preflight, format_preflight
            pres = run_preflight()
            print(format_preflight(pres))
        except Exception as e:
            split.error(f"/preflight hata: {e}")
        return True

    return False


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="losmanchos",
        description="Losmanchos — terminal tabanlı LLM ajanı",
    )
    parser.add_argument(
        "-v", "--version",
        action="version",
        version=f"losmanchos {__version__}",
        help="Sürüm bilgisini göster ve çık",
    )
    parser.add_argument(
        "-c", "--command", type=str, default=None,
        help="Tek seferlik görev çalıştır ve çık",
    )
    parser.add_argument(
        "--no-update", action="store_true",
        help="Açılışta GitHub'dan otomatik güncellemeyi atla",
    )
    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    # AÇILIŞTA OTOMATİK GÜNCELLEME: GitHub'dan en güncel kodu çek, gelirse yeniden
    # başlat (kullanıcı artık dal/pull ile uğraşmaz). LOS_AUTOUPDATE=0 ile kapanır.
    if not getattr(args, "no_update", False):
        _self_update()

    setup_logging()

    try:
        client = make_client()
    except DeepSeekError as e:
        render.error(
            f"{e} DeepSeek token'ı şu dosyaya koy: {CONFIG.token_file} "
            "(ya da /sdcard/Download/deepseek_token.txt). "
            "Başka sağlayıcı için: LOS_PROVIDER=openai|claude|local."
        )
        sys.exit(1)
    except Exception as e:
        # LocalModelError vb. — DeepSeek'e sessizce düşme
        if type(e).__name__ in ("LocalModelError", "OpenAICompatError", "ClaudeCodeError"):
            render.error(f"{e}")
            sys.exit(1)
        raise
    if not getattr(client, "session_id", None):
        try:
            if hasattr(client, "create_session"):
                client.create_session()
        except DeepSeekError as e:
            render.error(f"Oturum açılamadı: {e}")
            sys.exit(1)

    loop = AgentLoop(
        client,
        on_token=lambda t: None,
        on_info=lambda t: split.status(t),
        on_command=lambda c: split.cmd(c),
        on_output=lambda o, ok: split.output(o, ok),
    )
    split = get_split()
    agent_state = {"tokens": 0, "steps": 0}

    render.banner(session_id=getattr(client, "session_id", "") or "", work_dir=str(CONFIG.work_dir), token_budget=getattr(CONFIG, "token_budget", 0))

    # Bozuk edinilen ext_ modüllerini preflight'tan ÖNCE temizle (sağlık doğru ölçülsün)
    try:
        from agent import ext_loader as _exth0
        _hc0 = _exth0.health_check(log=lambda m: print("  " + m, flush=True))
        if _hc0["disabled"]:
            print(f"  🧬 {len(_hc0['disabled'])} bozuk edinilen özellik devre dışı bırakıldı", flush=True)
    except Exception:
        pass

    # === PREFLIGHT: ilk acilista "en iyi halim" kontrolu ===
    try:
        from agent.preflight import run_preflight, format_preflight
        _pres = run_preflight()
        _msg = format_preflight(_pres)
        print()
        print(_msg, flush=True)
        # OTOMATIK UPGRADE
        if getattr(CONFIG, "auto_upgrade", True) and _pres.stats.get("total_issues", 0) > 0:
            try:
                from agent.selfupgrade import auto_upgrade
                print("  🤖 Otomatik yukseltme basliyor...", flush=True)
                _auto_res = auto_upgrade(loop, max_suggestions=3, auto_medium=True)
                print(_auto_res, flush=True)
            except Exception as _e:
                print(f"  ⚠ Otomatik upgrade atlandi: {_e}", flush=True)
        if _pres.stats.get("high", 0) > 0 or _pres.stats.get("medium", 0) > 0:
            print("  💡 'self-check' yazip detayli kontrol yapabilirsin", flush=True)
            print("  💡 'self-upgrade' ile onerileri gorebilirsin", flush=True)
        print()
    except Exception as _e:
        print(f"  ⚠ Preflight atlandi: {_e}", flush=True)
    # Oturumlar arası hatırlama: son günlükleri yükle
    try:
        from agent import diary as _diary
        _br = _diary.boot_recall(loop.memory)
        if _br:
            print("  🧠 Geçmiş oturumdan hatırlananlar yüklendi", flush=True)
        _pruned = loop.memory.prune()   # hafıza hijyeni: düşük değerli notları buda
        if _pruned:
            print(f"  🧹 Hafıza temizlendi ({_pruned} eski not budandı)", flush=True)
    except Exception:
        pass

    render.menu()

    if args.command:
        import time as _tc
        _t0c = _tc.perf_counter()
        try:
            loop._chat_printed = False
            with heartbeat.working("run -c"):
                _r = loop.run(args.command)
            if _r and not loop._chat_printed:
                print(_r, flush=True)
            render.done_divider(ok=True, elapsed=_tc.perf_counter() - _t0c)
        except Exception as e:
            render.error(f'Hata: {e}')
            render.done_divider(ok=False, elapsed=_tc.perf_counter() - _t0c, note="hata")
        return

    while True:
        try:
            heartbeat.idle("prompt")
            try:
                from ui.code_display import stop_all_activities
                stop_all_activities()   # arka planda sayaç kalıp yazdığını silmesin
            except Exception:
                pass
            _restore_tty()
            # Renk/biçimi AYRI yaz (readline istemin içindeki ANSI'yi yanlış
            # sayıp yazdığını bozmasın); istem metni DÜZ olsun.
            sys.stdout.write("\n\033[0m")
            sys.stdout.flush()
            raw = input("❯ ")
        except (EOFError, KeyboardInterrupt):
            try:
                from agent import diary as _diary
                _diary.write_session_summary(client, loop._get_history())
            except Exception:
                pass
            render.info("Görüşürüz!")
            break

        cmd = raw.strip()
        if not cmd:
            continue

        if cmd.startswith("/"):
            if not handle_command(cmd, client, loop, agent_state, split):
                split.error(f"Bilinmeyen komut: {cmd}")
            continue

        if cmd == "]" or cmd == "]]":
            cmd = read_multiline()
            if not cmd.strip():
                continue
        elif cmd.startswith("@"):
            pasted = cmd_paste()
            if pasted:
                cmd = pasted
                render.info(f"Pano eklendi ({len(pasted)} karakter)")

        import time as _t
        _t0 = _t.perf_counter()
        try:
            loop._chat_printed = False
            with heartbeat.working("run: " + cmd[:60]):
                _r = loop.run(cmd)
            if _r and not loop._chat_printed:
                print(_r, flush=True)
            render.done_divider(ok=True, elapsed=_t.perf_counter() - _t0)
        except KeyboardInterrupt:
            render.done_divider(ok=False, elapsed=_t.perf_counter() - _t0, note="iptal edildi")
        except DeepSeekError as e:
            render.error(str(e))
            render.done_divider(ok=False, elapsed=_t.perf_counter() - _t0, note="LLM hatası")
        except Exception as e:
            render.error(f"Beklenmeyen hata: {e}")
            logging.exception("main loop hatası")
            render.done_divider(ok=False, elapsed=_t.perf_counter() - _t0, note="hata")


if __name__ == "__main__":
    main()
