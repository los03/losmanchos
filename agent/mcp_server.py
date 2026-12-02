"""LOSMANCHOS MCP sunucusu: bağımlılıksız (Termux dostu), elle JSON-RPC 2.0, MCP çekirdeği (initialize/ping/tools).

Çalıştırma:
  python -m agent.mcp_server              # stdio (Claude Code/Desktop gibi yerel istemciler)
  python -m agent.mcp_server --http 8765  # POST http://127.0.0.1:8765/mcp  (Authorization: Bearer <state/mcp_key>)

Varsayılan araçlar (güvenli): gorev_ekle, pano_durumu, ajan_durumu, arac_listesi.
tools/ kayıt defterindeki araçlar YALNIZ izinliyse açılır: LOS_MCP_TOOLS="ad1,ad2" (herkes için "*" açıkça yazılmalı).
Hakem dosyalarına/CONFIG'e dokunan araç yok; çıktı 20 KB ile sınırlı; token loga yazılmaz.
"""
import inspect
import json
import os
import secrets
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTO = "2025-06-18"
SUPPORTED = ("2025-06-18", "2025-03-26", "2024-11-05")
MAX_OUT = 20000


def _obj(props=None, req=None):
    return {"type": "object", "properties": props or {}, "required": req or []}


def gorev_ekle(text):
    from agent import autopilot
    t = str(text or "").strip()[:500]
    if not t:
        raise ValueError("boş görev")
    return "#%s panoya eklendi" % autopilot.add_task(t, sync=os.environ.get("LOS_MCP_NOSYNC") != "1")


def pano_durumu():
    from agent import autopilot
    return autopilot.kisa_ozet()


def ajan_durumu():
    r = subprocess.run([sys.executable, "-m", "agent.durum"], cwd=ROOT, capture_output=True, text=True, timeout=30)
    return (r.stdout or r.stderr).strip()


def arac_listesi():
    from tools.registry import get_registry
    return "\n".join("%s — %s" % (t["name"], t.get("doc", "").strip().splitlines()[0] if t.get("doc") else "") for t in get_registry().list_tools())


BUILTIN = {
    "gorev_ekle": ("Panoya yeni görev ekler (otopilot alır).", _obj({"text": {"type": "string", "description": "görev metni (<=500 kr)"}}, ["text"]), gorev_ekle),
    "pano_durumu": ("Pano özeti: açık/sahipli görevler.", _obj(), pano_durumu),
    "ajan_durumu": ("Tek komut proje durumu (dal, test, pano, devir notu).", _obj(), ajan_durumu),
    "arac_listesi": ("LOSMANCHOS araç kayıt defterindeki araçlar.", _obj(), arac_listesi),
}


def _allowed_registry():
    v = os.environ.get("LOS_MCP_TOOLS", "").strip()
    if not v:
        return set()
    return {"*"} if v == "*" else {x.strip() for x in v.split(",") if x.strip()}


def _registry_fn(name):
    from tools.registry import get_registry, TOOLS_DIR
    import importlib.util
    info = get_registry().tools.get(name)
    if not info:
        return None
    path = TOOLS_DIR / info["file"]
    spec = importlib.util.spec_from_file_location(path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return getattr(mod, name, None)


def _schema_of(fn):
    props, req = {}, []
    for p in inspect.signature(fn).parameters.values():
        if p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD):
            continue
        ty = {int: "integer", float: "number", bool: "boolean"}.get(p.annotation, "string")
        props[p.name] = {"type": ty}
        if p.default is inspect.Parameter.empty:
            req.append(p.name)
    return _obj(props, req)


def list_tools():
    out = [{"name": n, "description": d, "inputSchema": s} for n, (d, s, _f) in BUILTIN.items()]
    al = _allowed_registry()
    if al:
        try:
            from tools.registry import get_registry
            for t in get_registry().list_tools():
                if t["name"] in BUILTIN or not ("*" in al or t["name"] in al):
                    continue
                fn = _registry_fn(t["name"])
                if fn:
                    out.append({"name": t["name"], "description": (t.get("doc") or t["name"])[:300], "inputSchema": _schema_of(fn)})
        except Exception:  # noqa: BLE001
            pass
    return out


