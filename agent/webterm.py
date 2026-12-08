# -*- coding: utf-8 -*-
"""BİRLEŞİK ARAYÜZ — beyin sayfası (nöron ekranı) + losmanchos.py REPL'i TEK sayfada (Termux).

  python -m agent.webterm [port=8100]   → açılışta basılan http://127.0.0.1:8100/?k=<TOKEN> adresini aç

Sayfa = tools/beyin_graph.py'nin canlı beyni; altta açılan çekmece = losmanchos.py'nin aynısı
(`/komut` + serbest metin görev, AgentLoop/handle_command birebir). Beyin uçları (/data.json,
/events.json, /ask, /task) aynı sunucuda. Güvenlik: yalnız 127.0.0.1; ilk açılışta ?k=TOKEN →
HttpOnly+SameSite=Strict çerez (302 ile temiz URL); tüm uçlar çerez ya da X-K ister + Host denetimi.
Çıktı yoklanır (/out?since=N): bağlantı kopsa da kaybolmaz. Tek seferde tek görev; Durdur = Ctrl+C."""
import builtins
import ctypes
import hmac
import json
import os
import secrets
import sys
import threading
import time
from http.cookies import SimpleCookie

PORT = 8100
MAX_BUF = 400_000           # karakter; eskiler atılır
MAX_CMD = 20_000
START = time.time()         # /health uptime için

_HEALTH_CACHE = {"t": 0.0, "branch": "", "head": ""}


def _git_short(*a):
    import subprocess
    try:
        return subprocess.run(["git", *a], capture_output=True, text=True, timeout=5,
                              cwd=str(__import__("config").CONFIG.base_dir)).stdout.strip()
    except Exception:  # noqa: BLE001
        return ""


def health(term):
    """Yetkisiz izleyici/supervisor için hafif durum (sır YOK). 5 sn git önbelleği."""
    now = time.time()
    if now - _HEALTH_CACHE["t"] > 5:
        _HEALTH_CACHE.update(t=now,
                             branch=_git_short("rev-parse", "--abbrev-ref", "HEAD"),
                             head=_git_short("rev-parse", "--short", "HEAD"))
    return {"ok": True, "busy": bool(term.busy), "prompt": term.prompt is not None,
            "branch": _HEALTH_CACHE["branch"], "head": _HEALTH_CACHE["head"],
            "uptime_s": int(now - START)}


_OPT = None


def parse_options(text, limit=8):
    """agent/ask_user.py'nin çizdiği kutudaki '│ [n] etiket — ipucu │' satırlarından seçenekleri çıkarır
    (dokunulabilir düğmeler için). Aynı numara tekrar ederse sonuncusu geçerli; son kutu esas."""
    import re
    global _OPT
    _OPT = _OPT or re.compile(r"^[│\s]*\[(\d{1,2})\]\s+(.+?)\s*│?\s*$")
    out = {}
    for ln in _plain(text).splitlines():
        m = _OPT.match(ln)
        if m:
            n = int(m.group(1))
            if n == 1:
                out = {}                    # yeni kutu başladı → eskiyi at
            label = m.group(2).split("  — ")[0].strip()
            if label:
                out[n] = label[:60]
    return [{"n": n, "label": out[n]} for n in sorted(out)][:limit]


def run_python(code, timeout=20, max_files=8):
    """Termux'ta kısa Python çalıştırır (emülatörün `py:` kodu). Geçici klasör, -I (izole), süre sınırı;
    klasörde oluşan metin dosyaları geri döner. SANDBOX DEĞİL: yalnız token'lı yerel sunucudan çağrılır."""
    import os
    import subprocess
    import sys
    import tempfile
    code = str(code or "")[:20000]
    with tempfile.TemporaryDirectory(prefix="los_py_") as d:
        try:
            p = subprocess.run([sys.executable, "-I", "-c", code], cwd=d, capture_output=True, text=True, timeout=timeout,
                               env={"PATH": os.environ.get("PATH", ""), "HOME": d, "PYTHONIOENCODING": "utf-8"})
            out, err, rc = p.stdout[-4000:], p.stderr.strip()[-800:], p.returncode
        except subprocess.TimeoutExpired:
            out, err, rc = "", "zaman aşımı (%d sn)" % timeout, -9
        files = []
        for name in sorted(os.listdir(d))[:max_files]:
            fp = os.path.join(d, name)
            try:
                if os.path.isfile(fp) and os.path.getsize(fp) <= 200_000:
                    files.append({"name": name, "text": open(fp, encoding="utf-8").read()})
            except (UnicodeDecodeError, OSError):
                pass
    return {"out": out, "err": err if rc else "", "rc": rc, "files": files}


