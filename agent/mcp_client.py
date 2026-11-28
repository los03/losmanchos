"""LOSMANCHOS MCP istemcisi: bağımlılıksız, elle JSON-RPC 2.0 (stdio).

mcp.json biçimi:
  {"servers": {"ad": {"command": "python", "args": ["-m", "x"], "env": {"K": "V"}, "allow": ["arac1"]}}}
`allow` verilmezse sunucunun tüm araçları listelenir; verilirse yalnız onlar çağrılabilir.
Hata/zaman aşımı korumalı: çağrılar asla istisna fırlatmaz, McpError döner/atılır (call_tool -> str).
"""
import json
import os
import subprocess
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROTO = "2025-06-18"
MAX_OUT = 20000


class McpError(Exception):
    pass


def load_config(path=None):
    p = Path(path) if path else ROOT / "mcp.json"
    if not p.exists():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError) as e:
        raise McpError("mcp.json okunamadı: %s" % e)
    servers = data.get("servers", {})
    return servers if isinstance(servers, dict) else {}


class McpClient:
    def __init__(self, name, command, args=None, env=None, allow=None, timeout=20):
        self.name = name
        self.cmd = [command] + [str(a) for a in (args or [])]
        self.env = dict(os.environ, **{str(k): str(v) for k, v in (env or {}).items()})
        self.allow = set(allow) if allow else None
        self.timeout = timeout
        self.proc = None
        self._id = 0
        self._lock = threading.Lock()

    def start(self):
        if self.proc and self.proc.poll() is None:
            return
        try:
            self.proc = subprocess.Popen(self.cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL, text=True, env=self.env, cwd=ROOT)
        except OSError as e:
            raise McpError("%s başlatılamadı: %s" % (self.name, e))
        self._rpc("initialize", {"protocolVersion": PROTO, "capabilities": {},
                                 "clientInfo": {"name": "losmanchos", "version": "1"}})
        self._send({"jsonrpc": "2.0", "method": "notifications/initialized"})

    def stop(self):
        p, self.proc = self.proc, None
        if p and p.poll() is None:
            try:
                p.stdin.close()
                p.wait(timeout=2)
            except Exception:
                p.kill()

    def _send(self, msg):
        try:
            self.proc.stdin.write(json.dumps(msg) + "\n")
            self.proc.stdin.flush()
        except (OSError, AttributeError, ValueError) as e:
            raise McpError("%s yazma hatası: %s" % (self.name, e))

    def _readline(self):
        box = []
        t = threading.Thread(target=lambda: box.append(self.proc.stdout.readline()), daemon=True)
        t.start()
        t.join(self.timeout)
        if t.is_alive():
            self.stop()
            raise McpError("%s zaman aşımı (%ss)" % (self.name, self.timeout))
        if not box or not box[0]:
            raise McpError("%s kapandı" % self.name)
        return box[0]

    def _rpc(self, method, params=None):
        with self._lock:
            self._id += 1
            rid = self._id
            self._send({"jsonrpc": "2.0", "id": rid, "method": method, "params": params or {}})
            while True:
                try:
                    msg = json.loads(self._readline())
                except ValueError:
                    continue
                if msg.get("id") != rid:
                    continue  # bildirim / başka yanıt
                if "error" in msg:
                    raise McpError("%s: %s" % (self.name, (msg["error"] or {}).get("message", "hata")))
                return msg.get("result") or {}

    def list_tools(self):
        self.start()
        tools = self._rpc("tools/list").get("tools", [])
        return [t for t in tools if self.allow is None or t.get("name") in self.allow]

    def call_tool(self, tool, arguments=None):
        if self.allow is not None and tool not in self.allow:
            raise McpError("%s.%s izin listesinde değil" % (self.name, tool))
        self.start()
        res = self._rpc("tools/call", {"name": tool, "arguments": arguments or {}})
        text = "\n".join(c.get("text", "") for c in res.get("content", []) if c.get("type") == "text")
        if res.get("isError"):
            raise McpError("%s.%s: %s" % (self.name, tool, text[:500]))
        return text[:MAX_OUT]


class McpManager:
    """mcp.json'daki sunucuları tembel başlatır; araç adı 'sunucu.arac' biçimindedir."""

    def __init__(self, config=None):
        cfg = load_config() if config is None else config
        self.clients = {n: McpClient(n, **{k: v for k, v in c.items() if k in ("command", "args", "env", "allow", "timeout")})
                        for n, c in cfg.items() if isinstance(c, dict) and c.get("command")}

    def list_all(self):
        out = []
        for n, c in self.clients.items():
            try:
                out += [{"name": "%s.%s" % (n, t["name"]), "description": t.get("description", "")} for t in c.list_tools()]
            except McpError as e:
                out.append({"name": n, "error": str(e)})
        return out

    def call(self, qualified, arguments=None):
        server, _, tool = qualified.partition(".")
        c = self.clients.get(server)
        if not c or not tool:
            raise McpError("bilinmeyen MCP aracı: %s" % qualified)
        return c.call_tool(tool, arguments)

    def close(self):
        for c in self.clients.values():
            c.stop()


_MANAGER = None


def get_manager():
    """Süreç boyunca tek McpManager (registry her çağrıda araç modülünü yeniden yüklediği için sunucular burada yaşar)."""
    global _MANAGER
    if _MANAGER is None:
        _MANAGER = McpManager()
    return _MANAGER
