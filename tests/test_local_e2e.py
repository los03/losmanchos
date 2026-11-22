"""Uctan uca: GERCEK HTTP (yerel sahte llama-server) uzerinden LocalClient -> RoutedClient -> route_gate.
MockTransport'un gizleyebilecegi akis/baglanti sorunlarini yakalar."""
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from agent import route_gate, router
from agent.local_client import LocalClient


class _H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.0"          # baglanti kapanana kadar govde (llama-server gibi akis)

    def log_message(self, *a):
        pass

    def do_GET(self):
        if self.path == "/v1/models":
            body = b'{"data":[{"id":"los"}]}'
            self.send_response(200); self.send_header("Content-Type", "application/json")
            self.end_headers(); self.wfile.write(body)
        else:
            self.send_response(404); self.end_headers()

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        req = json.loads(self.rfile.read(n))
        self.server.requests.append(req)
        user = req["messages"][-1]["content"]
        text = '{"category": "TASK"}' if "niyet" in user else "baska cevap"
        self.send_response(200); self.send_header("Content-Type", "text/event-stream")
        self.end_headers()
        for i in range(0, len(text), 5):
            ev = {"choices": [{"delta": {"content": text[i:i + 5]}}]}
            self.wfile.write(f"data: {json.dumps(ev)}\n\n".encode()); self.wfile.flush()
        self.wfile.write(b"data: [DONE]\n\n"); self.wfile.flush()


@pytest.fixture
def server():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), _H)
    srv.requests = []
    t = threading.Thread(target=srv.serve_forever, daemon=True)
    t.start()
    yield srv
    srv.shutdown(); srv.server_close()


def url(srv):
    return f"http://127.0.0.1:{srv.server_address[1]}"


class Remote:
    session_id = "s"

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield "DS"


def test_real_http_stream_and_health(server):
    c = LocalClient(base_url=url(server), model="los")
    assert c.healthy() is True
    assert "".join(c.complete("bir niyet sorusu", system_prompt="S")) == '{"category": "TASK"}'
    body = server.requests[0]
    assert body["model"] == "los" and body["stream"] is True and body["messages"][0]["role"] == "system"


def test_real_http_routing_and_fallback_when_server_dies(server):
    c = router.build_client(Remote(), local=LocalClient(base_url=url(server)), routes={"intent": "local"})
    assert isinstance(c, router.RoutedClient)
    from agent.purpose import purpose
    with purpose("intent"):
        assert "".join(c.complete("niyet?")) == '{"category": "TASK"}'
    server.shutdown(); server.server_close()                     # sunucu olur
    with purpose("intent"):
        assert "".join(c.complete("niyet?")) == "DS"             # baglanti reddi -> DeepSeek
    assert c.stats["intent"] == {"local": 1, "fallback": 1, "remote": 0}


def test_build_client_returns_remote_when_server_down(server):
    dead = url(server)
    server.shutdown(); server.server_close()
    r = Remote()
    assert router.build_client(r, local=LocalClient(base_url=dead), routes={"intent": "local"}) is r


def test_gate_promotes_over_real_http(server, tmp_path):
    traces, routes = tmp_path / "t.jsonl", tmp_path / "routing.json"
    rows = [{"kind": "call", "id": f"{i * 5:012x}", "task_id": "T", "task": "chat", "purpose": "intent",
             "prompt": f"niyet {i}", "system": "", "response": '{"category": "TASK"}', "ok": True}
            for i in range(30)]
    rows.append({"kind": "label", "task_id": "T", "label": "good"})
    traces.write_text("\n".join(json.dumps(r) for r in rows))
    rep = route_gate.update_routes(LocalClient(base_url=url(server)), traces, routes, apply=True)
    assert rep[0]["purpose"] == "intent" and rep[0]["mean"] == 1.0 and rep[0]["to"] == "local"
    assert router.load_routes(routes) == {"intent": "local"}