class Term:
    def __init__(self, path=None):
        self._lock = threading.Lock()
        self._chunks = []       # (id, text)
        self._next = 1
        self._size = 0
        self._path = path       # None = kalıcılık kapalı (testler); main() state/webterm_history.jsonl verir
        self._disk = 0          # dosyaya yazılan yaklaşık karakter (döndürme eşiği için)
        self._load()
        self.busy = False
        self.prompt = None
        self._answer = None
        self._ans_ev = threading.Event()
        self._thread = None
        self._kids = []         # görev iş parçacığının başlattığı alt süreçler (Durdur bunları öldürür)
        self.options = []       # ask_user kutusundan çıkarılan [{n,label}] (yalnız prompt varken)
        self.result = None      # AgentLoop.run dönüşü (sohbet paneli yalnız bunu gösterir)

    # -- kalıcı geçmiş (state/, gitignore'lu; çıktı git'e gitmez) --
    def _load(self):
        if not self._path:
            return
        try:
            with open(self._path, encoding="utf-8") as f:
                for ln in f:
                    try:
                        r = json.loads(ln)
                        i, t = int(r["i"]), str(r["t"])
                    except (ValueError, KeyError, TypeError):
                        continue            # bozuk satır geçmişi öldürmesin
                    self._chunks.append((i, t))
                    self._size += len(t)
                    self._next = max(self._next, i + 1)
            while self._size > MAX_BUF and len(self._chunks) > 1:
                self._size -= len(self._chunks.pop(0)[1])
            self._disk = self._size
        except OSError:
            pass

    def _persist(self, i, text):
        """Kilit altında çağrılır. Hata asla yazmayı bozmaz."""
        if not self._path:
            return
        try:
            if self._disk > 2 * MAX_BUF:    # dosya şişti → yalnız bellekteki son parçalarla yeniden yaz
                body = "".join(json.dumps({"i": a, "t": b}, ensure_ascii=False) + "\n" for a, b in self._chunks)
                tmp = self._path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as f:
                    f.write(body)
                os.replace(tmp, self._path)
                self._disk = self._size
                return
            os.makedirs(os.path.dirname(self._path) or ".", exist_ok=True)
            with open(self._path, "a", encoding="utf-8") as f:
                f.write(json.dumps({"i": i, "t": text}, ensure_ascii=False) + "\n")
            self._disk += len(text)
        except OSError:
            pass

    # -- çıktı --
    def write(self, text):
        if not text:
            return
        with self._lock:
            i = self._next
            self._chunks.append((i, text))
            self._next += 1
            self._size += len(text)
            while self._size > MAX_BUF and len(self._chunks) > 1:
                self._size -= len(self._chunks.pop(0)[1])
            self._persist(i, text)

    def read(self, since=0):
        with self._lock:
            out = [{"i": i, "t": t} for i, t in self._chunks if i > since]
            return {"chunks": out, "n": self._next - 1, "busy": self.busy, "prompt": self.prompt,
                    "options": list(self.options) if self.prompt is not None else []}

    # -- görev --
    def start(self, fn):
        """fn(term) arka plan iş parçacığında çalışır. Meşgulse False."""
        with self._lock:
            if self.busy:
                return False
            self.busy = True
        self._thread = threading.Thread(target=self._work, args=(fn,), daemon=True)
        self._thread.start()
        return True

    def _track(self, proc):
        """Yalnız GÖREV iş parçacığının açtığı alt süreçleri izler (izleyici/git iş parçacıkları hariç)."""
        t = self._thread
        if self.busy and t is not None and threading.get_ident() == t.ident:
            self._kids = [k for k in self._kids if k.poll() is None][-50:] + [proc]

    def _kill_kids(self):
        kids, self._kids = self._kids, []
        for k in kids:
            try:
                if k.poll() is not None:
                    continue
                try:
                    g = os.getpgid(k.pid)
                    own = g == k.pid and g != os.getpgid(0)     # kendi süreç grubunun lideri → tüm grubu
                except OSError:
                    own = False
                (os.killpg if own else os.kill)(k.pid if not own else g, 15)
                threading.Timer(2.0, lambda k=k: (k.poll() is None) and k.kill()).start()   # SIGTERM'i yutarsa SIGKILL
            except (OSError, ProcessLookupError):
                pass

    def _work(self, fn):
        real_input = builtins.input
        builtins.input = lambda prompt="": self.ask(str(prompt))
        try:
            try:
                fn(self)
            except KeyboardInterrupt:
                self.write("\n⛔ iptal edildi\n")
            except SystemExit:
                self.write("\n(çıkış isteği yok sayıldı — sunucuyu Termux'ta Ctrl+C ile durdur)\n")
            except BaseException as e:      # noqa: BLE001 — sunucu asla düşmesin
                self.write(f"\n❌ Hata: {e}\n")
        except KeyboardInterrupt:           # stop()'un istisnası görev bittikten/handler içinde geç ulaştı
            self.write("\n⛔ iptal edildi\n")
        finally:
            for _ in range(3):              # cleanup'a düşen geç KeyboardInterrupt busy'yi takılı bırakmasın
                try:
                    builtins.input = real_input
                    self.prompt = None
                    self._ans_ev.set()
                    self.busy = False
                    break
                except KeyboardInterrupt:
                    continue

    def stop(self):
        t = self._thread
        if not (self.busy and t and t.is_alive()):
            return False
        # SIRA ÖNEMLİ: önce istisna kuyruğa alınır, sonra çocuk öldürülür. Tersi olursa subprocess.run normal döner,
        # görev biter ve KeyboardInterrupt hiç ulaşmaz (ya da cleanup içine düşer).
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(t.ident), ctypes.py_object(KeyboardInterrupt))
        self._kill_kids()           # C/engelleyici çağrıda (subprocess.run) bekleyen görevi serbest bırakır
        self._ans_ev.set()
        return True

    # -- ajan input() isteği (ask_user vb.) --
    def ask(self, prompt):
        self._ans_ev.clear()
        self._answer = ""
        with self._lock:
            tail = "".join(t for _, t in self._chunks[-60:])[-4000:]
        self.options = parse_options(tail) if "Seçim" in (prompt or "") else []
        self.prompt = prompt or "?"
        self.write(prompt)
        self._ans_ev.wait(900)
        a, self.prompt, self.options = self._answer or "", None, []
        self.write(a + "\n")
        return a

    def answer(self, text):
        if self.prompt is None:
            return False
        self._answer = text
        self._ans_ev.set()
        return True


