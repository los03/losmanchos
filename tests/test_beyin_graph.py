import json
from tools import beyin_graph as bg


def test_build_dugum_sinaps_ve_arac(tmp_path):
    d = bg.build(prev_path=tmp_path / "yok.json")
    ids = {n["id"] for n in d["nodes"]}
    assert "agent.loop" in ids and "ext:LLM" in ids and "ext:KULLANICI" in ids
    assert d["stats"]["tools"] > 10
    assert all(e["s"] in ids and e["t"] in ids for e in d["edges"])
    assert d["stats"]["born_nodes"] == 0  # ilk koşuda "yeni" yok


def test_yeni_sinaps_dogar(tmp_path):
    d1 = bg.build(prev_path=tmp_path / "yok.json")
    prev = dict(d1, edges=d1["edges"][:-3], nodes=d1["nodes"][:-1])
    p = tmp_path / "prev.json"
    p.write_text(json.dumps(prev), encoding="utf-8")
    d2 = bg.build(prev_path=p)
    assert d2["stats"]["born_edges"] == 3 and d2["stats"]["born_nodes"] == 1


def test_sinyal_metin_sizdirmaz(tmp_path, monkeypatch):
    (tmp_path / "state").mkdir()
    sir = "ghp_" + "A" * 30
    (tmp_path / "state" / "traces.jsonl").write_text(json.dumps(
        {"kind": "call", "ts": "t", "purpose": "chat", "model": "m", "prompt": sir, "system": "s", "response": "r" * 7, "secs": 1.5, "ok": True}) + "\n")
    monkeypatch.setattr(bg, "ROOT", tmp_path)
    s = bg.read_traces()
    assert s[0]["in"] == len(sir) + 1 and s[0]["out"] == 7
    assert sir not in json.dumps(s)


def test_render_gomulu_veri():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"})
    assert "/*DATA*/null" not in html and "const LIVE=false" in html


def test_olay_gunlugu_arac_cagrisi(tmp_path, monkeypatch):
    from tools import beyin_events as be
    monkeypatch.setattr(be, "ROOT", tmp_path)
    be.log("tool", name="read_file", ok=True, secs=0.1, gizli=["liste-yazilmaz"])
    ev = be.read()
    assert ev[0]["name"] == "read_file" and "gizli" not in ev[0]
    monkeypatch.setenv("LOS_BEYIN", "0")
    be.log("tool", name="x")
    assert len(be.read()) == 1


def test_registry_cagri_olay_yazar(tmp_path, monkeypatch):
    from tools import beyin_events as be
    from tools.registry import ToolRegistry
    monkeypatch.setattr(be, "ROOT", tmp_path)
    r = ToolRegistry()
    name = next(t["name"] for t in r.list_tools(respect_toolsets=False) if t["name"] == "list_skills")
    r.call(name)
    assert any(e.get("name") == name for e in be.read())


def _srv(monkeypatch):
    import threading
    from http.server import HTTPServer
    import http.server
    holder = {}
    orig = HTTPServer

    class S(orig):
        def __init__(self, addr, h):
            super().__init__(("127.0.0.1", 0), h)
            holder["s"] = self
    monkeypatch.setattr(http.server, "HTTPServer", S)
    t = threading.Thread(target=bg.serve, args=(0,), daemon=True)
    t.start()
    import time
    for _ in range(50):
        if "s" in holder:
            break
        time.sleep(0.05)
    return holder["s"]


def test_serve_ask_task_ve_guvenlik(monkeypatch):
    import http.client
    monkeypatch.setattr(bg, "answer", lambda q, h=None: "yanit:" + q)
    monkeypatch.setattr(bg, "add_task", lambda t: "abc123")
    s = _srv(monkeypatch)
    port = s.server_address[1]

    def req(method, path, body=None, host="127.0.0.1", ct="application/json"):
        c = http.client.HTTPConnection("127.0.0.1", port)
        c.request(method, path, body=json.dumps(body) if body is not None else None,
                  headers={"Host": host, "Content-Type": ct})
        r = c.getresponse()
        return r.status, r.read().decode()
    assert req("POST", "/ask", {"q": "selam"}) == (200, json.dumps({"text": "yanit:selam"}, ensure_ascii=False))
    assert json.loads(req("POST", "/task", {"text": "x"})[1]) == {"id": "abc123"}
    assert req("POST", "/ask", {"q": "a"}, host="evil.com")[0] == 403
    assert req("POST", "/ask", {"q": "a"}, ct="text/plain")[0] == 403
    assert req("POST", "/ask", {"q": " "})[0] == 400
    assert req("GET", "/data.json")[0] == 200
    s.shutdown()


def _board(tmp_path, monkeypatch, evs):
    (tmp_path / "board").mkdir()
    (tmp_path / "board" / "events.jsonl").write_text("\n".join(json.dumps(e) for e in evs) + "\n", encoding="utf-8")
    monkeypatch.setattr(bg, "ROOT", tmp_path)


def test_agents_kim_ne_yapiyor(tmp_path, monkeypatch):
    import datetime as dt
    now = dt.datetime.now(dt.timezone.utc)
    ts = lambda m: (now - dt.timedelta(minutes=m)).isoformat()
    _board(tmp_path, monkeypatch, [
        {"ts": ts(50), "ev": "add", "id": "t1", "who": "x", "text": "bir"},
        {"ts": ts(49), "ev": "claim", "id": "t1", "who": "termux-h-1"},       # 45 dk'dan eski -> düşer
        {"ts": ts(9), "ev": "add", "id": "t2", "who": "x", "text": "iki " * 40},
        {"ts": ts(8), "ev": "claim", "id": "t2", "who": "actions-7"},          # sürüyor
        {"ts": ts(7), "ev": "add", "id": "t3", "who": "x", "text": "uc"},
        {"ts": ts(6), "ev": "claim", "id": "t3", "who": "claude-1"},
        {"ts": ts(5), "ev": "done", "id": "t3", "who": "claude-1"},            # bitti -> boşta
    ])
    a = bg._agents()
    assert set(a) == {"actions"} and a["actions"]["id"] == "t2" and len(a["actions"]["text"]) <= 60


