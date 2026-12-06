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
    st, _, plain = _raw(call.base, "/", cookie)                   # varsayılan: eski sohbet paneli, çekmece YOK
    assert st == 200 and "id='beyin'" in plain and 'id="wt-sheet"' not in plain
    st, _, html = _raw(call.base, "/?t=1", cookie)                # ?t=1: ham terminal çekmecesi de
    assert st == 200 and "id='beyin'" in html and 'id="wt-sheet"' in html and "/out?since=" in html
    assert html.index("wt-sheet") < html.rindex("</body>")
    assert 'id="wt-health"' in html and "/health" in html         # çekmece header'ında canlı durum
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


# ---------- canlı git bağlantısı ----------
def test_wrap_execute_gorev_sonrasi_log_ve_sync():
    t, logs, syncs = w.Term(), [], []
    ex = w.wrap_execute(lambda tm, c: tm.write("iş\n"),
                        sync=lambda m: syncs.append(m) or {"action": "pushed", "msg": "canlı: abc"},
                        log=lambda c, ok, n="": logs.append((c, ok, n)))
    ex(t, "bir görev")
    txt = "".join(c["t"] for c in t.read()["chunks"])
    assert logs == [("bir görev", True, "")] and syncs == ["bir görev"] and "🔄 git: canlı: abc" in txt


def test_wrap_execute_hata_ve_iptalde_de_senkronlar_istisnayi_iletir():
    t, logs, syncs = w.Term(), [], []

    def boom(tm, c):
        raise KeyboardInterrupt

    ex = w.wrap_execute(boom, sync=lambda m: syncs.append(m) or {"action": "nochange", "msg": ""},
                        log=lambda c, ok, n="": logs.append((ok, n)))
    with pytest.raises(KeyboardInterrupt):
        ex(t, "uzun is")
    assert logs == [(False, "KeyboardInterrupt")] and syncs == ["uzun is"]
    assert "🔄" not in "".join(c["t"] for c in t.read()["chunks"])      # nochange sessiz


def test_wrap_execute_slash_komut_loglanmaz_sync_hatasi_dusurmez():
    t, logs = w.Term(), []

    def bad_sync(m):
        raise RuntimeError("ağ yok")

    ex = w.wrap_execute(lambda tm, c: None, sync=bad_sync, log=lambda *a: logs.append(a))
    ex(t, "/durum")
    assert logs == [] and "git hata: ağ yok" in "".join(c["t"] for c in t.read()["chunks"])


def test_main_env_tokeni_dosyaya_yazar_ve_envden_siler(tmp_path, monkeypatch):
    """Regresyon: token() env'den okununca 'zaten kayıtlı' sanılıp dosyaya yazılmıyordu."""
    import os
    from agent import livesync as LS
    from config import CONFIG
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setenv("GH_TOKEN", "ghp_" + "B" * 36)
    monkeypatch.delenv("GITHUB_TOKEN", raising=False)  # token() yedeği; host env sızmasın
    env_tok = os.environ.get("GH_TOKEN")
    if env_tok:                                    # main()'deki blokla aynı mantık
        LS.save_token(env_tok)
    os.environ.pop("GH_TOKEN", None)
    assert LS.token() == "ghp_" + "B" * 36         # env yok, dosyadan geliyor


def test_health_yetkisiz_acik(srv):
    """/health token olmadan 200 döner (supervisor/izleyici); sır içermez."""
    term, call, _ = srv
    req = urllib.request.Request(call.base + "/health", method="GET")  # X-K YOK
    with urllib.request.urlopen(req) as r:
        assert r.status == 200
        d = json.loads(r.read())
    assert d["ok"] is True and d["busy"] is False and "uptime_s" in d
    assert d["prompt"] is False
    assert not any(k in json.dumps(d).lower() for k in ("token", "secret", "ghp_"))


