"""agent/webterm.py: tampon, Tee, token/çerez/Host denetimi, çalıştır/yanıt/durdur, beyin+çekmece birleşimi."""
import json
import sys
import threading
import time
import urllib.error
import http.client
import urllib.request

import pytest

from agent import webterm as w

TOKEN = "tok123"


def _wait(cond, t=3.0):
    end = time.time() + t
    while time.time() < end:
        if cond():
            return True
        time.sleep(0.02)
    return False


@pytest.fixture
def srv():
    term = w.Term()
    calls = []

    def execute(t, cmd):
        calls.append(cmd)
        if cmd == "bekle":
            while True:
                time.sleep(0.02)
        elif cmd == "sor":
            t.write(input("Seçim: ") + "!\n")
        elif cmd == "hata":
            raise RuntimeError("patladi")
        elif cmd == "cik":
            sys.exit(0)
        else:
            t.write("yanit:" + cmd + "\n")

    s = w.make_server(term, execute, TOKEN, 0)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{s.server_address[1]}"

    def call(path, body=None, token=TOKEN, host=None):
        h = {"X-K": token, "Content-Type": "application/json"}
        if host:
            h["Host"] = host
        req = urllib.request.Request(base + path, data=None if body is None else json.dumps(body).encode(),
                                     headers=h, method="GET" if body is None else "POST")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, json.loads(r.read() or b"{}")
        except urllib.error.HTTPError as e:
            return e.code, {}

    call.base = base
    yield term, call, calls
    term.stop()
    s.shutdown()


def test_tampon_siniri_ve_since():
    t = w.Term()
    for i in range(5):
        t.write(f"{i}\n")
    assert [c["t"] for c in t.read(3)["chunks"]] == ["3\n", "4\n"] and t.read()["n"] == 5
    old = w.MAX_BUF
    w.MAX_BUF = 10
    try:
        for _ in range(10):
            t.write("xxxx")
        assert sum(len(c["t"]) for c in t.read()["chunks"]) <= 14
    finally:
        w.MAX_BUF = old


def test_tee_mesgulken_yakalar_bostayken_gecirir(capsys):
    t = w.Term()
    tee = w._Tee(t, sys.stdout)
    tee.write("dis\n")
    assert t.read()["chunks"] == []
    t.busy = True
    tee.write("ic\n")
    assert t.read()["chunks"][0]["t"] == "ic\n" and tee.isatty() is False


def test_token_ve_host_denetimi(srv):
    _, call, calls = srv
    assert call("/out", token="yanlis")[0] == 403
    assert call("/run", {"cmd": "x"}, token="yanlis")[0] == 403
    assert call("/out", host="evil.com")[0] == 403
    assert call("/run", {"cmd": "x"}, host="evil.com:80")[0] == 403
    assert calls == []


def test_calistir_ve_cikti(srv):
    term, call, _ = srv
    assert call("/run", {"cmd": "merhaba"}) == (200, {"ok": True})
    assert _wait(lambda: not term.busy and term.read()["chunks"])
    d = call("/out?since=0")[1]
    assert "yanit:merhaba\n" in "".join(c["t"] for c in d["chunks"]) and d["busy"] is False
    assert call("/run", {"cmd": ""})[0] == 400


def test_mesgulken_409_ve_durdur(srv):
    term, call, _ = srv
    assert call("/run", {"cmd": "bekle"})[0] == 200
    assert _wait(lambda: term.busy)
    assert call("/run", {"cmd": "baska"})[0] == 409
    assert call("/stop", {})[1] == {"ok": True}
    assert _wait(lambda: not term.busy)
    assert "iptal" in "".join(c["t"] for c in term.read()["chunks"])