class _Tee:
    """Meşgulken stdout/stderr'i Term'e yönlendirir; boştayken gerçek akışa geçer."""

    def __init__(self, term, real):
        self._t, self._r = term, real

    def write(self, s):
        if self._t.busy:
            self._t.write(s)
            return len(s)
        return self._r.write(s)

    def flush(self):
        try:
            self._r.flush()
        except Exception:
            pass

    def isatty(self):
        return False

    def __getattr__(self, name):
        return getattr(self._r, name)


_TRACKED = {}


def install_child_tracking(term):
    """subprocess.Popen'u, görev iş parçacığındaki çocukları term'e bildiren alt sınıfla değiştirir
    (subprocess.run/check_output dahil). Idempotent; yalnız main() çağırır, testler doğrudan kullanır."""
    import subprocess
    base = _TRACKED.get("base") or subprocess.Popen

    class _P(base):
        def __init__(self, *a, **k):
            super().__init__(*a, **k)
            try:
                _TRACKED["term"]._track(self)
            except Exception:  # noqa: BLE001 — izleme asla çalıştırmayı bozmasın
                pass

    _TRACKED["base"], _TRACKED["term"] = base, term
    subprocess.Popen = _P


def uninstall_child_tracking():
    import subprocess
    if _TRACKED.get("base"):
        subprocess.Popen = _TRACKED["base"]
    _TRACKED.clear()


def load_token(path=None):
    """state/webterm_token (0600) — yeniden başlatmada aynı kalır, tarayıcı çerezi geçerliliğini korur."""
    from pathlib import Path
    p = Path(path) if path else Path(__file__).resolve().parent.parent / "state" / "webterm_token"
    try:
        t = p.read_text(encoding="utf-8").strip()
        if len(t) >= 16:
            return t
    except OSError:
        pass
    t = secrets.token_urlsafe(18)
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(t, encoding="utf-8")
        os.chmod(p, 0o600)
    except OSError:
        pass
    return t


_ANSI = None


def _plain(s):
    import re
    global _ANSI
    _ANSI = _ANSI or re.compile(r"\x1b\[[0-9;?]*[A-Za-z]")
    return _ANSI.sub("", s).replace("\r\n", "\n").replace("\r", "")


_HINT = ("[beyin sohbeti; kısa yanıtla] %sYalnızca kullanıcı AÇIKÇA graf düğümü isterse: "
         "python -m tools.beyin_graph set '{\"name\":\"ad\",\"color\":\"mavi\",\"shape\":\"circle|triangle|square|diamond|hex|star\",\"glow\":true,\"links\":[\"agent.loop\"]}' "
         "(silmek: python -m tools.beyin_graph rm ad). Başka istekte graf adımı EKLEME. İstek: ")


def chat_log(q, a, path=None, keep=200):
    """live/chat.jsonl: sohbet soru/yanıt günlüğü (redakte, git'e gider) — Claude (başka oturum) LLM çalışmadığında okuyup
    reports/claude_say.json ile sayfaya yanıt bırakabilsin diye. Hata asla sızmaz."""
    from pathlib import Path
    try:
        from agent import livesync as LS
        p = Path(path) if path else LS._root() / "live" / "chat.jsonl"
        p.parent.mkdir(parents=True, exist_ok=True)
        row = json.dumps({"ts": int(time.time()), "q": LS._redact(" ".join(str(q).split()))[:400],
                          "a": LS._redact(" ".join(str(a).split()))[:600]}, ensure_ascii=False)
        old = p.read_text(encoding="utf-8").splitlines() if p.exists() else []
        p.write_text("\n".join((old + [row])[-keep:]) + "\n", encoding="utf-8")
    except Exception:  # noqa: BLE001
        pass


_VIEWER_HINT = ("[canlı yayın izleyicisi; araç/komut/dosya YOK; yalnız sohbet et, en çok 2 cümle, Türkçe] İzleyici mesajı: ")


def agent_ask(term, execute, q, node="", viewer=False):
    """viewer=True: izleyici mesajı -> gösteri modu (araç/shell/dosya yazımı kapalı, '/komut' yok).
    Aksi halde kullanıcı kararı 'tüm istekler Actions'ta': uygunsa istek GitHub Actions'ta
    (tam ajan, çalışan LLM sırlarıyla) koşar; değilse YEREL ajan. '/komut' her zaman yerel."""
    if viewer:
        return _agent_ask_viewer(term, execute, q, node)
    try:
        from agent import actions_ask
        if actions_ask.enabled() and not q.lstrip().startswith("/"):
            # YEREL ÖNCE: hızlı + adımlar canlı akar. Yalnız sonuç 'tarayıcı/Actions
            # gerekir' İHTİYACI verince (ya da yerel LLM yoksa) Actions'a tırman.
            return _agent_ask_local_first(term, execute, q, node)
    except Exception:  # noqa: BLE001
        pass
    return _agent_ask(term, execute, q, node)


def _needs_actions_escalation(text: str) -> bool:
    """Yerel sonuç GitHub Actions'a tırmanmayı gerektiriyor mu? (tarayıcı/Playwright
    İHTİYACI ya da yerel LLM yok/kota). Actions sonucu ASLA yeniden tırmanmaz."""
    t = (text or "").lower()
    if "actions'ta" in t and ("tarayıcı" in t or "tarayici" in t or "playwright" in t or "çalıştır" in t or "calistir" in t):
        return True
    return any(m in t for m in ("llm yok", "sağlayıcı yok", "saglayici yok",
                                "yedek sağlayıcı yok", "yedek saglayici yok",
                                "rate limit", "kota dol", "boş yanıt", "bos yanit"))