def test_cam_foto_servisi_ve_traversal(srv, monkeypatch, tmp_path):
    """/cam/<los_*.jpg> authed olarak jpeg döner; dizin-aşımı (../) engellenir."""
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    cam = tmp_path / "live" / "cam"
    cam.mkdir(parents=True)
    (cam / "los_1.jpg").write_bytes(b"\xff\xd8\xff\xe0JPEG")
    term, call, _ = srv

    def get(path):
        req = urllib.request.Request(call.base + path, headers={"X-K": TOKEN}, method="GET")
        try:
            with urllib.request.urlopen(req) as r:
                return r.status, r.headers.get("Content-Type"), r.read()
        except urllib.error.HTTPError as e:
            return e.code, None, b""
    st, ct, body = get("/cam/los_1.jpg")
    assert st == 200 and ct == "image/jpeg" and body.startswith(b"\xff\xd8")
    st2, _, _ = get("/cam/los_yok.jpg")                       # olmayan -> 404
    assert st2 == 404
    st3, _, _ = get("/cam/..%2f..%2fsecret.txt")              # traversal -> basename -> 404
    assert st3 == 404


def test_goru_ve_oku_uclari(srv, monkeypatch):
    """/goru -> goru_anlat, /oku -> goru_oku; {ok,text} döner, file iletilir."""
    from tools import goruntu as G
    gelen = {}
    monkeypatch.setattr(G, "goru_anlat", lambda d="", s="": gelen.update(anlat=(d, s)) or "bir oda görüyorum")
    monkeypatch.setattr(G, "goru_oku", lambda d="": gelen.update(oku=d) or "MERHABA")
    _, call, _ = srv
    st, d = call("/goru", {"file": "los_9.jpg", "soru": "ne var?"})
    assert st == 200 and d["ok"] is True and d["text"] == "bir oda görüyorum"
    assert gelen["anlat"] == ("los_9.jpg", "ne var?")
    st, d = call("/oku", {"file": "los_9.jpg"})
    assert st == 200 and d["text"] == "MERHABA" and gelen["oku"] == "los_9.jpg"


def test_goru_yetkisiz_403(srv):
    """Token olmadan /goru kapalı."""
    _, call, _ = srv
    st, _ = call("/goru", {"file": "x"}, token="yanlis")
    assert st == 403


def test_health_mesgulken_busy(srv):
    """Görev çalışırken /health busy=true gösterir."""
    term, call, _ = srv
    call("/run", {"cmd": "bekle"})
    assert _wait(lambda: term.busy)
    req = urllib.request.Request(call.base + "/health", method="GET")
    with urllib.request.urlopen(req) as r:
        d = json.loads(r.read())
    assert d["busy"] is True


def test_health_fonksiyonu_dogrudan():
    """health() sır sızdırmaz, anahtarlar sabit."""
    d = w.health(w.Term())
    assert set(d) >= {"ok", "busy", "prompt", "branch", "head", "uptime_s"}
    assert d["ok"] is True and isinstance(d["uptime_s"], int)


def test_ask_ajana_gider_ndjson():
    """Beyin sohbeti /ask -> ajan yürütücüsü; çıktı NDJSON akar, yetkisiz istek 403."""
    import json, threading, urllib.request
    from agent import webterm as W
    term = W.Term()
    srv = W.make_server(term, lambda t, cmd: t.write("ajan: " + cmd[-8:] + "\n"), "tok-0123456789abcdef", 0)
    port = srv.server_address[1]
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        def post(h):
            rq = urllib.request.Request("http://127.0.0.1:%d/ask" % port, json.dumps({"q": "selam!!", "stream": True}).encode(),
                                        dict({"Content-Type": "application/json"}, **h))
            return urllib.request.urlopen(rq, timeout=10)
        try:
            post({})
            assert False
        except urllib.error.HTTPError as e:
            assert e.code == 403
        lines = [json.loads(l) for l in post({"X-K": "tok-0123456789abcdef"}).read().decode().splitlines() if l.strip()]
        assert any("selam!!" in l.get("t", "") for l in lines) and lines[-1]["done"] and "selam!!" in lines[-1]["clean"]
    finally:
        srv.shutdown()


