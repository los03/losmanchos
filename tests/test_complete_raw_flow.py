"""DeepSeekClient._complete_raw davranış kilidi (bölme refaktöründen önce yazıldı).

httpx tamamen mocklanır. complete() -> _complete_raw sarmalayıcısı üzerinden çağrılır
(test_client.py'deki gibi) ama burada stream gövdesinin ayrıştırma dallarına odaklanılır:
thinking filtreleme, APPEND/dict fragment biçimleri, bos-yanit yeniden deneme, oturum
yenileme, rate limit, quota.
"""
import json

import httpx
import pytest

import agent.client as C
from agent.client import DeepSeekClient, DeepSeekError, QuotaExceeded, RateLimitError


def _c(monkeypatch, max_retries=3):
    c = DeepSeekClient.__new__(DeepSeekClient)
    c.session_id = "sess"
    c.headers = {"Authorization": "Bearer x"}
    c.get_last_message_id = lambda: None
    c.create_session = lambda: setattr(c, "session_id", "yeni")
    c._pow_challenge = lambda: {"challenge": "x"}
    c._solve_pow = lambda ch: "pow"
    from config import CONFIG
    monkeypatch.setattr(CONFIG, "max_retries", max_retries, raising=False)
    monkeypatch.setattr(CONFIG, "api_base", "https://example.invalid", raising=False)
    monkeypatch.setattr(CONFIG, "search", False, raising=False)
    monkeypatch.setattr(C.httpx, "get", lambda *a, **k: type("R", (), {"status_code": 200})())
    monkeypatch.setattr(C.time, "sleep", lambda *a, **k: None)
    return c


def _lines(*objs):
    return ["data: " + json.dumps(o) for o in objs]


def _stream_once(lines):
    class _Resp:
        def raise_for_status(self): pass
        def iter_lines(self): return iter(lines)

    class _CM:
        def __enter__(self): return _Resp()
        def __exit__(self, *a): return False
    return lambda *a, **k: _CM()


def _run(c, *objs):
    return "".join(c.complete("merhaba"))


def test_thinking_turleri_filtrelenir(monkeypatch):
    c = _c(monkeypatch)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines(
        {"type": "thinking", "v": "ic-monolog"},
        {"p": "thinking_content", "v": "gizli"},
        {"o": "THINKING", "v": "sizdirma"},
        {"o": "APPEND", "p": "response/content", "v": "GORUNUR"},
    )))
    assert _run(c) == "GORUNUR"


def test_append_ve_dict_fragment_birlikte(monkeypatch):
    c = _c(monkeypatch)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines(
        {"o": "APPEND", "p": "x", "v": "A"},
        {"v": {"response": {"fragments": [{"content": "B"}, {"content": "C"}]}}},
        {"v": "D"},
    )))
    assert _run(c) == "ABCD"


def test_p_olup_append_olmayan_atlanir(monkeypatch):
    c = _c(monkeypatch)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines(
        {"p": "meta", "v": "GIZLI"},
        {"v": "GORUNUR"},
    )))
    assert _run(c) == "GORUNUR"


def test_bos_satir_bos_v_atlanir(monkeypatch):
    c = _c(monkeypatch)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(
        ["event: ping", "data: bozuk{"] + _lines({"v": ""}, {"v": "X"})
    ))
    assert _run(c) == "X"


def test_rate_limit_hatasi_quota(monkeypatch):
    c = _c(monkeypatch)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines(
        {"finish_reason": "rate_limit_reached", "content": "kota bitti"},
    )))
    with pytest.raises(QuotaExceeded):
        _run(c)


def test_error_tipi_quota(monkeypatch):
    c = _c(monkeypatch)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines(
        {"type": "error", "content": "sunucu hatasi"},
    )))
    with pytest.raises(QuotaExceeded):
        _run(c)


def test_bos_yanit_tekrar_dener_sonra_metin_verir(monkeypatch):
    c = _c(monkeypatch, max_retries=3)
    calls = {"n": 0}

    def fake_stream(*a, **k):
        calls["n"] += 1
        lines = [] if calls["n"] == 1 else _lines({"v": "SONUNDA"})
        return _stream_once(lines)(*a, **k)
    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    assert _run(c) == "SONUNDA"
    assert calls["n"] == 2


def test_tum_denemeler_bos_sessizce_biter(monkeypatch):
    c = _c(monkeypatch, max_retries=2)
    monkeypatch.setattr(C.httpx, "stream", _stream_once([]))
    assert _run(c) == ""


def test_oturum_401_ise_yenilenir(monkeypatch):
    c = _c(monkeypatch)
    seen = []
    c.create_session = lambda: (seen.append("yenilendi"), setattr(c, "session_id", "yeni"))[0]
    monkeypatch.setattr(C.httpx, "get", lambda *a, **k: type("R", (), {"status_code": 401})())
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines({"v": "X"})))
    _run(c)
    assert seen == ["yenilendi"]


def test_oturum_kontrolu_hata_verirse_yutulur(monkeypatch):
    c = _c(monkeypatch)

    def boom(*a, **k):
        raise RuntimeError("ag yok")
    monkeypatch.setattr(C.httpx, "get", boom)
    monkeypatch.setattr(C.httpx, "stream", _stream_once(_lines({"v": "X"})))
    assert _run(c) == "X"


def test_parent_id_verilirse_kullanilir(monkeypatch):
    c = _c(monkeypatch)
    captured = {}

    def fake_stream(method, url, headers, json, timeout):
        captured.update(json)
        return _stream_once(_lines({"v": "X"}))(method, url, headers=headers, json=json, timeout=timeout)
    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    out = "".join(c._complete_raw("p", parent_id=42))
    assert captured["parent_message_id"] == 42 and out == "X"


def test_system_prompt_gonderilir(monkeypatch):
    c = _c(monkeypatch)
    captured = {}

    def fake_stream(method, url, headers, json, timeout):
        captured.update(json)
        return _stream_once(_lines({"v": "X"}))(method, url, headers=headers, json=json, timeout=timeout)
    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    list(c._complete_raw("p", system_prompt="KURAL"))
    assert "KURAL" in captured["system_prompt"]
    assert captured["thinking_enabled"] is False  # ic monolog her zaman kapali


def test_rate_limit_error_tekrar_dener(monkeypatch):
    c = _c(monkeypatch, max_retries=2)
    calls = {"n": 0}

    def fake_stream(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RateLimitError("yavasla")
        return _stream_once(_lines({"v": "X"}))(*a, **k)
    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    assert _run(c) == "X"


def test_http_status_hatasi_tekrar_dener(monkeypatch):
    c = _c(monkeypatch, max_retries=2)
    calls = {"n": 0}

    def fake_stream(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.HTTPStatusError("500", request=None, response=None)
        return _stream_once(_lines({"v": "X"}))(*a, **k)
    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    assert _run(c) == "X"


def test_timeout_tekrar_dener(monkeypatch):
    c = _c(monkeypatch, max_retries=2)
    calls = {"n": 0}

    def fake_stream(*a, **k):
        calls["n"] += 1
        if calls["n"] == 1:
            raise httpx.TimeoutException("zaman asimi")
        return _stream_once(_lines({"v": "X"}))(*a, **k)
    monkeypatch.setattr(C.httpx, "stream", fake_stream)
    assert _run(c) == "X"
