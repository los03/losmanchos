"""agent/webterm.py: tampon, Tee, token/Host denetimi, çalıştır/yanıt/durdur akışı."""
import json
import sys
import threading
import time
import urllib.error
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


def test_sayfa_acilir(srv):
    _, call, _ = srv
    r = urllib.request.urlopen(call.base + "/")
    html = r.read().decode()
    assert r.status == 200 and "/out?since=" in html and "X-K" in html and "prefers-color-scheme" in html