def test_build_ajan_dugumleri_ve_json_serilesir(tmp_path):
    d = bg.build(prev_path=tmp_path / "yok.json")
    ids = {n["id"] for n in d["nodes"]}
    assert {"ajan:actions", "ajan:termux", "ajan:claude"} <= ids
    assert any(e["s"] == "ajan:actions" and e["t"] == "agent.autopilot" for e in d["edges"])
    assert isinstance(d["agents"], dict) and json.dumps(d)


def test_sayfada_noron_ve_akis_var():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"}, live=True)
    for k in ("function fire(", "function arrive(", 'id="feed"', "dinlenme", "onData(d,first)"):
        assert k in html


def test_sayfada_renk_sekil_ve_kapanir_sohbet():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"})
    for k in ('const FIX={"ext:KULLANICI"', "function shp(", 'id="dock"', ".dock.min .msgs", 'mk("set:"'):
        assert k in html, k


def test_mod_of_yol_eslestirme():
    assert bg._mod_of("agent/loop.py") == "agent.loop" and bg._mod_of("tools/x.py") == "tools.x"
    assert bg._mod_of("losmanchos.py") == "losmanchos" and bg._mod_of("config.py") == "config"
    assert bg._mod_of("tests/test_a.py") is None and bg._mod_of("README.md") is None and bg._mod_of("agent/sub/y.py") is None


def test_changes_kirli_ve_commit(tmp_path, monkeypatch):
    import subprocess

    def g(*a):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=tmp_path, check=True, capture_output=True)
    g("init", "-q", "-b", "main")
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent" / "loop.py").write_text("a\nb\nc\n", encoding="utf-8")
    g("add", "-A")
    g("commit", "-q", "-m", "ilk")
    (tmp_path / "board").mkdir()
    (tmp_path / "board" / "x").write_text("1", encoding="utf-8")
    g("add", "-A")
    g("commit", "-q", "-m", "board: otomatik")            # gürültü: akışa girmez
    (tmp_path / "agent" / "loop.py").write_text("a\nB\nc\nd\ne\n", encoding="utf-8")   # +3 -1
    (tmp_path / "agent" / "yeni.py").write_text("x\ny\n", encoding="utf-8")            # untracked +2
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "gizli.json").write_text("{}", encoding="utf-8")             # state/ yok sayılır
    monkeypatch.setattr(bg, "ROOT", tmp_path)
    ch = bg._changes()
    dirty = {d["f"]: d for d in ch["dirty"]}
    assert dirty["agent/loop.py"]["m"] == "agent.loop" and (dirty["agent/loop.py"]["add"], dirty["agent/loop.py"]["del"]) == (3, 1)
    assert dirty["agent/yeni.py"]["add"] == 2 and "state/gizli.json" not in dirty
    assert [c["s"] for c in ch["commits"]] == ["ilk"] and ch["commits"][0]["files"][0]["m"] == "agent.loop"
    assert "B" not in json.dumps(ch) and "gizli" not in json.dumps(ch)                  # içerik sızmaz


def test_build_changes_ve_git_nodu(tmp_path):
    d = bg.build(prev_path=tmp_path / "yok.json")
    assert "ext:GIT" in {n["id"] for n in d["nodes"]} and set(d["changes"]) == {"dirty", "commits"}


def test_sayfada_degisiklik_akisi_var():
    html = bg.render({"nodes": [], "edges": [], "signals": [], "stats": {}, "generated": "x"})
    for k in ("function onChanges(", "function editFx(", "function commitFx(", "uzun akış", "n.dirty"):
        assert k in html, k


def _req(port, method, path, body=None):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port)
    c.request(method, path, body=json.dumps(body) if body is not None else None,
              headers={"Host": "127.0.0.1", "Content-Type": "application/json"})
    r = c.getresponse()
    return r.status, r.read().decode()


def test_serve_akisli_ask_ve_events(monkeypatch):
    monkeypatch.setattr(bg, "answer_stream", lambda q, h=None, n=None: iter(["merhaba ", "agent.loop bakar"]))
    s = _srv(monkeypatch)
    port = s.server_address[1]
    st, body = _req(port, "POST", "/ask", {"q": "selam", "stream": True, "node": "agent.loop"})
    lines = [json.loads(l) for l in body.splitlines() if l.strip()]
    assert st == 200
    assert [l["t"] for l in lines if "t" in l] == ["merhaba ", "agent.loop bakar"]
    assert lines[-1]["done"] is True and "agent.loop" in lines[-1]["nodes"]
    st, body = _req(port, "GET", "/events.json")
    d = json.loads(body)
    assert st == 200 and set(d) == {"events", "signals"}
    s.shutdown()


def test_serve_akisli_ask_hata(monkeypatch):
    def boom(q, h=None, n=None):
        yield "kismi"
        raise ValueError("LLM hatası: x")
    monkeypatch.setattr(bg, "answer_stream", boom)
    s = _srv(monkeypatch)
    _, body = _req(s.server_address[1], "POST", "/ask", {"q": "a", "stream": True})
    last = json.loads(body.splitlines()[-1])
    assert last == {"error": "LLM hatası: x"}
    s.shutdown()


def test_mentions_ve_node_ctx():
    nodes = [{"id": "agent.loop", "kind": "mod"}, {"id": "tools.net", "kind": "mod"},
             {"id": "tool:read_file", "kind": "tool"}, {"id": "ext:LLM", "kind": "ext"}]
    got = bg._mentions("agent.loop read_file çağırır, net.py ise başka; LLM geçti", nodes)
    assert got == ["agent.loop", "tools.net", "tool:read_file"]  # 'net.py' -> tools.net; ext düğümler (LLM) hiç eşleşmez
    assert "agent.loop" in bg._node_ctx("agent.loop")
    assert bg._node_ctx("yok.boyle.dugum") is not None


def test_tools_info_onbellek_ve_yeni_arac_imzasi():
    a = bg.tools_info()
    assert a and bg.tools_info() is a  # imza aynı -> registry yeniden yüklenmez


