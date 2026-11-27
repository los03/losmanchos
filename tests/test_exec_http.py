"""MethodRunner._exec_http davranış kilidi (bölme refaktöründen önce yazıldı).

requests tamamen mocklanır (ağ yok). Odak: parse edilen URL/method'un kullanımı,
body temizleme + form çıkarma, yansıma/SQL imza tespiti, hata türleri, detail biçimi.
"""
import types

import pytest

import agent.method as M


class _Resp:
    def __init__(self, status=200, text="", headers=None):
        self.status_code = status
        self.text = text
        self.headers = headers or {"Server": "nginx"}


class _FakeReq:
    """requests modülünün yerine geçer: .request() ve .exceptions.*"""
    def __init__(self, resp=None, raise_exc=None):
        self.resp, self.raise_exc, self.calls = resp, raise_exc, []

    class exceptions:
        class Timeout(Exception):
            pass

        class ConnectionError(Exception):
            pass

    def request(self, method, url, params=None, data=None, headers=None, timeout=None,
                verify=None, allow_redirects=None):
        self.calls.append(dict(method=method, url=url, params=params, data=data,
                               headers=headers, timeout=timeout, verify=verify))
        if self.raise_exc:
            raise self.raise_exc
        return self.resp


@pytest.fixture
def runner(monkeypatch):
    r = M.MethodRunner.__new__(M.MethodRunner)   # ctor'u atla, sadece _exec_http test ediliyor
    monkeypatch.setattr(M, "HAS_REQUESTS", True)
    return r


def _fake(monkeypatch, resp=None, raise_exc=None):
    f = _FakeReq(resp, raise_exc)
    monkeypatch.setattr(M, "requests", f)
    return f


def test_requests_yoksa_no_response(runner, monkeypatch):
    monkeypatch.setattr(M, "HAS_REQUESTS", False)
    obs = runner._exec_http("GET http://x/", "")
    assert obs.kind == "no_response" and obs.reason == "requests yok"


def test_url_cikarilamazsa_skipped(runner, monkeypatch):
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: (None, "GET", {}, None, {}))
    obs = runner._exec_http("anlamsiz", "p")
    assert obs.kind == "skipped" and obs.detail == "URL cikarilamadi"