def _agent_ask_local_first(term, execute, q, node=""):
    """Önce YEREL ajan (hızlı, adımlar görünür); sonuç tarayıcı/Actions İHTİYACI
    verirse GitHub Actions'a tırman (tam ajan + sırlar). Actions da olmazsa yerel sonucu ver."""
    final = ""
    for kind, payload in _agent_ask(term, execute, q, node):
        if kind == "t":
            final = payload or ""
        else:
            yield kind, payload          # adım/prompt/seçenek canlı aksın
    if not _needs_actions_escalation(final):
        yield "t", final
        return
    yield "s", "↑ Bu iş tarayıcı/Actions gerektiriyor — GitHub Actions'a tırmanılıyor"
    try:
        from agent import actions_ask
        for kind, payload in actions_ask.run(q):
            if kind == "s":
                yield "s", payload
            elif kind == "ok":
                yield "t", payload
                return
            elif kind == "fail":
                yield "s", "↻ Actions kullanılamadı (%s)" % payload[:80]
                break
    except Exception as e:  # noqa: BLE001
        yield "s", "↻ Actions hatası (%s)" % str(e)[:80]
    yield "t", final                     # Actions da olmadı: yerel sonucu dürüstçe ver


def _agent_ask_actions(term, execute, q, node=""):
    """İsteği GitHub Actions'ta çalıştır (ask.yml); sonucu sohbete yaz. Dispatch edilemez/
    zaman aşımı/hata -> YEREL ajana düş (asla 'yapamam' değil)."""
    from agent import actions_ask
    got = False
    try:
        for kind, payload in actions_ask.run(q):
            if kind == "s":
                yield "s", payload
            elif kind == "ok":
                got = True
                yield "t", payload
                return
            elif kind == "fail":
                yield "s", "↻ Actions kullanılamadı (%s) — yerelde deneniyor" % payload[:90]
                break
    except Exception as e:  # noqa: BLE001
        yield "s", "↻ Actions hatası (%s) — yerelde" % (str(e)[:80])
    if not got:
        yield from _agent_ask(term, execute, q, node)


def _agent_ask_viewer(term, execute, q, node=""):
    from agent import showmode
    if q.lstrip().startswith("/"):
        raise ValueError("gösteri modu: izleyiciden '/komut' kabul edilmez")
    with showmode.viewer():
        try:
            yield from _agent_ask(term, execute, _VIEWER_HINT + " ".join(q.split()), node, plain=True)
        finally:                       # istemci koptuysa işçi sürüyor olabilir: bitene dek mod AÇIK kalsın
            if term.busy:
                term.stop()
            t0 = time.time()
            while term.busy and time.time() - t0 < 10:
                time.sleep(0.1)


def _agent_ask(term, execute, q, node="", plain=False):
    """Beyin sayfası sohbeti = losmanchos.py ile AYNI ajan (AgentLoop; araçlar, kabuk, dosya, git).
    Yield: ("s", kısa durum satırı) çalışırken, ("p", soru) ajan input() isterse (+ ("o", [{n,label}]) seçenekliyse),
    sonunda ("t", son yanıt).
    Tam döküm (araç çıktıları) terminal çekmecesi/konsolda; sohbet balonu yalnız sonucu gösterir."""
    from tools import beyin_graph as B
    try:
        ctx = B._node_ctx(node) if node else ""
    except Exception:  # noqa: BLE001
        ctx = ""
    text = q if (plain or q.startswith("/")) else _HINT % ((ctx + " ") if ctx else "") + q
    if term.busy:
        raise ValueError("ajan meşgul — bitmesini bekle ya da çekmecedeki Durdur'u kullan")
    first = " ".join(q.split())[:200]
    term.write("\x1b[1;35m💬 " + first + "\x1b[0m\n")          # sohbetten gelen soru çekmecede de görünür (tek akış)
    since = term.read()["n"]
    term.result = None
    if not term.start(lambda t: execute(t, text)):
        raise ValueError("ajan meşgul — bitmesini bekle ya da çekmecedeki Durdur'u kullan")
    last, asked, tail = "", None, []
    while True:
        d = term.read(since)
        for c in d["chunks"]:
            since = c["i"]
            t = _plain(c["t"])
            tail.append(t)
            for ln in reversed([x.strip() for x in t.splitlines() if x.strip()]):
                if ln != last and not set(ln) <= set("─━═-=*•· "):
                    last = ln
                    yield "s", ln[:90]
                    break
        if d["prompt"] and d["prompt"] != asked:
            asked = d["prompt"]
            yield "p", _plain(asked).strip()[:300]
            if d.get("options"):
                yield "o", d["options"]
        if not d["busy"] and not d["chunks"]:
            break
        time.sleep(0.25)
    r = term.result
    yield "t", (str(r).strip() if r else "".join(tail).strip()[-1500:] or "(yanıt yok)")


def make_executor(client, loop, split, state):
    """losmanchos.py'nin _repl gövdesi: '/' → handle_command, yoksa görev."""
    import losmanchos as L
    cur = {}
    orig_run = loop.run

    def run(text, *a, **k):
        r = orig_run(text, *a, **k)
        if cur.get("term") is not None:
            cur["term"].result = r
        return r
    loop.run = run

    def execute(term, cmd):
        cur["term"] = term
        if cmd.startswith("/"):
            if not L.handle_command(cmd, client, loop, state, split):
                print(f"Bilinmeyen komut: {cmd}", flush=True)
        else:
            L._run_task(loop, cmd, "run: " + cmd[:60], interrupt_ok=True)
    return execute


