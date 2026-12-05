import os, sys, json, tempfile, shutil, py_compile, types, traceback
# Dosyanın bulunduğu dizin (sabit yol değil — her ortamda çalışır)
ROOT = os.path.dirname(os.path.abspath(__file__)) or os.path.expanduser("~/losmanchos")
sys.path.insert(0, ROOT); os.chdir(ROOT)
R = []
def test(name):
    def deco(f):
        try: f(); R.append((name, True, ""))
        except BaseException as e: R.append((name, False, f"{type(e).__name__}: {e}"))
        return f
    return deco
def src(p): return open(os.path.join(ROOT, p)).read()

@test("derleme")
def _():
    for f in ["selfheal.py", "agent/method.py", "agent/method_exec.py", "agent/method_parse.py", "agent/method_types.py", "agent/client.py", "agent/loop.py", "agent/loop_legacy.py", "losmanchos.py"]:
        py_compile.compile(os.path.join(ROOT, f), doraise=True)

for n, p, s in [("yama: selfheal review", "selfheal.py", "def review("),
                ("yama: selfheal llm_safe", "selfheal.py", "def llm_safe("),
                ("yama: client kota", "agent/client.py", "class QuotaExceeded"),
                ("yama: method heredoc", "agent/method_exec.py", '"<<" not in action'),
                ("yama: method User-Agent", "agent/method.py", "losmanchos-agent/1.0"),
                ("yama: method dosya yolu", "agent/method_exec.py", '"/" in op or "." in op'),
                ("yama: method selfheal kancası", "agent/method.py", "import selfheal")]:
    def mk(p=p, s=s):
        def f():
            assert s in src(p), "yama uygulanmamış"
        return f
    test(n)(mk())

F = "`" * 3
GOOD = F + 'python\nopen("t3d.html","w").write("const s = zoomF / vz;\\n<canvas></canvas>")\nprint("SONUC: t3d.html uretildi")\n' + F
BAD = F + "python\nimport sys\nprint('HTTP Error 403: Forbidden')\nsys.exit(1)\n" + F

@test("selfheal: hata -> ipucu -> düzeltme -> inceleme yaması")
def _():
    import selfheal
    tmp = tempfile.mkdtemp(); selfheal.WD = tmp
    calls = []
    def fake(msgs):
        last = msgs[-1]["content"]; calls.append(last)
        if "GERÇEKTEN" in last: return '{"ok": true, "neden": "test"}'
        if "DOSYA " in last: return json.dumps([{"old": "const s = zoomF / vz;", "new": "const s = zoomF * camDist / vz;"}])
        if "Başarısız" in last: return GOOD
        return BAD
    selfheal.llm = fake; selfheal.llm_safe = fake
    ok, msg = selfheal.solve("test hedefi", 4)
    assert ok, msg
    assert any("403: User-Agent" in c for c in calls), "403 ipucu LLM'e gitmedi"
    body = open(os.path.join(tmp, "t3d.html")).read()
    assert "zoomF * camDist / vz" in body, "inceleme yaması uygulanmadı"
    # .bak üretimi bilinçli KAPALI (geri alma git ile); yedek dosyası bırakılmamalı
    assert not os.path.exists(os.path.join(tmp, "t3d.html.bak")), ".bak üretilmemeli"
    shutil.rmtree(tmp, ignore_errors=True)

@test("selfheal: boş LLM yanıtı çökmez")
def _():
    import selfheal
    tmp = tempfile.mkdtemp(); selfheal.WD = tmp
    selfheal.llm_safe = lambda m: ""; selfheal.llm = lambda m: ""
    ok, msg = selfheal.solve("x", 2)
    assert not ok and "boş" in msg, (ok, msg)
    shutil.rmtree(tmp, ignore_errors=True)

class FR:
    def __init__(s, lines): s.lines = lines
    def raise_for_status(s): pass
    def iter_lines(s): return iter(s.lines)
    def __enter__(s): return s
    def __exit__(s, *a): return False

def with_stream(lines, fn):
    import agent.client as cm
    og, os_ = cm.httpx.get, cm.httpx.stream
    cm.httpx.get = lambda *a, **k: types.SimpleNamespace(status_code=200)
    cm.httpx.stream = lambda *a, **k: FR(lines)
    try:
        c = object.__new__(cm.DeepSeekClient); c.session_id = "x"; c.headers = {}
        c.create_session = lambda *a, **k: None; c.get_last_message_id = lambda *a, **k: None
        c._pow_challenge = lambda *a, **k: {}; c._solve_pow = lambda *a, **k: "x"
        return fn(cm, c)
    finally:
        cm.httpx.get, cm.httpx.stream = og, os_

@test("client: kota mesajı QuotaExceeded fırlatır")
def _():
    err = "data: " + json.dumps({"type": "error", "content": "Sunucu meşgul", "finish_reason": "rate_limit_reached"})
    def fn(cm, c):
        try: list(c.complete("x"))
        except cm.QuotaExceeded: return
        raise AssertionError("QuotaExceeded fırlatılmadı")
    with_stream(["event: hint", err], fn)

@test("client: normal akış birleşir, boş parça atlanır")
def _():
    lines = ['data: {"v":"mer"}', 'data: {"v":""}', 'data: {"v":"haba"}']
    out = with_stream(lines, lambda cm, c: "".join(c.complete("x")))
    assert out == "merhaba", repr(out)

@test("method: dosya yazma (yol + içerik)")
def _():
    from agent.method import MethodRunner
    from config import CONFIG
    mr = object.__new__(MethodRunner)
    os.makedirs(str(CONFIG.work_dir), exist_ok=True)
    o = mr._exec_file("t_exec_file.html", "<html></html>")
    p = os.path.join(str(CONFIG.work_dir), "t_exec_file.html")
    try:
        assert o.kind == "success", o.detail
        assert os.path.exists(p), "dosya work_dir içinde yok"
    finally:
        if os.path.exists(p): os.remove(p)

@test("method: heredoc içindeki tırnak engellenmez")
def _():
    from agent.method import MethodRunner
    mr = object.__new__(MethodRunner)
    o = mr._exec_shell("cat > t_hd.txt << 'EOF'\nit's fine\nEOF\ncat t_hd.txt", "")
    from config import CONFIG
    for d in (ROOT, str(CONFIG.work_dir), os.getcwd()):
        q = os.path.join(d, "t_hd.txt")
        if os.path.exists(q): os.remove(q)
    assert o.kind == "success", o.detail

@test("method: dengesiz tırnak (heredoc yok) hâlâ engellenir")
def _():
    from agent.method import MethodRunner
    o = object.__new__(MethodRunner)._exec_shell("echo 'abc", "")
    assert o.kind == "error_response" and o.extra.get("shell_quote_imbalance"), o.detail

bad = 0
for n, ok, m in R:
    print(("✓ " if ok else "✗ ") + n + ("" if ok else "  <- " + m)); bad += (not ok)
print(f"\n{len(R) - bad}/{len(R)} geçti")
sys.exit(1 if bad else 0)
