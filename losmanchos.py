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


def _safe_print(split, fn, err_fmt="{e}"):
    """fn() ciktisini yazdir; hata olursa split.error(err_fmt)."""
    try:
        print(fn(), flush=True)
    except Exception as e:  # noqa: BLE001
        split.error(err_fmt.format(e=e))
    return True


def _c_exit(arg, cmd, client, loop, st, split):
    _cmd_exit(client, loop)
    return False  # _cmd_exit sys.exit eder; donerse (mock) eski davranis: False


def _c_new(arg, cmd, client, loop, st, split):
    if client.session_file.exists():
        client.session_file.unlink()
    client.session_id = None
    client.create_session()
    st["tokens"] = 0
    st["steps"] = 0
    split.success(f"Yeni oturum: {client.session_id[:8]}")
    return True


def _c_status(arg, cmd, client, loop, st, split):
    render.status_bar(client.session_id or "", st["tokens"], st["steps"])
    return True


def _c_tokens(arg, cmd, client, loop, st, split):
    split.status(f"Toplam token: ~{st['tokens']}")
    return True


def _c_tasarruf(arg, cmd, client, loop, st, split):
    """/tasarruf [limit]: gunluk token butcesi + gorev basi ortalama + bu turun baglam dokumu
    (sistem/arac-semasi/gecmis/dosya bileseni basina tahmini karakter+token); sayi verilirse
    bu oturum icin gunluk limit ayarlanir."""
    import os
    from agent import budget
    a = (arg or "").strip()
    if a:
        if a.isdigit():
            os.environ["LOS_DAILY_TOKENS"] = a
        else:
            split.status("Kullanim: /tasarruf [gunluk_token_limiti]")
            return True
    b = budget.status()
    if b["mode"] == "off":
        split.status("Butce kapali. Ac: /tasarruf 200000 (ya da LOS_DAILY_TOKENS)")
    else:
        split.status(f"Butce: {b['used']}/{b['limit']} token (%{b['pct']}) | mod: {b['mode']}")
    try:
        from tools.meter import aggregate
        ag = aggregate()
        if ag.get("tasks"):
            split.status(f"Gorev basi ort ~{ag['avg_est_tokens']} token, "
                         f"{ag['avg_calls']} cagri ({ag['tasks']} gorev)")
    except Exception:
        pass
    try:
        from tools.meter import prompt_breakdown, CHARS_PER_TOKEN
        bd = prompt_breakdown(loop)
        if bd:
            lines = [f"  {k}: ~{v // CHARS_PER_TOKEN}t ({v}kr)" for k, v in bd.items() if v]
            if lines:
                split.status("Bu tur baglam dokumu (tahmini):\n" + "\n".join(lines))
    except Exception:
        pass
    return True


def _c_files(arg, cmd, client, loop, st, split):
    import subprocess
    split.status(f"Dizin: {CONFIG.work_dir}")
    subprocess.run(["ls", "-lah", str(CONFIG.work_dir)])
    return True


def _c_memory(arg, cmd, client, loop, st, split):
    m = mem_mod.Memory()
    split.status("Bellek:")
    print(m.summary() or "  (boş)")
    return True


def _c_hatirla(arg, cmd, client, loop, st, split):
    if arg:
        mem_mod.Memory().add_fact(arg)
        split.success(f"Kaydedildi: {arg}")
    return True


def _c_log(arg, cmd, client, loop, st, split):
    log_file = CONFIG.log_dir / "losmanchos.log"
    if log_file.exists():
        import subprocess
        subprocess.run(["tail", "-n", "20", str(log_file)])
    return True


def _c_clear(arg, cmd, client, loop, st, split):
    import os
    os.system("clear")
    render.banner()
    render.menu()
    return True


def _c_undo(arg, cmd, client, loop, st, split):
    from tools import backup
    split.status(backup.restore_latest())
    return True


def _c_model(arg, cmd, client, loop, st, split):
    if arg in ("chat", "reasoner"):
        CONFIG.model = f"deepseek-{arg}"
        split.success(f"Model: {CONFIG.model}")
    else:
        split.status(f"Model: {CONFIG.model} (chat|reasoner)")
    return True


def _c_commands(arg, cmd, client, loop, st, split):
    def _t():
        from agent.commands_help import commands_text
        return commands_text()
    return _safe_print(split, _t)


def _c_help(arg, cmd, client, loop, st, split):
    render.menu()
    return True


def _c_evolve(arg, cmd, client, loop, st, split):
    try:
        n = int(arg.strip()) if arg.strip().isdigit() else 3
    except Exception:
        n = 3
    return _safe_print(split, lambda: loop.evolve_generations(n), "Evrim hatası: {e}")


def _c_edin(arg, cmd, client, loop, st, split):
    _cmd_edin(arg, client, split)
    return True