def test_sayfada_dogum_surukle_akis():
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    for k in ("birthFx", "yeni nöron", "yeni sinaps", "kaldırıldı", "liveStream", "mentionFx", "stream:true",
              "/events.json", "drag=", "Bunu sor", "add_node", "remove_node", "noktalar", "dynCol", "poly("):
        assert k in h, k


def test_template_etiket_cakisma_ve_tema():
    """B: etiket çakışma önleme (öncelikli yerleştirme) + elle açık/koyu tema toggle."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert "labelQ" in h and "labelQ.sort" in h          # etiketler öncelikle yerleştirilir
    assert "L.pri<2)continue" in h                        # düşük öncelikli çakışan etiket atlanır
    assert "data-theme" in h and 'id="th"' in h           # elle tema
    assert "html[data-theme=light]" in h and "html[data-theme=dark]" in h
    assert "localStorage" in h and "applyTheme" in h


def test_template_komut_paleti():
    """C: klavye komut-paleti / hızlı düğüm arama (/ veya Ctrl-K, ↑↓/⏎, focusNode)."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert 'id="pal"' in h and 'id="palq"' in h and 'id="pk"' in h
    assert "function palRender" in h and "function palGo" in h
    assert 'e.key==="/"' in h and 'e.key==="k"' in h          # / ve Ctrl/Cmd-K açar
    assert "ArrowDown" in h and "ArrowUp" in h and "palGo(palList[palSel])" in h


def test_template_topluluk_kumeleme():
    """A: etiket-yayılımı ile veri-güdümlü topluluklar + ⚙ topluluk toggle (haleler)."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert "function computeComm" in h and "n.comm" in h
    assert "commMode" in h and "◉ topluluk" in h
    assert "commColor" in h and "küme " in h               # topluluk modunda hale rengi/etiketi


def test_template_zaman_tuneli_replay():
    """D: kalıcı zaman tüneli (HIST) + son olayları tekrar oynatma (REC/replay)."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert "HIST.push" in h and "function renderTL" in h and 'id="tl"' in h and 'id="btl"' in h
    assert "function replay" in h and "REC.push" in h and "replaying" in h
    assert "tekrar oynat" in h


def test_template_saglik_kararlilik():
    """E: header'da kararlılık skoru (son çağrı başarı oranı) + LIVE'da /health uptime."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert 'id="hp"' in h and "function stability" in h and "function healthChip" in h
    assert "/health" in h and "uptime_s" in h
    assert ".warn{" in h                                    # düşük kararlılıkta kırmızı


def test_template_evrim_paneli():
    """Evrim izleme: header 🧬 nesil rozeti + evrim paneli + canlı akışta yeni basamak."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert 'id="ev"' in h and 'id="evp"' in h and 'id="bev"' in h
    assert "function renderEvrim" in h and "function updateEv" in h
    assert "DATA.evrim" in h and "nesil " in h


def test_template_evrim_trend_ve_isik():
    """BEYIN-V11: nesil trendi sparkline + yeşil-seri rozeti + her yeni basamakta ilgili düğüme ışık."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert "function evrimSpark" in h and "function evrimStreak" in h
    assert "🟢" in h                                         # yeşil-seri rozeti
    assert 'fire("agent.idle_evolve"' in h                    # yeni evrim basamağı -> düğüm ışığı
    assert 'bfs("agent.idle_evolve","agent.autopilot")' in h   # evrim -> otopilot akışına ışın


def test_build_evrim_anahtari(monkeypatch, tmp_path):
    """build() 'evrim' (nesil + basamaklar) içerir; günlük yoksa gen=0."""
    from tools import beyin_graph as B
    monkeypatch.setattr(B, "ROOT", tmp_path)
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    e = B._evrim()
    assert "gen" in e and "steps" in e and e["gen"] == 0


def test_template_ortam_paneli_ve_esc():
    """Ortam/yetenek paneli (nerede/ne yapabilirim) + esc() HTML-escape tanımlı (gizli bug fix)."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert 'id="ort"' in h and 'id="ortp"' in h and 'id="bort"' in h
    assert "function renderOrtam" in h and "function updateOrt" in h
    assert "DATA.ortam" in h and "kamera = görme" in h          # kamera->görme ibaresi
    assert "const esc=" in h                                     # esc artık tanımlı


def test_build_ortam_anahtari():
    """build() 'ortam' (canlı sonda) içerir; venue dolu."""
    from tools import beyin_graph as B
    o = B._ortam()
    assert "venue" in o


def test_template_kapasite_orgu_paneli():
    """Yetenek örgüsü UI: diğer yüzeyler + veri yolu son istekler (DATA.kapasite)."""
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert "DATA.kapasite" in h and "diğer yüzeyler" in h and "veri yolu" in h


def test_build_kapasite_anahtari():
    """build() 'kapasite' (örgü: venues + bus) içerir."""
    from tools import beyin_graph as B
    k = B._kapasite()
    assert "venues" in k and "bus" in k


def test_build_cam_ve_template_widget():
    """Kamera: build()['cam']={latest,list} + sayfada sürüklenebilir kare + çek/büyüt."""
    from tools import beyin_graph as B
    c = B._cam()
    assert "latest" in c and "list" in c
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert 'id="campanel"' in h and 'id="camimg"' in h and 'id="bcam"' in h
    assert "function updateCam" in h and "/cekfoto" in h and "/cam/" in h
    assert "pointerdown" in h and "pointermove" in h          # sürüklenebilir


def _git_repo(tmp_path, monkeypatch, branch="claude/continue"):
    import subprocess
    subprocess.run(["git", "init", "-q", "-b", branch], cwd=tmp_path, check=True)
    subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", "commit", "-q", "--allow-empty", "-m", "i"], cwd=tmp_path, check=True)
    monkeypatch.setattr(bg, "ROOT", tmp_path)
    monkeypatch.setenv("LOS_BEYIN_PUSH", "0")


def _log(tmp_path):
    import subprocess
    return subprocess.run(["git", "log", "--format=%s"], cwd=tmp_path, capture_output=True, text=True).stdout.splitlines()


