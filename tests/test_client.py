"""agent/client.py SSE/yanıt ayrıştırma — ağ gerektirmeyen saf mantık.
Evrim kapısı artık bunu çalıştırır. (__new__ ile token/ağ olmadan kurulur.)"""
from agent.client import DeepSeekClient, DeepSeekError, make_client


def _c():
    return DeepSeekClient.__new__(DeepSeekClient)   # __init__ (token) atlanır


def test_extract_text_bicimleri():
    c = _c()
    assert c._extract_text({"o": "APPEND", "v": "merhaba"}) == "merhaba"
    assert c._extract_text({"v": "dunya"}) == "dunya"
    assert c._extract_text({"content": "selam", "type": "x"}) == "selam"
    assert c._extract_text({"v": {"response": {"fragments": [{"content": "parça"}]}}}) == "parça"
    assert c._extract_text({"foo": "bar"}) is None     # metin yok


def test_extract_text_bitis_etiketi_temizler():
    c = _c()
    assert c._extract_text({"v": "cevapFINISHED"}) == "cevap"
    assert c._extract_text({"v": "son[END]"}) == "son"


def test_is_error():
    c = _c()
    assert c._is_error({"type": "error", "content": "kota doldu"}) == "kota doldu"
    assert c._is_error({"finish_reason": "rate_limit_reached", "content": "yavaş"})
    assert c._is_error({"v": "normal"}) is None


def test_is_rate_limit():
    c = _c()
    assert c._is_rate_limit({"finish_reason": "rate_limit_reached"})
    assert c._is_rate_limit({"content": "çok sık istek"})
    assert not c._is_rate_limit({"v": "normal yanıt"})


def test_parse_sse_line():
    c = _c()
    assert c._parse_sse_line('data: {"v": "x"}') == {"v": "x"}
    assert c._parse_sse_line("event: ping") is None      # data: değil
    assert c._parse_sse_line('data: bozuk json {') is None


def test_make_client_claude_yoksa_deepseek(monkeypatch):
    # claude yok + deepseek sabitle -> make_client deepseek döner
    monkeypatch.setenv("PATH", "/nonexistent-only")
    import agent.client as C
    monkeypatch.setattr(C, "DeepSeekClient", lambda: "DS")
    assert make_client("auto") == "DS"


def test_complete_ag_kopunca_wait_online_sonra_yeniden(monkeypatch):
    """ConnectError + offline → wait_online → online olunca yeniden dener, metin üretir."""
    import agent.client as C
    import httpx
    import tools.net as net
    from config import CONFIG

    c = DeepSeekClient.__new__(DeepSeekClient)
    c.session_id = "sess"
    c.headers = {"Authorization": "Bearer x"}
    c.get_last_message_id = lambda: None
    c.create_session = lambda: None
    c._pow_challenge = lambda: {"challenge": "x"}
    c._solve_pow = lambda ch: "pow"
    monkeypatch.setattr(CONFIG, "max_retries", 3, raising=False)
    monkeypatch.setattr(CONFIG, "api_base", "https://example.invalid", raising=False)
    monkeypatch.setattr(CONFIG, "search", False, raising=False)

    calls = {"n": 0, "wait": 0}

    class _Resp:
        def raise_for_status(self): pass
        def iter_lines(self):
            yield 'data: {"v": "MERHABA"}'

    class _CM:
        def __enter__(self): return _Resp()
        def __exit__(self, *a): return False

    def fake_stream(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.ConnectError("Connection reset by peer")
        return _CM()

    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    monkeypatch.setattr(C.httpx, "get", lambda *a, **k: type("R", (), {"status_code": 200})())
    monkeypatch.setattr(net, "is_online", lambda timeout=3: calls["n"] > 1)

    def _wait(max_wait=120, on_status=None):
        calls["wait"] += 1
        return True

    monkeypatch.setattr(net, "wait_online", _wait)
    monkeypatch.setattr(net, "looks_like_net_error", lambda t: True)

    out = "".join(c.complete("selam"))
    assert out == "MERHABA"
    assert calls["wait"] >= 1
    assert calls["n"] >= 2


def test_complete_ag_gelmezse_deepseek_error(monkeypatch):
    """wait_online False dönerse ve denemeler biterse DeepSeekError."""
    import agent.client as C
    import httpx
    import tools.net as net
    from config import CONFIG

    c = DeepSeekClient.__new__(DeepSeekClient)
    c.session_id = "sess"
    c.headers = {"Authorization": "Bearer x"}
    c.get_last_message_id = lambda: None
    c.create_session = lambda: None
    c._pow_challenge = lambda: {}
    c._solve_pow = lambda ch: "pow"
    monkeypatch.setattr(CONFIG, "max_retries", 2, raising=False)
    monkeypatch.setattr(CONFIG, "api_base", "https://example.invalid", raising=False)
    monkeypatch.setattr(CONFIG, "search", False, raising=False)
    monkeypatch.setattr(C.httpx, "get", lambda *a, **k: type("R", (), {"status_code": 200})())
    monkeypatch.setattr(
        C.httpx, "stream",
        lambda *a, **k: (_ for _ in ()).throw(
            httpx.ConnectError("[Errno 104] Connection reset by peer")))
    monkeypatch.setattr(net, "is_online", lambda timeout=3: False)
    monkeypatch.setattr(net, "wait_online", lambda max_wait=120, on_status=None: False)
    monkeypatch.setattr(net, "looks_like_net_error", lambda t: True)

    try:
        list(c.complete("x"))
        assert False, "DeepSeekError bekleniyordu"
    except DeepSeekError:
        pass


def test_create_session_invalid_token(monkeypatch):
    """API 200 + code=40003 INVALID_TOKEN → net DeepSeekError, KeyError değil."""
    import agent.client as C
    import httpx

    class FakeResp:
        def raise_for_status(self):
            return None
        def json(self):
            return {"code": 40003, "msg": "INVALID_TOKEN", "data": None}

    c = DeepSeekClient.__new__(DeepSeekClient)
    c.headers = {"Authorization": "Bearer bad"}
    c.session_file = type("P", (), {"write_text": lambda self, x: None})()
    monkeypatch.setattr(C.httpx, "post", lambda *a, **k: FakeResp())

    try:
        c.create_session()
        assert False, "DeepSeekError bekleniyordu"
    except DeepSeekError as e:
        assert "INVALID_TOKEN" in str(e) or "token" in str(e).lower()


def test_create_session_missing_biz_data(monkeypatch):
    """data=null veya biz_data yok → KeyError yerine DeepSeekError."""
    import agent.client as C

    class FakeResp:
        def raise_for_status(self):
            return None
        def json(self):
            return {"code": 0, "data": None}

    c = DeepSeekClient.__new__(DeepSeekClient)
    c.headers = {}
    c.session_file = type("P", (), {"write_text": lambda self, x: None})()
    monkeypatch.setattr(C.httpx, "post", lambda *a, **k: FakeResp())

    try:
        c.create_session()
        assert False, "DeepSeekError bekleniyordu"
    except DeepSeekError as e:
        assert "id" in str(e).lower() or "alınamadı" in str(e).lower()