DRAWER = r"""
<style>
#wt-fab,#wt-sheet,#wt-sheet *{box-sizing:border-box;font-family:system-ui,-apple-system,sans-serif}
#wt-fab{position:fixed;right:14px;bottom:calc(16px + env(safe-area-inset-bottom));z-index:9998;width:54px;height:54px;border-radius:50%;border:0;color:#fff;font:700 17px ui-monospace,Menlo,monospace;background:linear-gradient(135deg,#4f7cff,#8b5cf6);box-shadow:0 6px 22px rgba(79,124,255,.45);cursor:pointer;transition:transform .15s}
#wt-fab:active{transform:scale(.92)}#wt-fab i{position:absolute;top:3px;right:3px;width:13px;height:13px;border-radius:50%;background:#3fb950;border:2px solid #0e1017}
#wt-fab.busy i{background:#f0a020;animation:wtp 1s infinite}@keyframes wtp{50%{transform:scale(1.35);opacity:.6}}
#wt-sheet{position:fixed;left:0;right:0;bottom:0;z-index:9999;height:var(--wth,58vh);display:flex;flex-direction:column;color:#e6e8ee;background:rgba(14,16,23,.93);-webkit-backdrop-filter:blur(18px);backdrop-filter:blur(18px);border-radius:20px 20px 0 0;border-top:1px solid rgba(255,255,255,.1);box-shadow:0 -10px 40px rgba(0,0,0,.5);transform:translateY(105%);transition:transform .25s ease,height .2s;padding-bottom:env(safe-area-inset-bottom)}
#wt-sheet.open{transform:none}
#wt-grip{width:42px;height:4px;border-radius:2px;background:rgba(255,255,255,.28);margin:8px auto 2px;flex:none}
#wt-hd{display:flex;align-items:center;gap:8px;padding:4px 12px 6px;flex:none}
#wt-hd b{font-size:14px;letter-spacing:.3px;line-height:1.15}#wt-ttl{display:flex;flex-direction:column}
#wt-health{font:10px/1.3 ui-monospace,Menlo,monospace;color:#6b7280;letter-spacing:.2px}
#wt-health b{font-weight:600;color:#8b93a7}#wt-health.off{color:#d6655c}
#wt-pill{font-size:11px;padding:2px 9px;border-radius:99px;background:rgba(63,185,80,.18);color:#5fd078}
#wt-pill.busy{background:rgba(240,160,32,.18);color:#f0b040}#wt-pill.ask{background:rgba(139,92,246,.22);color:#b79cff}
#wt-hd span.sp{flex:1}
.wtb{border:0;border-radius:9px;background:rgba(255,255,255,.09);color:#e6e8ee;font-size:13px;padding:6px 10px;cursor:pointer}
.wtb.stop{background:#d6372c;color:#fff;display:none}
#wt-chips{display:flex;gap:6px;padding:0 12px 6px;overflow-x:auto;flex:none;scrollbar-width:none}
#wt-chips button{white-space:nowrap;border:1px solid rgba(255,255,255,.14);background:transparent;color:#aeb4c6;border-radius:99px;font-size:12px;padding:4px 11px;cursor:pointer}
#wt-opts{display:none;flex-wrap:wrap;gap:6px;padding:0 12px 6px;flex:none}#wt-opts.on{display:flex}
#wt-opts button{text-align:left;border:1px solid rgba(139,92,246,.55);background:rgba(139,92,246,.16);color:#d8cbff;border-radius:12px;font-size:13px;padding:7px 11px;cursor:pointer}
#wt-opts button b{color:#fff;margin-right:6px}
#wt-out{flex:1;overflow:auto;margin:0 10px;padding:10px 12px;border-radius:12px;background:rgba(0,0,0,.35);font:12px/1.4 ui-monospace,Menlo,monospace;white-space:pre-wrap;word-break:break-word}
#wt-in{display:flex;gap:8px;align-items:flex-end;padding:8px 10px 10px;flex:none}
#wt-t{flex:1;resize:none;max-height:26vh;min-height:42px;border-radius:14px;border:1px solid rgba(255,255,255,.16);background:rgba(255,255,255,.06);color:#e6e8ee;padding:10px 12px;font:14px system-ui;outline:0}
#wt-t:focus{border-color:#4f7cff}
#wt-go{width:42px;height:42px;border-radius:50%;border:0;background:linear-gradient(135deg,#4f7cff,#8b5cf6);color:#fff;font-size:18px;cursor:pointer;flex:none}
</style>
<button id="wt-fab" aria-label="terminal">&gt;_<i></i></button>
<div id="wt-sheet"><div id="wt-grip"></div>
<div id="wt-hd"><span id="wt-ttl"><b>Terminal</b><small id="wt-health">bağlanıyor…</small></span><span id="wt-pill">hazır</span><span class="sp"></span><button class="wtb stop" id="wt-stop">■ Durdur</button><button class="wtb" id="wt-size">⤢</button><button class="wtb" id="wt-x">✕</button></div>
<div id="wt-chips"><button data-c="/help">/help</button><button data-c="/durum">/durum</button><button data-c="/status">/status</button><button data-c="/doctor">/doctor</button><button data-c="/toolsets">/toolsets</button><button data-c="/new">/new</button></div>
<div id="wt-opts"></div>
<pre id="wt-out"></pre>
<div id="wt-in"><textarea id="wt-t" rows="1" placeholder="komut ya da görev yaz…"></textarea><button id="wt-go" aria-label="gönder">↑</button></div></div>
<script>(function(){
const $=id=>document.getElementById(id),sh=$('wt-sheet'),fab=$('wt-fab'),out=$('wt-out'),t=$('wt-t'),pill=$('wt-pill');
const H={'Content-Type':'application/json'};let since=0,lines=[],cur='',sty={b:0,c:''},asking=false,big=false;
const COL=['#6e7681','#ff7b72','#3fb950','#d29922','#58a6ff','#bc8cff','#39c5cf','#d0d4dc'];
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
function ansi(p){p=p.replace(/\x1b\[[0-9;?]*[A-Za-ln-z]/g,'');let r='';
 p.split(/\x1b\[([0-9;]*)m/).forEach((x,i)=>{if(i%2){(x===''?['0']:x.split(';')).forEach(c=>{c=+c;
  if(c===0)sty={b:0,c:''};else if(c===1)sty.b=1;else if(c>=30&&c<=37)sty.c=COL[c-30];else if(c>=90&&c<=97)sty.c=COL[c-90];else if(c===39)sty.c=''})}
  else if(x){r+=(sty.b||sty.c)?'<span style="'+(sty.c?'color:'+sty.c+';':'')+(sty.b?'font-weight:700':'')+'">'+esc(x)+'</span>':esc(x)}});return r}
function feed(s){s.replace(/\r\n/g,'\n').split(/(\n|\r)/).forEach(p=>{if(p==='\n'){lines.push(cur);cur=''}else if(p==='\r'){cur=''}else if(p){cur+=ansi(p)}});if(lines.length>3000)lines=lines.slice(-2500)}
function paint(){const nb=out.scrollHeight-out.scrollTop-out.clientHeight<80;out.innerHTML=lines.join('\n')+(lines.length?'\n':'')+cur;if(nb)out.scrollTop=out.scrollHeight}
const api=(p,b)=>fetch(p,{method:'POST',headers:H,body:JSON.stringify(b||{})});
function open_(v){sh.classList.toggle('open',v);try{sessionStorage.wt=v?'1':''}catch(e){}if(v)setTimeout(()=>{out.scrollTop=out.scrollHeight},260)}
let okey='';function opts(o){const k=JSON.stringify(o);if(k===okey)return;okey=k;const b=$('wt-opts');b.innerHTML='';
 o.forEach(x=>{const e=document.createElement('button');const n=document.createElement('b');n.textContent=x.n;e.appendChild(n);e.appendChild(document.createTextNode(x.label));e.onclick=()=>send(String(x.n));b.appendChild(e)});b.classList.toggle('on',o.length>0)}
async function poll(){try{const r=await fetch('/out?since='+since,{cache:'no-store'});if(!r.ok){pill.textContent='yetki yok';return}
 const d=await r.json();d.chunks.forEach(c=>feed(c.t));if(d.chunks.length)paint();since=d.n;asking=!!d.prompt;opts(d.options||[]);
 fab.classList.toggle('busy',d.busy);$('wt-stop').style.display=d.busy?'block':'none';
 pill.className=d.prompt?'ask':(d.busy?'busy':'');pill.id='wt-pill';pill.textContent=d.prompt?'yanıt bekliyor':(d.busy?'çalışıyor…':'hazır');
 t.placeholder=d.prompt?('yanıt: '+d.prompt.slice(0,36)):'komut ya da görev yaz…'}catch(e){pill.textContent='bağlantı yok'}}
async function send(x){x=(x!==undefined?x:t.value).trim();if(!x)return;t.value='';t.style.height='';
 if(asking){await api('/answer',{text:x})}else{feed('\x1b[1;34m❯ '+x.split('\n')[0]+(x.includes('\n')?' …':'')+'\x1b[0m\n');paint();
  const r=await api('/run',{cmd:x});if(r.status===409)feed('(meşgul — bitmesini bekle ya da Durdur)\n')}poll()}
fab.onclick=()=>open_(!sh.classList.contains('open'));$('wt-x').onclick=()=>open_(false);
$('wt-size').onclick=()=>{big=!big;sh.style.setProperty('--wth',big?'92vh':'58vh')};$('wt-grip').onclick=$('wt-size').onclick;
$('wt-go').onclick=()=>send();$('wt-stop').onclick=()=>api('/stop');
document.querySelectorAll('#wt-chips button').forEach(b=>b.onclick=()=>send(b.dataset.c));
t.addEventListener('input',()=>{t.style.height='auto';t.style.height=Math.min(t.scrollHeight,window.innerHeight*.26)+'px'});
t.addEventListener('keydown',e=>{if(e.key==='Enter'&&(e.ctrlKey||e.metaKey)){e.preventDefault();send()}});
function dur(s){s=s|0;const d=s/86400|0,h=s/3600%24|0,m=s/60%60|0;return d?d+'g '+h+'s':(h?h+'s '+m+'d':(m?m+'d':s+'sn'))}
async function health(){const el=$('wt-health');try{const r=await fetch('/health',{cache:'no-store'});const d=await r.json();
 el.className='';el.innerHTML='<b>'+esc(d.branch||'?')+'</b> · '+esc(d.head||'?')+' · '+dur(d.uptime_s)+(d.busy?' · meşgul':'')}
 catch(e){el.className='off';el.textContent='sunucu yanıt vermiyor'}}
try{if(sessionStorage.wt)open_(true)}catch(e){}
(function tick(){poll().finally(()=>setTimeout(tick,(sh.classList.contains('open')||asking||fab.classList.contains('busy'))?600:2500))})();setInterval(health,10000);health();})();</script>
"""