def test_custom_set_commit_miras_ve_sil(tmp_path, monkeypatch):
    _git_repo(tmp_path, monkeypatch)
    r = bg.custom_set({"name": "üçgen", "color": "mavi", "note": "x"})
    assert r["committed"] and not r["updated"] and r["node"]["color"] == "#0a84ff"
    r = bg.custom_set({"name": "üçgen", "shape": "üçgen", "glow": True, "colors": ["kırmızı", "#abc", "zzz"]})
    n = r["node"]
    assert r["updated"] and n["shape"] == "triangle" and n["glow"] is True and n["color"] == "#0a84ff" and n["note"] == "x"
    assert n["colors"] == ["#ff453a", "#abc", "#0a84ff"]  # geçersiz renk varsayılana düşer
    assert bg.custom_set({"name": "k", "shape": "uzay"})["node"]["shape"] == "circle"
    assert _log(tmp_path)[:2] == ["beyin: nokta eklendi k", "beyin: nokta güncellendi üçgen"]
    g = bg.custom_remove("nokta:k")
    assert g["removed"] and _log(tmp_path)[0] == "beyin: nokta silindi k"
    for bad in ({"name": " "}, "x", {"name": "a\nb"}):
        try:
            bg.custom_set(bad)
            assert False
        except ValueError:
            pass
    try:
        bg.custom_remove("yok")
        assert False
    except ValueError:
        pass


def test_custom_yanlis_dalda_commit_atmaz(tmp_path, monkeypatch):
    _git_repo(tmp_path, monkeypatch, branch="main")
    r = bg.custom_set({"name": "a"})
    assert r["committed"] is False and "claude/continue" in r["note"]
    assert bg.custom_path().exists() and _log(tmp_path) == ["i"]


def test_custom_yalniz_kendi_dosyasini_commitler(tmp_path, monkeypatch):
    import subprocess
    _git_repo(tmp_path, monkeypatch)
    (tmp_path / "baska.txt").write_text("x")
    subprocess.run(["git", "add", "baska.txt"], cwd=tmp_path, check=True)
    bg.custom_set({"name": "a"})
    files = subprocess.run(["git", "show", "--name-only", "--format=", "HEAD"], cwd=tmp_path, capture_output=True, text=True).stdout.split()
    assert files == ["reports/beyin_custom.json"]


def test_build_ozel_dugum_ve_sinaps(tmp_path, monkeypatch):
    _git_repo(tmp_path, monkeypatch)
    (tmp_path / "agent").mkdir()
    (tmp_path / "agent" / "loop.py").write_text("x = 1\n")
    bg.custom_set({"name": "üçgen", "shape": "triangle", "glow": True, "links": ["agent.loop", "yok.boyle"]})
    d = bg.build(prev_path=tmp_path / "yok.json")
    n = next(n for n in d["nodes"] if n["id"] == "nokta:üçgen")
    assert n["custom"] and n["shape"] == "triangle" and n["glow"] is True
    assert {"s": "nokta:üçgen", "t": "agent.loop", "k": "note"} in d["edges"]
    assert not any(e["t"] == "yok.boyle" for e in d["edges"])
    json.dumps(d)


def test_apply_directives(monkeypatch):
    calls = []
    monkeypatch.setattr(bg, "custom_set", lambda s: calls.append(("set", s)) or {"name": s["name"], "updated": False, "committed": True, "commit": "abc", "pushed": True})
    monkeypatch.setattr(bg, "custom_remove", lambda n: calls.append(("rm", n)) or {"name": n, "committed": False, "note": "x"})
    monkeypatch.setattr(bg, "add_task", lambda t: calls.append(("task", t)) or "id1")
    txt = 'Tamam.\n@@BEYIN {"op":"set","name":"ü","shape":"triangle"}\n@@BEYIN {"op":"remove","name":"k"}\n@@GOREV yeni özellik yaz\n@@BEYIN {bozuk'
    clean, acts = bg._apply_directives(txt)
    assert clean.splitlines() == ["Tamam.", "@@BEYIN {bozuk"] or clean.startswith("Tamam.")
    assert [c[0] for c in calls] == ["set", "rm", "task"] and calls[2][1] == "yeni özellik yaz"
    assert [a["kind"] for a in acts][:3] == ["nokta", "nokta", "gorev"] and all(a["ok"] for a in acts[:3])
    assert not acts[3]["ok"] or acts[3]["kind"] == "beyin"  # bozuk JSON hata olarak döner, çökmez
    assert "commit abc" in acts[0]["text"] and "push ok" in acts[0]["text"]


def test_stream_komut_calistirir(monkeypatch):
    monkeypatch.setattr(bg, "answer_stream", lambda q, h=None, n=None: iter(["Ekledim.\n", '@@BEYIN {"op":"set","name":"z"}\n']))
    monkeypatch.setattr(bg, "custom_set", lambda s: {"name": s["name"], "updated": False, "committed": True, "commit": "c1", "pushed": False, "note": "push yok"})
    s = _srv(monkeypatch)
    _, body = _req(s.server_address[1], "POST", "/ask", {"q": "z ekle", "stream": True})
    done = json.loads(body.splitlines()[-1])
    assert done["done"] and done["clean"] == "Ekledim." and done["actions"][0]["ok"] and "c1" in done["actions"][0]["text"]
    s.shutdown()


def test_sys_yapamam_demez_ve_komut_ogretir():
    assert "@@BEYIN" in bg.SYS and "@@GOREV" in bg.SYS and "yapamam" in bg.SYS


def test_sayfada_komut_sonucu():
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    assert "actFx" in h and "j.actions" in h and "j.clean" in h


# ---------- v6: kaynak etiketi, kullanım sıklığı, token'lı fetch ----------
def test_commit_kaynak_etiketi():
    from tools import beyin_graph as B
    assert B._src_of("live: 3 dosya") == "ajan" and B._src_of("evrim: agent/client.py") == "evrim"
    assert B._src_of("autopilot(#ab): x") == "otopilot" and B._src_of("beyin: nokta") == "claude"