def test_basarili_get_varsayilan_basliklar(runner, monkeypatch):
    f = _fake(monkeypatch, _Resp(200, "merhaba dunya"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/x", "GET", {"q": "1"}, None, {}))
    obs = runner._exec_http("GET http://t/x", "")
    assert obs.kind == "success" and obs.status == 200
    assert obs.detail == "GET http://t/x -> 200 (13 bayt)"
    call = f.calls[0]
    assert call["headers"]["User-Agent"].startswith("losmanchos-agent/1.0")
    assert call["headers"]["Accept"] == "application/json, text/plain, */*"
    assert call["verify"] is False and call["timeout"] == 10


def test_verilen_basliklar_korunur(runner, monkeypatch):
    f = _fake(monkeypatch, _Resp(200, "x"))
    monkeypatch.setattr(runner, "_parse_http_action",
                        lambda a: ("http://t/", "GET", {}, None, {"User-Agent": "ozel", "accept": "text/html"}))
    runner._exec_http("GET", "")
    call = f.calls[0]
    assert call["headers"]["User-Agent"] == "ozel" and call["headers"]["accept"] == "text/html"
    assert "Accept" not in call["headers"]


def test_400_ustu_error_response(runner, monkeypatch):
    _fake(monkeypatch, _Resp(404, "yok"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert obs.kind == "error_response" and obs.status == 404


@pytest.mark.parametrize("method", ["POST", "PUT", "PATCH"])
def test_form_encoded_payload_data_olur(runner, monkeypatch, method):
    f = _fake(monkeypatch, _Resp(200, "ok"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", method, {}, None, {}))
    runner._exec_http(method, "user=admin&pass=123")
    assert f.calls[0]["data"] == "user=admin&pass=123"


def test_data_zaten_varsa_payload_fallback_calismaz(runner, monkeypatch):
    f = _fake(monkeypatch, _Resp(200, "ok"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "POST", {}, "a=1", {}))
    runner._exec_http("POST", "b=2")
    assert f.calls[0]["data"] == "a=1"


def test_payload_bosluklu_ise_fallback_calismaz(runner, monkeypatch):
    f = _fake(monkeypatch, _Resp(200, "ok"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "POST", {}, None, {}))
    runner._exec_http("POST", "mesaj=merhaba dunya")
    assert f.calls[0]["data"] is None


def test_post_body_bos_uyarisi(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "ok"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "POST", {}, None, {}))
    obs = runner._exec_http("POST", "")
    assert obs.extra["post_body_empty"] is True and "[POST_BOS]" in obs.detail


def test_get_icin_post_body_kontrolu_yok(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "ok"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert obs.extra["post_body_empty"] is False and obs.extra["post_body_sent"] is None


def test_html_temizlenir_ve_form_cikarilir(runner, monkeypatch):
    html = ('<script>kotu()</script><style>.x{}</style>'
            '<form action="/login"><input name="user"><input name="pass"></form>'
            '<p>Giris   yap</p>')
    _fake(monkeypatch, _Resp(200, html))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert "kotu()" not in obs.body_excerpt
    assert "[FORM ACTION: /login]" in obs.body_excerpt
    assert "[FORM INPUTLARI: user, pass]" in obs.body_excerpt
    assert "Giris yap" in obs.body_excerpt
    assert obs.extra["form_inputs"] == ["user", "pass"]
    assert obs.extra["form_actions"] == ["/login"]


def test_yansima_tespit_edilir(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "once <b>XSSPAYLOAD123</b> sonra"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "XSSPAYLOAD123")
    assert obs.extra["reflected"] is True
    assert "XSSPAYLOAD123" in obs.extra["reflected_ctx"]
    assert "[reflected]" in obs.detail


def test_yansima_url_decode_ile_bulunur(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "deger: <script>alert(1)</script> burada"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "%3Cscript%3Ealert(1)%3C/script%3E")
    assert obs.extra["reflected"] is True


def test_kisa_payload_yansima_sayilmaz(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "abc burada"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "abc")
    assert obs.extra["reflected"] is False


def test_sql_hata_imzasi_tespit_edilir(runner, monkeypatch):
    _fake(monkeypatch, _Resp(500, "Warning: mysql_fetch_array() beklenmeyen"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "'")
    assert obs.extra["sql_error"] is True and "mysql_fetch_array" in obs.extra["sql_error_ctx"]
    assert "[sql_error]" in obs.detail


def test_sql_imza_yoksa_false(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "her sey yolunda"))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "'")
    assert obs.extra["sql_error"] is False


def test_timeout(runner, monkeypatch):
    f = _fake(monkeypatch)
    f.raise_exc = f.exceptions.Timeout()
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert obs.kind == "no_response" and obs.reason == "timeout"
    assert "timeout (10s)" in obs.detail


@pytest.mark.parametrize("msg,reason", [
    ("Name or service not known", "dns"),
    ("SSL: CERTIFICATE_VERIFY_FAILED", "ssl"),
    ("Connection reset by peer", "reset"),
])
def test_connection_error_siniflandirma(runner, monkeypatch, msg, reason):
    f = _fake(monkeypatch)
    f.raise_exc = f.exceptions.ConnectionError(msg)
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert obs.kind == "no_response" and obs.reason == reason


def test_bilinmeyen_exception_unknown(runner, monkeypatch):
    f = _fake(monkeypatch)
    f.raise_exc = ValueError("garip hata")
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert obs.kind == "no_response" and obs.reason == "unknown"
    assert "ValueError: garip hata" in obs.detail


def test_extra_alanlari_tam(runner, monkeypatch):
    _fake(monkeypatch, _Resp(200, "ok", headers={"X-A": "1"}))
    monkeypatch.setattr(runner, "_parse_http_action", lambda a: ("http://t/", "GET", {}, None, {}))
    obs = runner._exec_http("GET", "")
    assert obs.extra["headers"] == {"X-A": "1"}
    assert obs.extra["url"] == "http://t/" and obs.extra["method"] == "GET"
    assert obs.extra["body_size"] == 2
    assert obs.payload_sent == ""
