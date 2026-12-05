"""agent/local_client.py: OpenAI-uyumlu yerel model istemcisi (httpx.MockTransport, ag yok)."""
import httpx
import pytest

from agent import heartbeat
from agent.local_client import LocalClient, LocalModelError


@pytest.fixture(autouse=True)
def _sessiz(monkeypatch):
    monkeypatch.setattr(heartbeat, "pulse", lambda *a, **k: None)


def _sse(*parts):
    lines = []
    for p in parts:
        lines.append("data: " + p + "\n")
    return "\n".join(lines) + "\n"


def _client(handler):
    return LocalClient(base_url="http://x:1/", transport=httpx.MockTransport(handler))


def test_ayarlar_ve_ortam(monkeypatch):
    monkeypatch.setenv("LOS_LOCAL_URL", "http://h:9/")
    monkeypatch.setenv("LOS_LOCAL_MODEL", "m1")
    monkeypatch.setenv("LOS_LOCAL_MAX_TOKENS", "77")
    c = LocalClient()
    assert (c.base_url, c.model, c.max_tokens) == ("http://h:9", "m1", 77)   # sondaki / atilir


def test_body_system_ve_user_mesaji():
    b = LocalClient(model="m")._body("selam", "SYS", "chat")
    assert b["stream"] is True and b["model"] == "m"
    assert b["messages"][-1] == {"role": "user", "content": "selam"}
    assert b["messages"][0]["role"] == "system" and "SYS" in b["messages"][0]["content"]


def test_stream_parcalari_birlestirir_bozuk_satiri_atlar():
    body = _sse('{"choices":[{"delta":{"content":"Mer"}}]}',
                "bozuk-json",
                '{"choices":[{"delta":{}}]}',
                '{"choices":[{"delta":{"content":"haba"}}]}',
                "[DONE]",
                '{"choices":[{"delta":{"content":"GORUNMEZ"}}]}')
    c = _client(lambda req: httpx.Response(200, text=body))
    assert "".join(c._stream("p", "", "chat")) == "Merhaba"


def test_complete_meter_sayar(monkeypatch):
    olay = []

    class M:
        def start(self, tt, n): olay.append(("start", tt)); return 1
        def add_out(self, h, n): olay.append(("out", n))
        def finish(self, h): olay.append(("fin",))
    import tools.meter as tm
    monkeypatch.setattr(tm, "get_meter", lambda: M())
    body = _sse('{"choices":[{"delta":{"content":"ab"}}]}', "[DONE]")
    c = _client(lambda req: httpx.Response(200, text=body))
    assert list(c.complete("p", task_type="chat")) == ["ab"]
    assert olay == [("start", "chat"), ("out", 2), ("fin",)]


def test_http_hatasi_localmodelerror():
    c = _client(lambda req: httpx.Response(500, text="x"))
    with pytest.raises(LocalModelError):
        list(c._stream("p", "", "chat"))


def test_baglanti_hatasi_localmodelerror():
    def h(req):
        raise httpx.ConnectError("kapali")
    with pytest.raises(LocalModelError):
        list(_client(h)._stream("p", "", "chat"))


def test_healthy():
    assert _client(lambda r: httpx.Response(200, json={})).healthy() is True
    assert _client(lambda r: httpx.Response(503)).healthy() is False

    def h(req):
        raise httpx.ConnectError("x")
    assert _client(h).healthy() is False


def test_create_session_sabit():
    assert LocalClient().create_session() == "local"