def test_input_istegi_web_yanitiyla(srv):
    term, call, _ = srv
    call("/run", {"cmd": "sor"})
    assert _wait(lambda: term.read()["prompt"])
    assert call("/answer", {"text": "2"})[1] == {"ok": True}
    assert _wait(lambda: not term.busy)
    assert "2!\n" in "".join(c["t"] for c in term.read()["chunks"])
    assert call("/answer", {"text": "x"})[1] == {"ok": False}   # prompt yokken


def test_hata_ve_exit_sunucuyu_dusurmez(srv):
    term, call, _ = srv
    call("/run", {"cmd": "hata"})
    assert _wait(lambda: not term.busy)
    call("/run", {"cmd": "cik"})
    assert _wait(lambda: not term.busy and "çıkış" in "".join(c["t"] for c in term.read()["chunks"]))
    txt = "".join(c["t"] for c in term.read()["chunks"])
    assert "patladi" in txt
    assert call("/run", {"cmd": "yine"})[0] == 200


def _raw(base, path, headers=None):
    """Yönlendirme TAKİP ETMEYEN GET → (status, headers, body)."""
    host, port = base.replace("http://", "").split(":")
    c = http.client.HTTPConnection(host, int(port))
    c.request("GET", path, headers=headers or {})
    r = c.getresponse()
    return r.status, dict(r.getheaders()), r.read().decode("utf-8", "replace")


@pytest.fixture
def fakepage(monkeypatch):
    from tools import beyin_graph as B
    monkeypatch.setattr(B, "render", lambda data, live=False: "<html><body><canvas id='beyin'></canvas></body></html>")
    monkeypatch.setattr(B, "_events", lambda: [{"kind": "tool", "name": "x", "ts": 1}])
    monkeypatch.setattr(B, "read_traces", lambda limit=40: [])


def test_sayfa_yetkisiz_403_ilk_acilista_cerez_ve_302(srv, fakepage):
    _, call, _ = srv
    st, _, body = _raw(call.base, "/")
    assert st == 403 and "Yetki gerekli" in body
    st, hd, _ = _raw(call.base, "/?k=yanlis")
    assert st == 403
    st, hd, _ = _raw(call.base, "/?k=" + TOKEN)
    assert st == 302 and hd["Location"] == "/"
    ck = hd["Set-Cookie"]
    assert "HttpOnly" in ck and "SameSite=Strict" in ck and TOKEN in ck


def test_cerezle_beyin_sayfasi_ve_cekmece_birlikte(srv, fakepage):
    _, call, _ = srv
    cookie = {"Cookie": "los_k=" + TOKEN}
    st, _, html = _raw(call.base, "/", cookie)
    assert st == 200 and "id='beyin'" in html and 'id="wt-sheet"' in html and "/out?since=" in html
    assert html.index("wt-sheet") < html.rindex("</body>")
    st, _, js = _raw(call.base, "/events.json", cookie)           # beyin ucu aynı sunucuda
    assert st == 200 and json.loads(js)["events"][0]["name"] == "x"
    assert _raw(call.base, "/events.json")[0] == 403               # çerezsiz kapalı
    assert _raw(call.base, "/events.json", {"Cookie": "los_k=bozuk"})[0] == 403
    assert _raw(call.base, "/out?since=0", cookie)[0] == 200


def test_cerezle_post_ve_hostsuz_yasak(srv):
    term, call, _ = srv
    req = urllib.request.Request(call.base + "/run", data=b'{"cmd":"c1"}',
                                 headers={"Cookie": "los_k=" + TOKEN, "Content-Type": "application/json"})
    assert urllib.request.urlopen(req).status == 200
    assert _wait(lambda: not term.busy and term.read()["chunks"])
    bad = urllib.request.Request(call.base + "/run", data=b'{"cmd":"c2"}',
                                 headers={"Cookie": "los_k=" + TOKEN, "Content-Type": "application/json",
                                          "Host": "evil.com"})
    with pytest.raises(urllib.error.HTTPError) as e:
        urllib.request.urlopen(bad)
    assert e.value.code == 403
