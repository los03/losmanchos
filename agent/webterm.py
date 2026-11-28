# -*- coding: utf-8 -*-
"""Web terminal — losmanchos.py REPL'inin aynısı tarayıcıda (Termux'ta çalışır).

  python -m agent.webterm [port]     → http://127.0.0.1:8100/?k=<TOKEN>   (URL açılışta basılır)

Aynı AgentLoop/handle_command: `/komut` ve serbest metin görev, losmanchos.py ile birebir.
Güvenlik: yalnız 127.0.0.1; her istekte gizli token (X-K) + Host denetimi (DNS-rebinding/CSRF kapalı).
Çıktı yoklanır (/out?since=N): bağlantı kopsa da kaybolmaz. Tek seferde tek görev; Durdur = Ctrl+C."""
import builtins
import ctypes
import hmac
import json
import secrets
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

PORT = 8100
MAX_BUF = 400_000           # karakter; eskiler atılır
MAX_CMD = 20_000


class Term:
    def __init__(self):
        self._lock = threading.Lock()
        self._chunks = []       # (id, text)
        self._next = 1
        self._size = 0
        self.busy = False
        self.prompt = None
        self._answer = None
        self._ans_ev = threading.Event()
        self._thread = None

    # -- çıktı --
    def write(self, text):
        if not text:
            return
        with self._lock:
            self._chunks.append((self._next, text))
            self._next += 1
            self._size += len(text)
            while self._size > MAX_BUF and len(self._chunks) > 1:
                self._size -= len(self._chunks.pop(0)[1])

    def read(self, since=0):
        with self._lock:
            out = [{"i": i, "t": t} for i, t in self._chunks if i > since]
            return {"chunks": out, "n": self._next - 1, "busy": self.busy, "prompt": self.prompt}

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

    def _work(self, fn):
        real_input = builtins.input
        builtins.input = lambda prompt="": self.ask(str(prompt))
        try:
            fn(self)
        except KeyboardInterrupt:
            self.write("\n⛔ iptal edildi\n")
        except SystemExit:
            self.write("\n(çıkış isteği yok sayıldı — sunucuyu Termux'ta Ctrl+C ile durdur)\n")
        except BaseException as e:      # noqa: BLE001 — sunucu asla düşmesin
            self.write(f"\n❌ Hata: {e}\n")
        finally:
            builtins.input = real_input
            self.prompt = None
            self._ans_ev.set()
            self.busy = False

    def stop(self):
        t = self._thread
        if not (self.busy and t and t.is_alive()):
            return False
        ctypes.pythonapi.PyThreadState_SetAsyncExc(ctypes.c_ulong(t.ident), ctypes.py_object(KeyboardInterrupt))
        self._ans_ev.set()
        return True

    # -- ajan input() isteği (ask_user vb.) --
    def ask(self, prompt):
        self._ans_ev.clear()
        self._answer = ""
        self.prompt = prompt or "?"
        self.write(prompt)
        self._ans_ev.wait(900)
        a, self.prompt = self._answer or "", None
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


def make_executor(client, loop, split, state):
    """losmanchos.py'nin _repl gövdesi: '/' → handle_command, yoksa görev."""
    import losmanchos as L

    def execute(term, cmd):
        if cmd.startswith("/"):
            if not L.handle_command(cmd, client, loop, state, split):
                print(f"Bilinmeyen komut: {cmd}", flush=True)
        else:
            L._run_task(loop, cmd, "run: " + cmd[:60], interrupt_ok=True)
    return execute