def call_tool(name, args):
    args = args if isinstance(args, dict) else {}
    if name in BUILTIN:
        fn = BUILTIN[name][2]
    else:
        al = _allowed_registry()
        if not al or not ("*" in al or name in al):
            raise PermissionError("araç MCP'de kapalı: %s (LOS_MCP_TOOLS)" % name)
        fn = _registry_fn(name)
        if fn is None:
            raise KeyError("araç yok: %s" % name)
    return str(fn(**args))[:MAX_OUT]


def handle(msg):
    """Tek JSON-RPC mesajı -> yanıt dict (bildirimde None)."""
    if not isinstance(msg, dict) or msg.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "geçersiz istek"}}
    mid, method, p = msg.get("id"), msg.get("method", ""), msg.get("params") or {}
    if "id" not in msg:  # bildirim (notifications/initialized, cancelled ...)
        return None

    def ok(r):
        return {"jsonrpc": "2.0", "id": mid, "result": r}

    def err(c, m):
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": c, "message": m}}
    try:
        if method == "initialize":
            v = p.get("protocolVersion")
            return ok({"protocolVersion": v if v in SUPPORTED else PROTO, "capabilities": {"tools": {"listChanged": False}},
                       "serverInfo": {"name": "losmanchos", "version": "1.0"}})
        if method == "ping":
            return ok({})
        if method == "tools/list":
            return ok({"tools": list_tools()})
        if method == "tools/call":
            try:
                return ok({"content": [{"type": "text", "text": call_tool(p.get("name"), p.get("arguments"))}], "isError": False})
            except Exception as e:  # noqa: BLE001  araç hatası = isError sonucu (protokol hatası değil)
                return ok({"content": [{"type": "text", "text": "Hata: %s" % e}], "isError": True})
        return err(-32601, "bilinmeyen yöntem: %s" % method)
    except Exception as e:  # noqa: BLE001
        return err(-32603, str(e)[:200])


def serve_stdio(stdin=None, stdout=None):
    stdin, stdout = stdin or sys.stdin, stdout or sys.stdout
    for line in stdin:
        line = line.strip()
        if not line:
            continue
        try:
            r = handle(json.loads(line))
        except ValueError:
            r = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "JSON ayrıştırılamadı"}}
        if r is not None:
            stdout.write(json.dumps(r, ensure_ascii=False) + "\n")
            stdout.flush()


def _key():
    f = ROOT / "state" / "mcp_key"
    if os.environ.get("LOS_MCP_KEY"):
        return os.environ["LOS_MCP_KEY"]
    if f.exists():
        return f.read_text().strip()
    f.parent.mkdir(exist_ok=True)
    k = secrets.token_urlsafe(24)
    f.write_text(k)
    os.chmod(f, 0o600)
    return k


def serve_http(port=8765):
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    key = _key()

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a):
            pass

        def _send(self, code, obj=None):
            b = json.dumps(obj, ensure_ascii=False).encode() if obj is not None else b""
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(b)))
            self.end_headers()
            self.wfile.write(b)

        def do_POST(self):
            host = (self.headers.get("Host") or "").split(":")[0]
            if host not in ("127.0.0.1", "localhost") or self.path != "/mcp":
                return self._send(403, {"error": "yasak"})
            if not secrets.compare_digest(self.headers.get("Authorization", ""), "Bearer " + key):
                return self._send(401, {"error": "yetkisiz"})
            n = int(self.headers.get("Content-Length") or 0)
            if n > 65536:
                return self._send(413, {"error": "çok büyük"})
            try:
                msg = json.loads(self.rfile.read(n) or b"{}")
            except ValueError:
                return self._send(400, {"error": "json"})
            r = handle(msg)
            return self._send(202) if r is None else self._send(200, r)

    srv = ThreadingHTTPServer(("127.0.0.1", int(port)), H)
    print("MCP http://127.0.0.1:%s/mcp (anahtar: state/mcp_key)" % port, file=sys.stderr)
    srv.serve_forever()


if __name__ == "__main__":
    if "--http" in sys.argv:
        i = sys.argv.index("--http")
        serve_http(sys.argv[i + 1] if len(sys.argv) > i + 1 else 8765)
    else:
        serve_stdio()