def _c_revert(arg, cmd, client, loop, st, split):
    return _safe_print(split, loop.revert_to_good)


def _c_lineage(arg, cmd, client, loop, st, split):
    def _t():
        from agent.evolution_engine import history_text
        return history_text()
    return _safe_print(split, _t)


def _c_about(arg, cmd, client, loop, st, split):
    def _t():
        from agent.about import about_text
        return about_text()
    return _safe_print(split, _t)


def _c_doctor(arg, cmd, client, loop, st, split):
    def _t():
        from agent.doctor import run_checks, format_report
        return format_report(run_checks(net="--net" in cmd))
    return _safe_print(split, _t, "Doktor hatası: {e}")


def _c_toolsets(arg, cmd, client, loop, st, split):
    def _t():
        from agent.toolsets import status_text
        return status_text()
    return _safe_print(split, _t, "Toolset hatası: {e}")


def _c_mcp(arg, cmd, client, loop, st, split):
    """/mcp  |  /mcp oner <istek>  |  /mcp cagir <sunucu.arac> [json]  |  /mcp uret <ad> [aciklama]"""
    def _t():
        from tools import mcp_tools
        parts = (arg or "").split(None, 2)
        sub = parts[0] if parts else "listele"
        if sub == "oner":
            return mcp_tools.mcp_oner(" ".join(parts[1:]))
        if sub == "cagir" and len(parts) >= 2:
            return mcp_tools.mcp_cagir(parts[1], parts[2] if len(parts) > 2 else "{}")
        if sub == "uret" and len(parts) >= 2:
            return mcp_tools.mcp_sunucu_uret(parts[1], parts[2] if len(parts) > 2 else "")
        return mcp_tools.mcp_listele()
    return _safe_print(split, _t, "MCP hatası: {e}")


def _c_caps(arg, cmd, client, loop, st, split):
    def _t():
        from agent.capabilities import selfcheck, format_report, awareness
        return format_report(selfcheck()) + "\n\n" + (awareness() or "")
    return _safe_print(split, _t, "Yetenek denetimi hatası: {e}")


def _c_durum(arg, cmd, client, loop, st, split):
    def _t():
        from agent.status import build_status
        return build_status()
    return _safe_print(split, _t, "Durum hatası: {e}")


def _c_compact(arg, cmd, client, loop, st, split):
    try:
        loop.compactor.compact(client, loop.memory, loop._get_history(), split.status)
        split.success("Bağlam sıkıştırıldı.")
    except Exception as e:  # noqa: BLE001
        split.error(f"Özetleme hatası: {e}")
    return True


def _c_version(arg, cmd, client, loop, st, split):
    split.status(f"Losmanchos v{__version__}")
    return True


def _c_upgrade(arg, cmd, client, loop, st, split):
    _cmd_upgrade(loop, split)
    return True


def _c_preflight(arg, cmd, client, loop, st, split):
    try:
        from agent.preflight import run_preflight, format_preflight
        print(format_preflight(run_preflight()))
    except Exception as e:  # noqa: BLE001
        split.error(f"/preflight hata: {e}")
    return True


# komut adi (alias'lar dahil) -> islemci. Hepsi (arg, cmd, client, loop, st, split) alir.
_COMMANDS = {
    **dict.fromkeys(("/exit", "/quit", "/q"), _c_exit),
    **dict.fromkeys(("/new", "/reset"), _c_new),
    "/status": _c_status, "/tokens": _c_tokens, "/tasarruf": _c_tasarruf, "/files": _c_files,
    "/memory": _c_memory, "/hatirla": _c_hatirla, "/log": _c_log,
    "/clear": _c_clear, "/undo": _c_undo, "/model": _c_model,
    **dict.fromkeys(("/komutlar", "/commands"), _c_commands),
    "/help": _c_help,
    **dict.fromkeys(("/evrimles", "/evolve"), _c_evolve),
    **dict.fromkeys(("/edin", "/transplant"), _c_edin),
    **dict.fromkeys(("/geridon", "/revert"), _c_revert),
    **dict.fromkeys(("/evrimgecmis", "/soyagaci", "/lineage"), _c_lineage),
    **dict.fromkeys(("/hakkinda", "/nedir", "/about"), _c_about),
    **dict.fromkeys(("/doktor", "/doctor"), _c_doctor),
    **dict.fromkeys(("/araclar", "/toolset", "/toolsets"), _c_toolsets),
    **dict.fromkeys(("/yetenek", "/yetenekler", "/caps"), _c_caps),
    "/mcp": _c_mcp,
    "/durum": _c_durum, "/compact": _c_compact, "/version": _c_version,
    "/upgrade": _c_upgrade, "/preflight": _c_preflight,
}