def test_chat_log_redakte_ve_sinirli(tmp_path):
    import json
    from agent import webterm as W
    p = tmp_path / "chat.jsonl"
    for i in range(5):
        W.chat_log("soru %d ghp_abcdefghijklmnop1234" % i, "yanıt", path=p, keep=3)
    rows = [json.loads(l) for l in p.read_text().splitlines()]
    assert len(rows) == 3 and rows[-1]["q"].startswith("soru 4") and "ghp_abcdef" not in p.read_text()


def test_say_kanali(tmp_path, monkeypatch):
    import json
    from tools import beyin_graph as B
    (tmp_path / "reports").mkdir()
    monkeypatch.setattr(B, "ROOT", tmp_path)
    assert B._say() == []
    (tmp_path / "reports" / "claude_say.json").write_text(json.dumps({"msgs": [
        {"id": str(i), "ts": 1, "text": "m%d" % i, "focus": ["nokta:x"]} for i in range(7)]}))
    s = B._say()
    assert [m["id"] for m in s] == ["2", "3", "4", "5", "6"] and s[0]["focus"] == ["nokta:x"]


def test_kalici_gecmis_yeniden_baslatmada_yuklenir(tmp_path):
    p = str(tmp_path / "state" / "h.jsonl")
    t1 = w.Term(path=p)
    t1.write("bir\n")
    t1.write("iki ✓\n")
    t2 = w.Term(path=p)                       # "yeniden başlatma"
    d = t2.read(0)
    assert [c["t"] for c in d["chunks"]] == ["bir\n", "iki ✓\n"]
    t2.write("uc\n")
    assert t2.read(2)["chunks"] == [{"i": 3, "t": "uc\n"}]    # id'ler kaldığı yerden devam eder


def test_kalici_gecmis_bozuk_satir_ve_sinir(tmp_path, monkeypatch):
    p = tmp_path / "h.jsonl"
    p.write_text('{"i":1,"t":"a"}\nBOZUK\n{"i":"x"}\n{"i":2,"t":"b"}\n', encoding="utf-8")
    t = w.Term(path=str(p))
    assert [c["t"] for c in t.read(0)["chunks"]] == ["a", "b"]
    monkeypatch.setattr(w, "MAX_BUF", 10)
    t3 = w.Term(path=str(tmp_path / "r.jsonl"))
    for _ in range(40):
        t3.write("xxxx")
    n = len((tmp_path / "r.jsonl").read_text(encoding="utf-8").splitlines())
    assert n < 40                                            # dosya sınırsız büyümez (döndürüldü)
    assert Term_size_ok(t3)


def Term_size_ok(t):
    return t._size <= w.MAX_BUF + 4


def test_kalici_gecmis_kapaliyken_dosya_yazmaz(tmp_path):
    t = w.Term()
    t.write("x")
    assert not list(tmp_path.iterdir())


_BOX = ("┌──────┐\n│ 🤔 Ne yapayım?                  │\n├──────┤\n"
        "│ [1] Devam et  — hızlı           │\n│ [2] Bilgi ver                   │\n│ [3] Bitir                       │\n└──────┘\n")


def test_parse_options_kutudan_etiket_ve_son_kutu():
    assert w.parse_options(_BOX) == [{"n": 1, "label": "Devam et"}, {"n": 2, "label": "Bilgi ver"}, {"n": 3, "label": "Bitir"}]
    eski = "│ [1] Eski a │\n│ [2] Eski b │\n│ [3] Eski c │\n"
    assert [o["label"] for o in w.parse_options(eski + _BOX)] == ["Devam et", "Bilgi ver", "Bitir"]
    assert w.parse_options("sıradan çıktı\n[x] değil\n") == []


def test_ask_secenekleri_okumaya_koyar_ve_yanitta_temizler():
    t = w.Term()

    def fn(term):
        term.write(_BOX)
        term.result = __import__("builtins").input("Seçim (sayı veya serbest metin): ")
    t.start(fn)
    assert _wait(lambda: t.prompt is not None)
    d = t.read(0)
    assert [o["n"] for o in d["options"]] == [1, 2, 3]
    assert t.answer("2")
    assert _wait(lambda: not t.busy)
    assert t.result == "2"
    assert t.read(0)["options"] == []                      # prompt bitti → düğme yok