PAGE = r"""<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover"><title>Los · terminal</title>
<style>
:root{--bg:#fff;--fg:#14161c;--mut:#667;--card:#eef0f5;--acc:#3a6df0}
@media(prefers-color-scheme:dark){:root{--bg:#0e1017;--fg:#e6e8ee;--mut:#8b90a0;--card:#1a1d28}}
html,body{margin:0;height:100%;background:var(--bg);color:var(--fg);font:14px system-ui,sans-serif}
body{display:flex;flex-direction:column;padding-top:env(safe-area-inset-top)}
#bar{display:flex;gap:6px;padding:6px 8px;overflow-x:auto;white-space:nowrap;font-size:12px;align-items:center}
#bar button{font-size:12px;padding:5px 9px}#st{color:var(--mut);margin-left:auto}
#out{flex:1;overflow:auto;margin:0;padding:8px 10px;font:12px/1.35 ui-monospace,Menlo,monospace;white-space:pre-wrap;word-break:break-word;background:var(--card)}
#in{display:flex;gap:6px;padding:8px;padding-bottom:calc(8px + env(safe-area-inset-bottom))}
textarea{flex:1;min-height:42px;max-height:30vh;border-radius:8px;border:1px solid var(--mut);background:var(--bg);color:var(--fg);padding:8px;font:14px system-ui}
button{border:0;border-radius:8px;background:var(--acc);color:#fff;padding:8px 14px;font-size:14px}
button.s{background:#d6372c}button.g{background:var(--card);color:var(--fg)}
</style></head><body>
<div id="bar"><button class="g" data-c="/help">/help</button><button class="g" data-c="/durum">/durum</button><button class="g" data-c="/status">/status</button><button class="g" data-c="/doctor">/doctor</button><button class="g" data-c="/new">/new</button><span id="st">…</span></div>
<pre id="out"></pre>
<div id="in"><textarea id="t" rows="1" placeholder="komut veya görev (Gönder: düğme)"></textarea><button id="go">Gönder</button><button id="stop" class="s" style="display:none">Durdur</button></div>
<script>
const K=new URLSearchParams(location.search).get('k')||'';const H={'X-K':K,'Content-Type':'application/json'};
const out=document.getElementById('out'),t=document.getElementById('t'),st=document.getElementById('st');
let since=0,lines=[],cur='',sty={b:0,c:''};
const COL=['#555','#e5534b','#3fb950','#d29922','#58a6ff','#bc8cff','#39c5cf','#ccc'];
const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;');
function ansi(p){p=p.replace(/\x1b\[[0-9;?]*[A-Za-ln-z]/g,'');let r='';
 p.split(/\x1b\[([0-9;]*)m/).forEach((x,i)=>{if(i%2){(x===''?['0']:x.split(';')).forEach(c=>{c=+c;
  if(c===0){sty={b:0,c:''}}else if(c===1){sty.b=1}else if(c>=30&&c<=37){sty.c=COL[c-30]}else if(c>=90&&c<=97){sty.c=COL[c-90]}else if(c===39){sty.c=''}})}
  else if(x){r+=(sty.b||sty.c)?`<span style="${sty.c?'color:'+sty.c+';':''}${sty.b?'font-weight:700':''}">${esc(x)}</span>`:esc(x)}});return r}
function feed(s){s.replace(/\r\n/g,'\n').split(/(\n|\r)/).forEach(p=>{if(p==='\n'){lines.push(cur);cur=''}else if(p==='\r'){cur=''}else if(p){cur+=ansi(p)}});
 if(lines.length>3000)lines=lines.slice(-2500)}
function paint(){const nb=out.scrollHeight-out.scrollTop-out.clientHeight<80;out.innerHTML=lines.join('\n')+(lines.length?'\n':'')+cur;if(nb)out.scrollTop=out.scrollHeight}
async function api(p,b){const r=await fetch(p,{method:'POST',headers:H,body:JSON.stringify(b||{})});return r}
async function poll(){try{const r=await fetch('/out?since='+since,{headers:H});if(r.status===403){st.textContent='token yanlış';return}
 const d=await r.json();d.chunks.forEach(c=>feed(c.t));if(d.chunks.length)paint();since=d.n;
 document.getElementById('stop').style.display=d.busy?'':'none';st.textContent=d.prompt?'↩ yanıt bekleniyor':(d.busy?'çalışıyor…':'hazır');
 t.placeholder=d.prompt?('yanıt: '+d.prompt.slice(0,40)):'komut veya görev (Gönder: düğme)';window._prompt=!!d.prompt}catch(e){st.textContent='bağlantı yok'}}
async function send(txt){txt=(txt!==undefined?txt:t.value).trim();if(!txt)return;t.value='';
 if(window._prompt){await api('/answer',{text:txt})}else{feed('\x1b[1;34m❯ '+txt.split('\n')[0]+(txt.includes('\n')?' …':'')+'\x1b[0m\n');paint();
  const r=await api('/run',{cmd:txt});if(r.status===409)feed('(meşgul — bitmesini bekle ya da Durdur)\n')}
 poll()}
document.getElementById('go').onclick=()=>send();document.getElementById('stop').onclick=()=>api('/stop');
document.querySelectorAll('#bar [data-c]').forEach(b=>b.onclick=()=>send(b.dataset.c));
setInterval(poll,500);poll();
</script></body></html>"""


