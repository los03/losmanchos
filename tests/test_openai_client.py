"""OpenAI-uyumlu istemci: SSE akışı ayrıştırma + hata yolları (httpx mock).

Herhangi bir LLM'de (GPT/Gemini/Ollama/OpenRouter/DeepSeek-API) çalışmak için
ortak /chat/completions arayüzü. Ağ yok — httpx.stream mock'lu."""
import json
import pytest


@pytest.fixture
def cfg(monkeypatch):
    monkeypatch.setenv("LOS_OPENAI_BASE_URL", "https://api.test/v1")
    monkeypatch.setenv("LOS_OPENAI_MODEL", "test-model")
    monkeypatch.setenv("LOS_OPENAI_API_KEY", "sk-xxx")


class _Stream:
    """httpx.stream context manager taklidi."""
    def __init__(self, status, lines):
        self.status_code = status
        self._lines = lines
    def __enter__(self): return self
    def __exit__(self, *a): return False
    def iter_lines(self):
        for ln in self._lines:
            yield ln
    def read(self): return b"hata govdesi"


def _sse(text_parts):
    out = []
    for t in text_parts:
        out.append("data: " + json.dumps({"choices": [{"delta": {"content": t}}]}))
    out.append("data: [DONE]")
    return out


def test_complete_akisi_birlestirir(cfg, monkeypatch):
    import httpx
    from agent.openai_client import OpenAIClient
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: _Stream(200, _sse(["Mer", "haba ", "dünya"])))
    c = OpenAIClient()
    out = "".join(c.complete("selam"))
    assert out == "Merhaba dünya"


def test_authorization_header_ve_body(cfg, monkeypatch):
    import httpx
    captured = {}
    def fake_stream(method, url, headers=None, json=None, timeout=None):
        captured["url"] = url; captured["headers"] = headers; captured["json"] = json
        return _Stream(200, _sse(["ok"]))
    monkeypatch.setattr(httpx, "stream", fake_stream)
    from agent.openai_client import OpenAIClient
    list(OpenAIClient().complete("x", system_prompt="SİSTEM"))
    assert captured["url"].endswith("/chat/completions")
    assert captured["headers"]["Authorization"] == "Bearer sk-xxx"
    assert captured["json"]["model"] == "test-model" and captured["json"]["stream"] is True
    roles = [m["role"] for m in captured["json"]["messages"]]
    assert roles == ["system", "user"]


def test_command_modu_cmd_rule_ekler(cfg, monkeypatch):
    import httpx
    captured = {}
    monkeypatch.setattr(httpx, "stream",
                        lambda m, u, headers=None, json=None, timeout=None:
                        captured.update(json=json) or _Stream(200, _sse(["```bash\nls\n```"])))
    from agent.openai_client import OpenAIClient
    list(OpenAIClient().complete("komut ver", task_type="command"))
    sys_msg = captured["json"]["messages"][0]["content"]
    assert "KOMUT URETICISISIN" in sys_msg


def test_http_hata_yukseltir(cfg, monkeypatch):
    import httpx
    from agent.openai_client import OpenAIClient, OpenAICompatError
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: _Stream(401, []))
    with pytest.raises(OpenAICompatError):
        list(OpenAIClient().complete("x"))


def test_bos_yanit_hata(cfg, monkeypatch):
    import httpx
    from agent.openai_client import OpenAIClient, OpenAICompatError
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: _Stream(200, ["data: [DONE]"]))
    with pytest.raises(OpenAICompatError):
        list(OpenAIClient().complete("x"))


def test_eksik_config_hata(monkeypatch):
    monkeypatch.delenv("LOS_OPENAI_BASE_URL", raising=False)
    monkeypatch.delenv("LOS_OPENAI_MODEL", raising=False)
    import config, importlib
    # CONFIG alanları boş olmalı ki hata çıksın
    monkeypatch.setattr(config.CONFIG, "openai_base_url", "")
    monkeypatch.setattr(config.CONFIG, "openai_model", "")
    from agent.openai_client import OpenAIClient, OpenAICompatError
    with pytest.raises(OpenAICompatError):
        OpenAIClient()


