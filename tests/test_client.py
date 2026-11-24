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