def make_handler(term, token):
    class H(BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json"):
            b = body.encode("utf-8")
            self.send_response(code)
            self.send_header("Content-Type", ctype + "; charset=utf-8")
            self.send_header("Content-Length", str(len(b)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b)

        def _host_ok(self):
            port = self.server.server_address[1]
            return (self.headers.get("Host") or "") in (f"127.0.0.1:{port}", f"localhost:{port}")

        def _auth(self):
            return hmac.compare_digest(self.headers.get("X-K", ""), token)

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, "{}")
            path, _, qs = self.path.partition("?")
            if path in ("/", "/index.html"):
                return self._send(200, PAGE, "text/html")
            if path == "/out":
                if not self._auth():
                    return self._send(403, '{"error":"token"}')
                try:
                    since = int(dict(p.split("=", 1) for p in qs.split("&") if "=" in p).get("since", 0))
                except ValueError:
                    since = 0
                return self._send(200, json.dumps(term.read(since), ensure_ascii=False))
            self._send(404, "{}")

        def do_POST(self):
            if not (self._host_ok() and self._auth()):
                return self._send(403, '{"error":"token"}')
            try:
                n = min(int(self.headers.get("Content-Length") or 0), MAX_CMD * 4)
                d = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, OSError):
                return self._send(400, "{}")
            if self.path == "/run":
                cmd = str(d.get("cmd", "")).strip()[:MAX_CMD]
                if not cmd:
                    return self._send(400, "{}")
                ok = term.start(lambda t: self.server.execute(t, cmd))
                return self._send(200 if ok else 409, json.dumps({"ok": ok}))
            if self.path == "/answer":
                return self._send(200, json.dumps({"ok": term.answer(str(d.get("text", ""))[:MAX_CMD])}))
            if self.path == "/stop":
                return self._send(200, json.dumps({"ok": term.stop()}))
            self._send(404, "{}")

        def log_message(self, *a):
            pass
    return H


def make_server(term, execute, token, port=PORT):
    srv = ThreadingHTTPServer(("127.0.0.1", port), make_handler(term, token))
    srv.execute = execute
    return srv


def main():
    import losmanchos as L
    port = int(sys.argv[1]) if len(sys.argv) > 1 else PORT
    L.setup_logging()
    term, token = Term(), secrets.token_urlsafe(18)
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

    term.start(boot)

    def execute(t, cmd):
        if "exec" not in holder:
            t.write("Ajan hazır değil (başlatma hatası — yukarıdaki çıktıya bak).\n")
            return
        holder["exec"](t, cmd)

    srv = make_server(term, execute, token, port)
    real_out.write(f"\nweb terminal: http://127.0.0.1:{port}/?k={token}\n(durdur: Ctrl+C)\n")
    real_out.flush()
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