def test_src_of_oto_evrim_gorevi():
    """idle_evolve.tick görevi 'autopilot(#id): [oto-evrim] ...' olarak commit'lenir; 'otopilot' yerine 'evrim' sayılmalı."""
    assert bg._src_of("autopilot(#7f3a): [oto-evrim] method.run icin test ekle") == "evrim"
    assert bg._src_of("AUTOPILOT(#1): [OTO-EVRIM] kucuk iyilestirme") == "evrim"


def test_usage_arac_cagrisi_ve_git_dokunusu(monkeypatch):
    from tools import beyin_graph as B
    from tools import beyin_events as BE
    monkeypatch.setattr(BE, "read", lambda limit=40: [{"kind": "tool", "name": "x"}] * 3 + [{"kind": "llm"}])
    monkeypatch.setattr(B, "tools_info", lambda: [{"name": "x", "file": "tools/foo.py", "set": "s", "doc": ""}])
    monkeypatch.setattr(B, "_git", lambda *a: "agent/loop.py\nagent/loop.py\ntools/foo.py\nREADME.md\n")
    u = B._usage()
    assert u["tool:x"] == 3 and u["tools.foo"] == 3 + 1 and u["agent.loop"] == 2 and "README" not in u


def test_fetcher_token_varsa_authli_git_kullanir(monkeypatch):
    import threading
    from agent import livesync
    from tools import beyin_graph as B
    calls = []
    monkeypatch.setattr(livesync, "token", lambda: "ghp_x")
    monkeypatch.setattr(livesync, "_git", lambda *a, **k: calls.append((a, k)))
    monkeypatch.setattr("time.sleep", lambda s: (_ for _ in ()).throw(SystemExit))
    monkeypatch.delenv("LOS_BEYIN_FETCH", raising=False)
    ths = []
    monkeypatch.setattr(threading.Thread, "start", lambda self: ths.append(self))
    B._start_fetcher(every=1)
    try:
        ths[0].run()
    except SystemExit:
        pass
    assert calls and calls[0][0][:3] == ("fetch", "-q", "origin") and calls[0][1].get("auth") is True