_DENIED = ("<!doctype html><meta name=viewport content='width=device-width'><body style='font:16px system-ui;"
           "background:#0e1017;color:#e6e8ee;padding:24px'><h3>Yetki gerekli</h3>"
           "<p>Termux'ta <code>python -m agent.webterm</code> açılışta basılan <b>?k=…</b> içeren adresi aç.</p>")


def _page(drawer=False):
    """Varsayılan: yalnız beyin sayfası + ESKİ sohbet paneli. Ham terminal çekmecesi: ?t=1 ya da LOS_DRAWER=1."""
    from tools import beyin_graph as B
    html = B.render(None, live=True)
    if not (drawer or os.environ.get("LOS_DRAWER") == "1"):
        return html
    i = html.rfind("</body>")
    return html[:i] + DRAWER + html[i:] if i >= 0 else html + DRAWER


def make_handler(term, token):
    from tools import beyin_graph as B
    _S, BH = B.handler_classes()

    def _ok(v):
        return bool(v) and hmac.compare_digest(v, token)

    class H(BH):
        def _authed(self):
            if _ok(self.headers.get("X-K", "")):
                return True
            try:
                c = SimpleCookie(self.headers.get("Cookie") or "")
                return _ok(c["los_k"].value) if "los_k" in c else False
            except Exception:
                return False

        def _html(self, code, html, extra=None):
            b = html.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, {"error": "yasak"})
            path, _, qs = self.path.partition("?")
            kv = dict(p.split("=", 1) for p in qs.split("&") if "=" in p)
            if path == "/health":                              # yetkisiz: supervisor/izleyici yoklar
                return self._send(200, health(term))
            if path == "/" and _ok(kv.get("k", "")):          # ilk açılış: çerez + temiz URL
                self.send_response(302)
                self.send_header("Set-Cookie", f"los_k={token}; Path=/; HttpOnly; SameSite=Strict")
                self.send_header("Location", "/")
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if not self._authed():
                return self._html(403, _DENIED) if path == "/" else self._send(403, {"error": "yetki"})
            if path == "/out":
                try:
                    since = int(kv.get("since", 0))
                except ValueError:
                    since = 0
                return self._send(200, term.read(since))
            if path.startswith("/cam/"):                      # kamera fotosu (authed): live/cam/los_*.jpg
                import os
                from pathlib import Path
                from config import CONFIG
                name = os.path.basename(path[5:])
                f = Path(CONFIG.base_dir) / "live" / "cam" / name
                if name.startswith("los_") and name.endswith(".jpg") and f.is_file():
                    b = f.read_bytes()
                    self.send_response(200)
                    self.send_header("Content-Type", "image/jpeg")
                    self.send_header("Content-Length", str(len(b)))
                    self.send_header("Cache-Control", "no-store")
                    self.end_headers()
                    self.wfile.write(b)
                    return
                return self._send(404, {"error": "yok"})
            if path == "/":
                return self._html(200, _page(kv.get("t") == "1"))
            return super().do_GET()

        def _ask_agent(self):
            try:
                n = min(int(self.headers.get("Content-Length") or 0), 8192)
                d = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, OSError):
                return self._send(400, {})
            q = str(d.get("q", "")).strip()[:MAX_CMD]
            if not q:
                return self._send(400, {"error": "boş"})
            B._touch_user()
            if term.prompt is not None and d.get("viewer"):   # izleyici ajanın onay/soru istemini YANITLAYAMAZ
                return self._send(200, {"error": "gösteri modu: izleyici ajan istemini yanıtlayamaz"})
            if term.prompt is not None:                       # ajan input() bekliyor -> bu mesaj onun yanıtı
                ok = term.answer(q)
                return self._send(200, {"text": "(yanıt ajana iletildi)" if ok else "(iletilemedi)"})
            node = str(d.get("node", ""))[:80]
            gen = agent_ask(term, self.server.execute, q, node, viewer=bool(d.get("viewer")))
            if not d.get("stream"):
                try:
                    return self._send(200, {"text": next((t for k, t in gen if k == "t"), "")})
                except ValueError as e:
                    return self._send(200, {"error": str(e)})
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()

            def w(o):
                self.wfile.write((json.dumps(o, ensure_ascii=False) + "\n").encode())
                self.wfile.flush()
            try:
                for k, t in gen:
                    if k == "s":
                        w({"s": t})
                    elif k == "p":
                        w({"prompt": t})
                    elif k == "o":
                        w({"options": t})
                    else:
                        chat_log(q, t)
                        w({"t": t})
                        w({"done": True, "nodes": B._mentions(t, B.build()["nodes"]), "clean": t, "actions": []})
            except (BrokenPipeError, ConnectionResetError):
                pass
            except ValueError as e:
                w({"error": str(e)})
            except Exception as e:  # noqa: BLE001
                w({"error": str(e)[:200]})

        def do_POST(self):
            if not self._host_ok():
                return self._send(403, {"error": "yasak"})
            if not self._authed():
                return self._send(403, {"error": "yetki"})
            if self.path == "/ask":
                return self._ask_agent()
            if self.path == "/py":                              # emülatör: Python çalıştır (token'lı)
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 40000)
                    d = json.loads(self.rfile.read(n) or b"{}")
                except (ValueError, OSError):
                    return self._send(400, {})
                return self._send(200, run_python(d.get("code", "")))
            if self.path in ("/run", "/answer", "/stop"):
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), MAX_CMD * 4)
                    d = json.loads(self.rfile.read(n) or b"{}")
                except (ValueError, OSError):
                    return self._send(400, {})
                if self.path == "/run":
                    cmd = str(d.get("cmd", "")).strip()[:MAX_CMD]
                    if not cmd:
                        return self._send(400, {})
                    ok = term.start(lambda t: self.server.execute(t, cmd))
                    return self._send(200 if ok else 409, {"ok": ok})
                if self.path == "/answer":
                    return self._send(200, {"ok": term.answer(str(d.get("text", ""))[:MAX_CMD])})
                return self._send(200, {"ok": term.stop()})
            if self.path == "/cekfoto":                        # kamera: foto çek+yayınla, dosya adını dön
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 1024)
                    d = json.loads(self.rfile.read(n) or b"{}")
                except (ValueError, OSError):
                    d = {}
                kam = (str(d.get("kamera", "0"))[:1] or "0")
                try:
                    from tools.telefon import telefon_kamera_yayinla
                    msg = telefon_kamera_yayinla(kam)
                except Exception as e:  # noqa: BLE001
                    msg = "hata: " + str(e)[:120]
                import re as _re
                m = _re.search(r"live/cam/(los_\d+\.jpg)", msg)
                return self._send(200, {"ok": bool(m), "file": m.group(1) if m else "", "msg": msg})
            if self.path in ("/goru", "/oku"):                 # vision (anlat) / OCR (yazı oku)
                try:
                    n = min(int(self.headers.get("Content-Length") or 0), 1024)
                    d = json.loads(self.rfile.read(n) or b"{}")
                except (ValueError, OSError):
                    d = {}
                dosya = str(d.get("file", ""))[:80]
                try:
                    from tools import goruntu as _g
                    if self.path == "/goru":
                        text = _g.goru_anlat(dosya, str(d.get("soru", ""))[:200])
                    else:
                        text = _g.goru_oku(dosya)
                    okf = True
                except Exception as e:  # noqa: BLE001
                    text, okf = "hata: " + str(e)[:120], False
                return self._send(200, {"ok": okf, "text": text})
            return super().do_POST()
    return _S, H


