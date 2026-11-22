"""agent.local_client + agent.router: yerel model akisi, rota dosyasi, fallback, davranis degismezligi."""
import json

import httpx
import pytest

from agent import router as R
from agent.local_client import LocalClient, LocalModelError
from agent.client import CMD_RULE, with_command_rule


def sse(*pieces, done=True):
    lines = [f"data: {json.dumps({'choices': [{'delta': {'content': p}}]})}" for p in pieces]
    lines.insert(1, "data: {bozuk json")                      # bozuk satir atlanir
    lines.insert(0, ": yorum satiri")
    if done:
        lines.append("data: [DONE]")
    return "\n\n".join(lines).encode()


def local(handler):
    return LocalClient(base_url="http://x:1", model="m", transport=httpx.MockTransport(handler))


def test_stream_parses_sse_and_sends_openai_body():
    seen = {}

    def h(req):
        seen["url"], seen["body"] = str(req.url), json.loads(req.content)
        return httpx.Response(200, content=sse("mer", "haba"))
    assert "".join(local(h).complete("selam", system_prompt="SIS", task_type="chat")) == "merhaba"
    assert seen["url"] == "http://x:1/v1/chat/completions"
    b = seen["body"]
    assert b["stream"] is True and b["model"] == "m"
    assert [m["role"] for m in b["messages"]] == ["system", "user"] and b["messages"][1]["content"] == "selam"


def test_command_rule_added_once_for_command_tasks():
    seen = []
    def h(req):
        seen.append(json.loads(req.content)["messages"][0]["content"])
        return httpx.Response(200, content=sse("x"))
    c = local(h)
    list(c.complete("p", task_type="command"))
    list(c.complete("p", system_prompt=with_command_rule("A", "command"), task_type="command"))
    assert seen[0] == CMD_RULE and seen[1].count(CMD_RULE) == 1


def test_http_error_becomes_local_model_error():
    c = local(lambda req: httpx.Response(500))
    with pytest.raises(LocalModelError):
        list(c.complete("p"))


def test_local_calls_are_not_recorded_as_training_data(tmp_path, monkeypatch):
    from tools import distill as D
    s = D.DistillStore(); s.file = tmp_path / "t.jsonl"; s.enabled = True
    monkeypatch.setattr(D, "_store", s)
    list(local(lambda req: httpx.Response(200, content=sse("cevap"))).complete("p"))
    assert not s.file.exists()


def test_healthy():
    assert local(lambda req: httpx.Response(200, json={"data": []})).healthy() is True
    def boom(req): raise httpx.ConnectError("kapali")
    assert local(boom).healthy() is False


# ---- router ----
class Remote:
    def __init__(self):
        self.session_id = "s1"
        self.calls = []

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        self.calls.append(task_type)
        yield "DS:" + prompt

    def create_session(self):
        return "yeni"


class FakeLocal:
    def __init__(self, chunks=None, exc=None, mid_exc=False, healthy=True):
        self.chunks, self.exc, self.mid_exc, self._h = chunks, exc, mid_exc, healthy
        self.calls = []

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        self.calls.append(task_type)
        if self.exc and not self.mid_exc:
            raise self.exc
        for c in self.chunks or []:
            yield c
        if self.exc:
            raise self.exc

    def healthy(self):
        return self._h


def test_load_routes_ignores_missing_bad_and_invalid(tmp_path):
    assert R.load_routes(tmp_path / "yok.json") == {}
    (tmp_path / "r.json").write_text("{bozuk")
    assert R.load_routes(tmp_path / "r.json") == {}
    (tmp_path / "r.json").write_text(json.dumps({"chat": "local", "plan": "gpt", "*": "deepseek"}))
    assert R.load_routes(tmp_path / "r.json") == {"chat": "local", "*": "deepseek"}
    R.save_routes({"a": "local"}, tmp_path / "w.json")
    assert R.load_routes(tmp_path / "w.json") == {"a": "local"}


def test_no_local_route_returns_remote_untouched():
    r = Remote()
    assert R.build_client(r, local=FakeLocal(), routes={}) is r
    assert R.build_client(r, local=FakeLocal(), routes={"chat": "deepseek"}) is r


def test_unhealthy_local_server_returns_remote():
    r = Remote()
    assert R.build_client(r, local=FakeLocal(healthy=False), routes={"chat": "local"}) is r


def test_routes_by_task_type_and_star():
    r, l = Remote(), FakeLocal(["yerel"])
    c = R.build_client(r, local=l, routes={"intent": "local", "*": "deepseek"})
    assert "".join(c.complete("p", task_type="intent")) == "yerel"
    assert "".join(c.complete("p", task_type="plan")) == "DS:p"
    assert l.calls == ["intent"] and r.calls == ["plan"]
    assert c.stats["intent"]["local"] == 1 and c.stats["plan"]["remote"] == 1


def test_fallback_on_error_and_on_empty():
    infos = []
    r = Remote()
    c = R.build_client(r, local=FakeLocal(exc=LocalModelError("kapali")), routes={"chat": "local"},
                       on_info=infos.append)
    assert "".join(c.complete("p")) == "DS:p"
    assert c.stats["chat"]["fallback"] == 1 and "DeepSeek" in infos[0]
    c2 = R.build_client(Remote(), local=FakeLocal(chunks=[]), routes={"chat": "local"})
    assert "".join(c2.complete("p")) == "DS:p" and c2.stats["chat"]["fallback"] == 1


def test_mid_stream_error_is_not_silently_restarted():
    c = R.build_client(Remote(), local=FakeLocal(chunks=["yarim"], exc=LocalModelError("koptu"), mid_exc=True),
                       routes={"chat": "local"})
    got = []
    with pytest.raises(LocalModelError):
        for ch in c.complete("p"):
            got.append(ch)
    assert got == ["yarim"]


def test_attribute_proxy_to_remote():
    r = Remote()
    c = R.build_client(r, local=FakeLocal(["x"]), routes={"chat": "local"})
    assert c.session_id == "s1" and c.create_session() == "yeni"
    c.session_id = None                      # loop.py'nin yaptigi gibi
    assert r.session_id is None and "session_id" not in c.__dict__


def test_routes_by_purpose_first_then_task_type():
    from agent.purpose import purpose
    r, l = Remote(), FakeLocal(["yerel"])
    c = R.build_client(r, local=l, routes={"intent": "local", "chat": "deepseek"})
    with purpose("intent"):                                   # amac etiketi: task_type chat olsa da yerel
        assert "".join(c.complete("p", task_type="chat")) == "yerel"
    assert "".join(c.complete("p", task_type="chat")) == "DS:p"   # etiketsiz chat: DeepSeek
    assert c.stats["intent"]["local"] == 1 and c.stats["chat"]["remote"] == 1


def test_purpose_context_resets():
    from agent.purpose import purpose, current
    assert current("chat") == "chat"
    with purpose("x"):
        with purpose("y"):
            assert current("chat") == "y"
        assert current("chat") == "x"
    assert current("plan") == "plan"