def test_make_client_openai_secer(cfg, monkeypatch):
    from agent import client as C
    from agent.openai_client import OpenAIClient
    # Yedek zincirini nötrle: host'ta claude CLI/köprü/LOS_FALLBACK olsa da (ör. Claude Code
    # sandbox'ı) make_client FailoverClient'a sarmasın; bu test salt sağlayıcı seçimini sınar.
    monkeypatch.setattr(C, "_bridge_tier", lambda: None)
    monkeypatch.setattr(C, "_claude_tier", lambda: None)
    monkeypatch.setattr(C, "_fallback_factory", lambda: None)
    c = C.make_client(provider="openai")
    assert isinstance(c, OpenAIClient)


def test_custom_auth_header_x_api_key(cfg, monkeypatch):
    """EVREN/SAYZEK gibi sağlayıcılar 'Authorization: Bearer' yerine düz 'X-API-Key: <anahtar>' ister."""
    import httpx
    monkeypatch.setenv("LOS_OPENAI_API_KEY_HEADER", "X-API-Key")
    captured = {}

    def fake_stream(method, url, headers=None, json=None, timeout=None):
        captured["headers"] = headers
        return _Stream(200, _sse(["ok"]))

    monkeypatch.setattr(httpx, "stream", fake_stream)
    from agent.openai_client import OpenAIClient
    list(OpenAIClient().complete("x"))
    assert captured["headers"]["X-API-Key"] == "sk-xxx"
    assert "Authorization" not in captured["headers"]


def test_list_models_parses_openai_schema(cfg, monkeypatch):
    import httpx
    from agent.openai_client import OpenAIClient

    class _Resp:
        status_code = 200
        def json(self):
            return {"data": [{"id": "auto"}, {"id": "glm-5.3"}, {"id": "deepseek-v4-flash"}]}

    captured = {}

    def fake_get(url, headers=None, timeout=None):
        captured["url"] = url; captured["headers"] = headers
        return _Resp()

    monkeypatch.setattr(httpx, "get", fake_get)
    models = OpenAIClient().list_models()
    assert models == ["auto", "glm-5.3", "deepseek-v4-flash"]
    assert captured["url"].endswith("/models")
    assert captured["headers"]["Authorization"] == "Bearer sk-xxx"


def test_list_models_http_hata(cfg, monkeypatch):
    import httpx
    from agent.openai_client import OpenAIClient, OpenAICompatError

    class _Resp:
        status_code = 401
        text = "unauthorized"

    monkeypatch.setattr(httpx, "get", lambda *a, **k: _Resp())
    with pytest.raises(OpenAICompatError):
        OpenAIClient().list_models()


def test_gecmis_yerel_tutulur_ve_loop_kullanir(cfg, monkeypatch):
    import httpx
    from agent.openai_client import OpenAIClient
    monkeypatch.setattr(httpx, "stream", lambda *a, **k: _Stream(200, _sse(["Mer", "haba"])))
    c = OpenAIClient()
    "".join(c.complete("selam"))
    h = c.history_text()
    assert "Kullanıcı: selam" in h and "Asistan: Merhaba" in h

    from agent.loop import AgentLoop
    stub = type("L", (), {"client": c})()
    assert AgentLoop._get_history(stub) == h


def test_gecmis_method_json_sizintisini_filtreler(cfg):
    from agent.openai_client import OpenAIClient
    c = OpenAIClient()
    c._turns = [("Kullanıcı", '{"kind": "step"}'), ("Asistan", "tamam")]
    assert c.history_text() == "Asistan: tamam"


def test_new_reset_uyumlulugu(cfg):
    """/new: session_file + session_id=None + create_session + session_id[:8] çökmemeli."""
    from agent.openai_client import OpenAIClient
    c = OpenAIClient()
    c._turns = [("Kullanıcı", "x")]
    assert hasattr(c.session_file, "exists")
    c.session_id = None
    c.create_session()
    assert c.session_id[:8] and c._turns == []