def handle_command(cmd: str, client, loop, agent_state, split):
    parts = cmd.strip().split(None, 1)
    name = parts[0]
    arg = parts[1] if len(parts) > 1 else ""
    handler = _COMMANDS.get(name)
    if handler is None:
        return False
    return bool(handler(arg, cmd, client, loop, agent_state, split))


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


def _connect_client():
    """Istemciyi kur; bilinen saglayici hatalarinda net mesaj + exit 1; oturum yoksa ac."""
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
    return client


def _make_loop(client):
    """AgentLoop + split. (split, loop'tan sonra kurulur; geri cagrilar tembel okur.)"""
    holder = []
    loop = AgentLoop(
        client,
        on_token=lambda t: None,
        on_info=lambda t: holder[0].status(t),
        on_command=lambda c: holder[0].cmd(c),
        on_output=lambda o, ok: holder[0].output(o, ok),
    )
    holder.append(get_split())
    return loop, holder[0]


def _startup_checks(loop):
    """Acilis: bozuk ext temizligi -> preflight (+otomatik upgrade) -> gecmis oturum hatirlama."""
    # Bozuk edinilen ext_ modullerini preflight'tan ONCE temizle (saglik dogru olculsun)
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
    # Oturumlar arasi hatirlama: son gunlukleri yukle
    try:
        from agent import diary as _diary
        _br = _diary.boot_recall(loop.memory)
        if _br:
            print("  🧠 Geçmiş oturumdan hatırlananlar yüklendi", flush=True)
        _pruned = loop.memory.prune()   # hafiza hijyeni: dusuk degerli notlari buda
        if _pruned:
            print(f"  🧹 Hafıza temizlendi ({_pruned} eski not budandı)", flush=True)
    except Exception:
        pass


def _run_task(loop, text, label, interrupt_ok=False):
    """Tek gorevi calistir, sonucu bas, bitis cizgisini goster (-c ve REPL ortak govdesi)."""
    import time as _t
    t0 = _t.perf_counter()
    try:
        loop._chat_printed = False
        with heartbeat.working(label):
            r = loop.run(text)
        if r and not loop._chat_printed:
            print(r, flush=True)
        render.done_divider(ok=True, elapsed=_t.perf_counter() - t0)
    except KeyboardInterrupt:
        if not interrupt_ok:
            raise
        render.done_divider(ok=False, elapsed=_t.perf_counter() - t0, note="iptal edildi")
    except Exception as e:
        if interrupt_ok and isinstance(e, DeepSeekError):
            render.error(str(e))
            note = "LLM hatası"
        elif interrupt_ok:
            render.error(f"Beklenmeyen hata: {e}")
            logging.exception("main loop hatası")
            note = "hata"
        else:
            render.error(f"Hata: {e}")
            note = "hata"
        render.done_divider(ok=False, elapsed=_t.perf_counter() - t0, note=note)


def _read_command(client, loop):
    """Istemden bir satir oku. EOF/Ctrl-C -> gunlugu yaz, None dondur (cikis)."""
    try:
        heartbeat.idle("prompt")
        try:
            from ui.code_display import stop_all_activities
            stop_all_activities()   # arka planda sayac kalip yazdigini silmesin
        except Exception:
            pass
        _restore_tty()
        # Renk/bicimi AYRI yaz (readline istemin icindeki ANSI'yi yanlis
        # sayip yazdigini bozmasin); istem metni DUZ olsun.
        sys.stdout.write("\n\033[0m")
        sys.stdout.flush()
        return input("❯ ")
    except (EOFError, KeyboardInterrupt):
        try:
            from agent import diary as _diary
            _diary.write_session_summary(client, loop._get_history())
        except Exception:
            pass
        render.info("Görüşürüz!")
        return None


def _repl(client, loop, split, agent_state):
    while True:
        raw = _read_command(client, loop)
        if raw is None:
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

        _run_task(loop, cmd, "run: " + cmd[:60], interrupt_ok=True)


def main():
    parser = build_parser()
    args = parser.parse_args()

    # ACILISTA OTOMATIK GUNCELLEME: GitHub'dan en guncel kodu cek, gelirse yeniden
    # baslat (kullanici artik dal/pull ile ugrasmaz). LOS_AUTOUPDATE=0 ile kapanir.
    if not getattr(args, "no_update", False):
        _self_update()

    setup_logging()
    client = _connect_client()
    loop, split = _make_loop(client)
    agent_state = {"tokens": 0, "steps": 0}

    render.banner(session_id=getattr(client, "session_id", "") or "", work_dir=str(CONFIG.work_dir), token_budget=getattr(CONFIG, "token_budget", 0))
    _startup_checks(loop)
    render.menu()

    if args.command:
        _run_task(loop, args.command, "run -c")
        return
    _repl(client, loop, split, agent_state)


if __name__ == "__main__":
    main()