def wrap_execute(inner, sync=None, log=None):
    """Görev bitince (başarı/hata/iptal fark etmez) günlük satırı + canlı git push; çıktı terminale düşer."""
    from agent import livesync as LS
    sync, log = sync or LS.sync, log or LS.log_line

    def execute(term, cmd):
        ok, note = True, ""
        try:
            inner(term, cmd)
        except BaseException as e:      # noqa: BLE001 — önce senkronla, sonra aynı istisnayı ilet
            ok, note = False, type(e).__name__
            raise
        finally:
            try:
                if not cmd.startswith("/"):
                    log(cmd, ok, note)
                r = sync(cmd[:60])
                if r["action"] != "nochange":
                    term.write(f"\n🔄 git: {r['msg']}\n")
            except Exception as e:      # noqa: BLE001
                term.write(f"\n🔄 git hata: {e}\n")
    return execute


def make_server(term, execute, token, port=PORT):
    _S, H = make_handler(term, token)
    srv = _S(("127.0.0.1", port), H)
    srv.execute = execute
    return srv


def main():
    import losmanchos as L
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    L.setup_logging()
    term, token = Term(path=str(L.CONFIG.base_dir / "state" / "webterm_history.jsonl")), load_token()
    real_out, real_err = sys.stdout, sys.stderr
    sys.stdout, sys.stderr = _Tee(term, real_out), _Tee(term, real_err)
    holder = {}

    def boot(t):
        client = L._connect_client()
        loop, split = L._make_loop(client)
        state = {"tokens": 0, "steps": 0}
        holder["exec"] = make_executor(client, loop, split, state)
        L.render.banner(session_id=getattr(client, "session_id", "") or "", work_dir=str(L.CONFIG.work_dir),
                        token_budget=getattr(L.CONFIG, "token_budget", 0))
        L._startup_checks(loop)

    install_child_tracking(term)        # Durdur: görevin alt süreçlerini de öldürür
    term.start(boot)

    def inner(t, cmd):
        if "exec" not in holder:
            t.write("Ajan hazır değil (başlatma hatası — yukarıdaki çıktıya bak).\n")
            return
        holder["exec"](t, cmd)

    from agent import livesync
    env_tok = os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""
    if env_tok:
        livesync.save_token(env_tok)                       # state/gh_token (0600); sonraki oturumlarda env gerekmez
    os.environ.pop("GH_TOKEN", None)
    os.environ.pop("GITHUB_TOKEN", None)                   # ajanın alt süreçlerine sızmasın
    # Kullanıcı kararı (2026-12-05): "tüm istekler GitHub Actions'ta çalışsın" (yerelde LLM
    # kotası boş; Actions'ta çalışan sırlar var). Sunucuda varsayılan AÇIK; kapat: LOS_ASK_ACTIONS=0.
    os.environ.setdefault("LOS_ASK_ACTIONS", "1")
    execute = wrap_execute(inner)
    livesync.start_watcher(lambda: term.busy, term.write)
    from agent import autopull
    autopull.start(lambda: term.busy, term.write)
    from agent import idle_evolve
    idle_evolve.start(lambda: term.busy, term.write)   # boşta: gated oto-evrim (LOS_IDLE_EVOLVE=0 kapatır)
    from agent import kapasite_bus
    kapasite_bus.start(lambda: term.busy, write=term.write)  # yetenek örgüsü: başka oturumların istekleri (LOS_BUS=0 kapatır)
    srv = make_server(term, execute, token, port)
    from tools import beyin_graph as B
    B._start_fetcher()
    real_out.write(f"\nLOS arayüz: http://127.0.0.1:{port}/?k={token}\n(beyin + terminal tek sayfada · canlı git: {'AÇIK' if livesync.token() else 'KAPALI — GH_TOKEN yok'} · sohbet→Actions: {'AÇIK' if (os.environ.get('LOS_ASK_ACTIONS')=='1' and livesync.token()) else 'KAPALI'} · durdur: Ctrl+C)\n")
    real_out.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