def test_template_v6_isaretleri_ve_js_sozdizimi(tmp_path):
    import re
    import shutil
    import subprocess
    from tools import beyin_graph as B
    html = B.render({"generated": "2026-11-28T00:00:00Z", "nodes": [], "edges": [], "signals": [], "events": [],
                     "board": [], "agents": {}, "changes": {"dirty": [], "commits": []}, "usage": {},
                     "stats": {"nodes": 0, "edges": 0, "tools": 0, "born_nodes": 0, "born_edges": 0}}, live=True)
    for k in ("function recomputeImp", "const RG=", "function tgt(", "function qcurve(", "function drawBrain(", "function grp(", "function renderChg",
              'id="bc"', 'id="chg"', "const SRC=", "SUB=["):
        assert k in html, k
    node = shutil.which("node")
    if node:
        js = re.search(r"<script>(.*?)</script>", html, re.S).group(1)
        f = tmp_path / "p.js"
        f.write_text(js, encoding="utf-8")
        r = subprocess.run([node, "--check", str(f)], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr[:300]


def test_template_gradient_renkleri_gecerli():
    """Regresyon: 3 haneli hex (#999) + alfa eki '#9993a' olur ve addColorStop
    SyntaxError atip cizim dongusunu durdurur (ekran donar, dugum/sinaps gorunmez)."""
    import pathlib
    s = (pathlib.Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert '"#999"' not in s
    assert 'o.c+"3a"' not in s and 'o.c+"00"' not in s
    assert 'ca(o.c,"3a")' in s
    # cizim hatasi dongüyü öldürmemeli
    assert "function frame(ts)" in s and "try{frame(ts)}" in s


def test_activity_ajan_commit_ve_llm_durumu():
    import datetime as dt
    import tools.beyin_graph as bg
    now = dt.datetime(2026, 11, 28, 12, 0, tzinfo=dt.timezone.utc)
    ch = {"commits": [
        {"s": "pulse: beyin aralik aciliyor", "ts": "2026-11-28T11:55:00+00:00", "src": "claude"},
        {"s": "live: gorev", "ts": "2026-11-28T09:00:00+00:00", "src": "ajan"},
    ]}
    sig = [{"ts": now.timestamp() - 30, "ok": False}]
    a = bg._activity({}, ch, sig, now=now)
    assert a["claude"]["on"] and a["claude"]["text"] == "beyin aralik aciliyor"
    assert a["termux"]["on"] is False and a["termux"]["age"] > 100
    assert a["LLM"]["on"] and a["LLM"]["ok"] is False
    # claim (pano) her zaman aktif
    b = bg._activity({"actions": {"id": "x1", "text": "is"}}, {"commits": []}, [], now=now)
    assert b["actions"]["on"] and "x1" in b["actions"]["text"]


def test_pulse_commit_claude_kaynagi():
    import tools.beyin_graph as bg
    assert bg._src_of("pulse: bir sey") == "claude"


def test_template_v9_bulut_ve_belirgin_dugumler():
    import pathlib
    s = (pathlib.Path(__file__).resolve().parent.parent / "tools" / "beyin_template.html").read_text(encoding="utf-8")
    assert "function spr(c)" in s and "drawImage(spr(" in s   # grup bulutu (onbellekli sprite)
    assert "function lab(" in s and "strokeText" in s          # konturlu okunur etiket
    assert 'n.kind==="ext")n.r=' in s and 'n.id==="losmanchos")n.r=34' in s  # ajan/LLM/kullanici/cekirdek buyuk
    assert "n.imp>.5||" not in s                               # etiket yalniz hub/ext/secili


def test_template_v7_parlak_aktif_aralik_token_zaman_yolculugu():
    html = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    for k in ("const SP=1.7;", "function dimK(n)", 'id="tok"', "function tokAdd(", "function scrub(", 'type="range"'):
        assert k in html, k


def test_kod_penceresi_gercek_kaynak():
    ci = bg.code_index()
    m = ci["stage:mesaj"]
    src = open(bg.ROOT / m["f"], encoding="utf-8").read().split("\n")
    assert '_stage("mesaj"' in src[m["h"] - 1]
    assert m["t"].split("\n")[m["h"] - m["a"]].strip() == src[m["h"] - 1].strip()
    h = open(bg.Path(bg.__file__).parent / "beyin_template.html", encoding="utf-8").read()
    for k in ("function codeShow(", 'id="cw"', "/*CODE*/{}"):
        assert k in h, k


def test_render_data_none_canli_mod():
    """webterm _page B.render(None, live=True) cagirir; data=None cokmemeli (Termux 'NoneType has no get' hatasi)."""
    from tools import beyin_graph as B
    assert "<html" in B.render(None, live=True).lower()


def test_arac_olayi_url_temizlenir_sir_sizmaz(tmp_path, monkeypatch):
    from tools.registry import _safe_url
    u = _safe_url({"x": 1, "u": "bak https://user:pw@example.com:8443/a/b.png?token=SIR#frag tamam"})
    assert u == "https://example.com:8443/a/b.png"
    assert "SIR" not in u and "pw" not in u and "frag" not in u
    assert _safe_url({"a": "url yok", "n": 3}) == ""
    assert _safe_url(None) == ""


def test_web_ctx_tetikte_arama_bagsiz_degil(monkeypatch):
    # Beyin sohbeti artık web aracını kullanır: tetik kelimede web_search çağrılır,
    # sonuç prompt'a girer; tetiksizse ağa ÇIKMAZ (boş).
    import agent.web_search as W
    cagri = {"n": 0}

    def fake(q, max_results=3):
        cagri["n"] += 1
        return "### Wikipedia: " + q + "\n- Bir: aciklama"

    monkeypatch.setattr(W, "search_web", fake)
    out = bg._web_ctx("Barış Manço kimdir")
    assert "web_search" in out and "Wikipedia" in out and cagri["n"] == 1

    # tetik kelimesi yok -> ağa çıkmaz
    assert bg._web_ctx("merhaba nasılsın") == "" and cagri["n"] == 1

    # ağ hatası sessiz (boş döner, çökmez)
    monkeypatch.setattr(W, "search_web",
                        lambda q, max_results=3: (_ for _ in ()).throw(OSError("x")))
    assert bg._web_ctx("güncel haber ara") == ""


def test_prompt_web_baglamini_enjekte_eder(monkeypatch):
    import agent.web_search as W
    monkeypatch.setattr(W, "search_web",
                        lambda q, max_results=3: "### Web: " + q + "\n- X: http://y")
    p = bg._prompt("python nedir", hist=None, node=None)
    assert "web_search aracı" in p and "### Web:" in p and "Kullanıcı: python nedir" in p


def test_gate_stats_kapi_nedeni_siniflandirir():
    # #145dd2: evrim turları kapı sonucuna göre sayılır; kaldıysa NEDEN kategorisi çıkar.
    steps = [
        {"action": "done"},
        {"action": "done"},
        {"action": "fail", "msg": "hakem dosyası değişti: guard.py"},
        {"action": "fail", "msg": "test kapısı kırmızı: 1 failed"},
        {"action": "fail", "msg": "değişiklik yok (koşucu çıktısı: ...)"},
        {"action": "fail", "msg": "koşucu başarısız: timeout"},
        {"action": "atla", "msg": "token soğuması"},
    ]
    c = bg._gate_stats(steps)
    assert c["gecti"] == 2 and c["kaldi"] == 4 and c["atlandi"] == 1
    assert c["hakem"] == 1 and c["test"] == 1 and c["degisiklik_yok"] == 1 and c["kosucu"] == 1
    assert bg._gate_stats([])["gecti"] == 0


def test_evrim_stats_alani_verir(monkeypatch):
    import agent.idle_evolve as IE
    steps = [{"action": "done", "gen": 1}, {"action": "fail", "msg": "hakem dosyası değişti"}]
    monkeypatch.setattr(IE, "ledger", lambda limit=40: steps)
    monkeypatch.setattr(IE, "generation", lambda: 1)
    e = bg._evrim()
    assert e["gen"] == 1 and e["stats"]["hakem"] == 1 and e["stats"]["gecti"] == 1
    # hata -> çökmez, boş stats
    monkeypatch.setattr(IE, "ledger", lambda limit=40: (_ for _ in ()).throw(OSError("x")))
    assert bg._evrim()["stats"]["gecti"] == 0


def test_template_evrim_kapi_istatistigi_paneli_var():
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert "E.stats" in html and "kapı reddi" in html and 'id="evstat"' in html


def test_template_ingilizce_kanca_varsayilan_yok_opt_in():
    # Kullanıcı: küre kalsın ama kaplama temiz. İngilizce TikTok kancası artık
    # yalnız ?hook=metin verilince çıkar; etkileşimli yapıt temiz. Watermark korunur.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert "What happens inside an AI's brain when it solves a hard task?" not in html
    assert '/[?&]hook=([^&]+)/.exec(location.search)' in html
    assert "@mindenginecore" in html          # watermark (kullanıcı: kalsın)


def test_template_sohbet_bilgi_paketi_gorunur():
    # Kullanıcı: soru/cevap nöronlar arasında görünür bilgi paketi gibi aksın (gelen+giden).
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    # soru paketi (giden) ve cevap paketi (gelen) pkt bayrağıyla
    assert "pulse(lp,UC,7,0,{pkt:1" in html and "pulse(lp.slice().reverse(),LC,7,0,{pkt:1" in html
    # paket çizimi belirgin: beyaz çekirdek + klasikte de kuyruk + büyük hale
    assert 'if(q.pkt){' in html and 'q.pkt?24:14' in html and "SHORT||q.pkt" in html
    # kullanıcı yön görsün: giden/gelen feed notu
    assert "soru paketi yola çıktı" in html and "cevap paketi döndü" in html


def test_template_resim_ara_temel_sistem_yetenegi():
    # Kullanıcı: 'kim sorarsa sorsun temel sistemden başlasın ve yapabilsin'.
    # Sohbet, temel sistemdeki wikipedia_image/show_image ile AYNI işi yapan resim_ara aracına sahip.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    # araç var ve SYS prompt 'yapamam' demeyi yasaklıyor
    assert 'name:"resim_ara"' in html
    assert "resim_ara araçlarını KULLAN" in html or "resim_ara aracını KULLAN" in html
    assert "ASLA 'yapamam/yapamıyorum' DEME" in html
    # temel sistemle aynı strateji: ara->başlık, REST summary + pageimages, Wikipedia
    assert "function losImgSearch(query)" in html
    assert "api/rest_v1/page/summary/" in html and "prop=pageimages" in html
    assert "function losShowImage(" in html and 'id="imgview"' in html
    # logo/imza/svg eleme + utm temizleme (gerçek fotoğraf gelsin, img yüklensin)
    assert "coat_of_arms" in html and "imza" in html
    assert 'replace(/\\?.*$/,"")' in html


def test_template_yetenek_cipi():
    # Başkalarının self-improving ajanlarından (sia/OpenTracy): benchmark görünürlüğü.
    # Beyin sayfasında '🎯 yetenek' çipi data.yetenek'ten (eval.jsonl) dolar.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert 'id="yt"' in html                                  # çip var
    assert "function updateYt(" in html and "DATA.yetenek" in html
    assert "updateYt()" in html                               # yenilemede çağrılır
    assert "🎯" in html
    # Per-görev regresyon uyarısı: toplam skor yükselse bile önce geçen yetenek
    # gerilerse çipte ⚠ + 'warn' sınıfı (2026 reward-hacking araştırması).
    assert "regressions" in html and "reg_count" in html
    assert "REGRESYON" in html
    # Held-out aşırı-uydurma uyarısı: görünür skor saklı setten çok yüksekse ⚠uyd.
    assert "overfit_gap" in html and "held_total" in html
    assert "AŞIRI-UYDURMA" in html


def test_template_actions_dusunme_rozeti():
    # Kullanıcı: 'tüm istekler Actions'ta çalışsın' + arayüz ayrı. Sohbet Actions'a yönlenince
    # kullanıcı bunu görsün: akan durum satırından istemci-taraflı 'Actions'ta düşünüyor' rozeti.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert "/Actions/i.test(j.s)" in html                    # durum satırı Actions'ı anınca
    assert 'a.classList.add("remote")' in html and "data-badge" in html
    assert ".m.a.remote[data-badge]::before" in html         # rozet CSS'i
    # yanıt gelince rozet temizlenir
    assert 'a.classList.remove("remote")' in html


def test_template_genel_web_temel_sistem_yetenegi():
    # Kullanıcı: 'Sadece resim olarak düşünme tüm istekler için düşün' +
    # 'kim sorarsa sorsun her zaman temel sistemden başlasın ve yapabilsin'.
    # Sohbet, temel sistemdeki search/web_getir ile AYNI işi yapan genel web araçlarına sahip.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    # genel web arama + sayfa okuma araçları
    assert 'name:"web_ara"' in html and 'name:"web_getir"' in html
    assert "function losWebSearch(q)" in html and "function losWebFetch(url)" in html
    # temel sistemle aynı: Wikipedia arama (list=search) + CORS-açık fetch
    assert "list=search" in html
    # genel ilke SYS prompt'ta: her istek, rol aynı, asla 'yapamam' deme
    assert "GENEL" in html and "HER istek" in html
    assert "web_ara" in html and "web_getir" in html


def test_template_kullanici_zoomu_kalici():
    # Kullanıcı: 'kareleri büyütünce tekrar küçülüyor'. Yakınlaştırma (pinch/çift-dokun/
    # tekerlek) sonrası takip-kamerası 6 sn sonra fit zoom'una geri dönüp küçültüyordu.
    # UZ bayrağı: kullanıcı yakınlaştırınca zoom KORUNUR (küçülme yok); sığdır/çift-dokun-reset sıfırlar.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert "window.UZ=false" in html and "window.UZ=true" in html
    # takip döngüsü UZ iken kullanıcı zoom'unu (V.k) KORUR; küre her kare fit çağırsa bile
    # fit, window.UZ iken V'yi EZMEZ (erken return) — küçülme engellenir
    assert "if(UZ){" in html and "window.UZ)return" in html
    # sığdır düğmesi ve çift-dokun reset UZ'u sıfırlar
    assert 'window.UZ=false;fit()' in html


def test_template_kure_klasik_kabukta_harman():
    # Kullanıcı: 'iki yarım küre sayfasının yarım küre kısmını çıkar, küre koy, gerisi güzel'.
    # Küre artık klasik sayfa kabuğunda (akış+araçlar+sohbet) merkez olarak çizilir.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    # SPHON artık SHORT'tan bağımsız (klasikte de açık); düz beyin: ?graf/?flat
    assert 'SPHON=!/[?&](nosphere|graf|flat|beyin2d)/.test(location.search)' in html
    assert "&&!!SHORT&&" not in html.split("SPHON=")[1][:80]
    # klasik için nl (BFS katmanı) hesabı — küre nl'siz çalışmaz
    assert "function los_nl()" in html
    assert 'if(SHORT||/[?&](graf|flat|nosphere)/.test(location.search))return' in html
    # iki-yarımküre beyin silueti küre aktifken çizilmez
    assert "function drawBrain(){if(SHORT||window.__SPH)return drawHUD()" in html
    # küre klasik kabukta düzgün sığsın: fit'te sph dalı + akış kısaltma
    assert "sph=!SHORT&&window.__SPH" in html
    assert "body.sph .feed{max-height:25vh" in html


def test_template_sohbet_dock_acilista_gorunur():
    # Birleşik tek görünüm: graf + sohbet bir arada; dock açılışta minimize DEĞİL
    # (sohbet girişi+baloncuklar hemen görünür). .dock.min CSS kuralı durur (toggle için).
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert '<div class="dock" id="dock">' in html
    assert '<div class="dock min" id="dock">' not in html
    assert ".dock.min .msgs" in html  # toggle davranışı korunur


def test_template_sohbet_kod_penceresiyle_cakismaz():
    # 'yanıt baloncuğu görünmüyor': küre modunda sohbet (#msgs) kod tiyatrosuyla (#cw) üst üste
    # biniyordu. Sohbet aktifken tiyatro gizlensin, panel opak+üstte olsun.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    # sohbet modu tiyatroyu gizler
    assert "body.chat #cw,body.chat #story,body.chat #jmp" in html
    # chatMode yardımcısı ve send()/focus bağlaması
    assert "function chatMode(on)" in html
    assert "chatMode(true)" in html
    # codeShow sohbet modunda çizmez
    assert 'if(document.body.classList.contains("chat"))return;let c=CODE[k]' in html
    # mesaj paneli opak (kod arkada kalmasın)
    assert "background:#0a0c10fa" in html


def test_template_sample_tembel_baglama_ve_yukleme_retry():
    # 'Mesaj gönderince bir şey olmadı' kök sebep: sample bağlama yarışı (window.claude geç gelir).
    # Düzeltme: yükleme anında window.claude hazır olana dek kısa bekle + gönderirken tembel-bağla.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    # yüklemede retry
    assert "for(var _i=0;_i<20&&!(window.claude&&claude.use);_i++)await new Promise" in html
    # send() içinde tembel-bağlama (sample yoksa bir kez daha dene)
    assert 'if(!sample&&!LIVE&&window.claude&&claude.use){try{sample=await claude.use("sample")' in html
    # kapı mesajı daha net/eyleme dönük
    assert "claude.ai'de TAM aç" in html


def test_template_selam_sohbette_menu_dokmesin():
    # Kullanıcı 'selam' deyince sohbet tam yetenek/istatistik menüsü basmasın; kısa doğal karşılasın.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert "yetenek/istatistik DÖKME" in html and "TEKRARLAMA" in html


def _fake_cg(monkeypatch, nodes):
    # codegraph'ı mock'la: gerçek AST build (yavaş) koşmasın.
    import agent.codegraph as cg
    monkeypatch.setattr(cg, "load_nodes", lambda root=None: nodes)
    monkeypatch.setattr(cg, "find_nodes",
                        lambda n, q, limit=12: [r for r in n if q.lower() in r.lower()][:limit])
    return cg


def test_code_ctx_kod_sorusunda_graf_grounding_dosya_icerik_yok(monkeypatch):
    # Kod sorusunda beyin halüsinasyon etmesin: codegraph'tan yol/satır/özet/import gelir,
    # DOSYA İÇERİĞİ gelmez; tetiksiz soruda grafa hiç gidilmez.
    nodes = {"agent/loop.py": {"lines": 120, "kind": "module", "summary": "ajan döngüsü gövdesi",
                               "imports": ["agent/client.py"], "imported_by": ["losmanchos.py"],
                               "symbols": [{"name": "AgentLoop"}]}}
    cg = _fake_cg(monkeypatch, nodes)
    cagri = {"n": 0}
    _orig = cg.load_nodes
    monkeypatch.setattr(cg, "load_nodes", lambda root=None: (cagri.__setitem__("n", cagri["n"] + 1) or _orig()))

    out = bg._code_ctx("loop.py modülü ne yapar")
    assert "agent/loop.py" in out and "120 satır" in out and "ajan döngüsü" in out
    assert "import:" in out and "kullanan:" in out and cagri["n"] == 1
    # dosya içeriği sızmaz (yalnız harita)
    assert "def " not in out and "class AgentLoop" not in out

    # tetik kelimesi yok -> grafa ÇIKMAZ (boş)
    assert bg._code_ctx("merhaba nasılsın") == "" and cagri["n"] == 1


def test_code_ctx_hata_ve_bossonuc_sessiz(monkeypatch):
    import agent.codegraph as cg
    # eşleşme yok -> boş (çökmeden)
    _fake_cg(monkeypatch, {"x/y.py": {"lines": 1, "kind": "module"}})
    assert bg._code_ctx("zzzyok fonksiyon nerede") == ""
    # istisna sessiz
    monkeypatch.setattr(cg, "load_nodes",
                        lambda root=None: (_ for _ in ()).throw(RuntimeError("x")))
    assert bg._code_ctx("agent.loop ne yapar") == ""


def test_prompt_kod_baglamini_enjekte_eder(monkeypatch):
    nodes = {"tools/beyin_graph.py": {"lines": 1100, "kind": "module", "summary": "beyin grafı",
                                      "imports": [], "imported_by": []}}
    _fake_cg(monkeypatch, nodes)
    p = bg._prompt("beyin_graph dosyası kaç satır", hist=None, node=None)
    assert "codegraph aracı" in p and "tools/beyin_graph.py" in p


def test_cli_set_rm(monkeypatch, capsys):
    cagri = {}
    monkeypatch.setattr(bg, "custom_set", lambda spec: cagri.update(set=spec) or {"committed": True, "commit": "abc", "pushed": True, "name": spec.get("name", "")})
    monkeypatch.setattr(bg, "custom_remove", lambda name: cagri.update(rm=name) or {"committed": True, "commit": "def", "pushed": True, "name": name})
    assert bg.main(["set", '{"name":"x","color":"mavi"}']) == 0
    assert cagri["set"] == {"name": "x", "color": "mavi"}
    assert "x" in capsys.readouterr().out
    assert bg.main(["rm", "x"]) == 0
    assert cagri["rm"] == "x"
    assert bg.main(["set", "bozuk-json"]) == 2   # geçersiz JSON -> hata, git'e dokunmaz


def test_template_yakilmis_altyazi_short_gated():
    # Muted izleyici için yakılmış altyazı (video retention): yalnız SHORT, ?noaltyazi kapatır.
    import pathlib
    html = pathlib.Path("tools/beyin_template.html").read_text(encoding="utf-8")
    assert 'cap.id="cap"' in html                       # altyazı elemanı
    assert "YAKILMIŞ ALTYAZI" in html
    assert "/[?&]noaltyazi\\b/.test(location.search)" in html   # kapatma anahtarı
    # SHORT dışı (canlı yapıt) altyazı oluşturmaz
    blk = html.split("YAKILMIŞ ALTYAZI")[1][:400]
    assert 'typeof SHORT==="undefined"||!SHORT' in blk
    # stageShow'a bağlı (her adımda metin)
    assert "STGM[step]" in html