def test_ask_secenek_olmayan_prompt_duz_kalir():
    t = w.Term()
    t.start(lambda term: __import__("builtins").input("Bilgi (tek satır): "))
    assert _wait(lambda: t.prompt is not None)
    assert t.read(0)["options"] == []
    t.answer("x")
    assert _wait(lambda: not t.busy)


def test_durdur_engelleyici_alt_sureci_oldurur():
    import subprocess
    t = w.Term()
    w.install_child_tracking(t)
    try:
        t.start(lambda term: subprocess.run(["sleep", "30"]))
        assert _wait(lambda: len(t._kids) == 1)
        t0 = time.time()
        assert t.stop()
        assert _wait(lambda: not t.busy, 5)
        assert time.time() - t0 < 5                         # 30 sn beklemedi
        assert "iptal" in "".join(c["t"] for c in t.read(0)["chunks"])
    finally:
        w.uninstall_child_tracking()


def test_cocuk_izleme_baska_is_parcacigini_izlemez():
    import subprocess
    t = w.Term()
    w.install_child_tracking(t)
    try:
        ev = threading.Event()
        t.start(lambda term: ev.wait(3))
        assert _wait(lambda: t.busy)
        p = subprocess.Popen(["sleep", "1"])               # ana iş parçacığı = izleyici gibi → izlenmez
        assert t._kids == []
        p.wait()
        ev.set()
        assert _wait(lambda: not t.busy)
    finally:
        w.uninstall_child_tracking()
    import subprocess as sp
    assert sp.Popen.__name__ == "Popen"                    # geri yüklendi


def test_ask_soru_cekmecede_gorunur_ve_secenekler_akar():
    """Sohbetten gelen soru terminal tamponuna '💬' satırı olarak düşer; seçenekli ask_user NDJSON'a 'options' olarak akar."""
    import builtins
    from agent import webterm as W
    term = W.Term()

    def execute(t, cmd):
        t.write(_BOX)
        t.result = builtins.input("Seçim (sayı veya serbest metin): ")
    out, got = [], {}

    def run():
        for k, v in W.agent_ask(term, execute, "merhaba dunya"):
            out.append((k, v))
    th = threading.Thread(target=run, daemon=True)
    th.start()
    assert _wait(lambda: any(k == "o" for k, _ in out))
    assert [o["n"] for o in dict(out)["o"]] == [1, 2, 3]
    assert term.answer("3")
    th.join(5)
    assert out[-1] == ("t", "3")
    assert "💬 merhaba dunya" in "".join(c["t"] for c in term.read(0)["chunks"])


def test_ask_mesgulken_soruyu_tampona_yazmaz(monkeypatch):
    from agent import webterm as W
    monkeypatch.setenv("LOS_ASK_ACTIONS", "0")   # yerel-yol guard'ını test et (Actions kapalı)
    term = W.Term()
    ev = threading.Event()
    term.start(lambda t: ev.wait(3))
    assert _wait(lambda: term.busy)
    with pytest.raises(ValueError):
        next(W.agent_ask(term, lambda t, c: None, "x"))
    assert "💬" not in "".join(c["t"] for c in term.read(0)["chunks"])
    ev.set()


def test_needs_actions_escalation():
    """Yerel-önce routing: yalnız tarayıcı/Actions İHTİYACI ya da yerel LLM yoksa tırman."""
    e = w._needs_actions_escalation
    assert e("## İHTİYAÇ: JS gerektiriyor → GitHub Actions'ta çalıştır (Playwright var)")
    assert e("tarayıcı burada çalışmıyor; Actions'ta çalıştır")
    assert e("yedek sağlayıcı yok, boş yanıt")
    # normal başarılı yerel sonuç -> tırmanma YOK (hızlı kalır, adımlar görünür)
    assert not e("İstanbul-İzmir en ucuz uçuş: 950 TL. İşte liste...")
    assert not e("dosya oluşturuldu, içine merhaba yazıldı")
    assert not e("")
