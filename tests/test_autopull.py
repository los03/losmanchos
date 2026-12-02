import subprocess
from pathlib import Path

import pytest

from agent import autopull as AP
from agent import livesync as LS


def sh(cwd, *a):
    return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *a], cwd=cwd, capture_output=True, text=True, check=True).stdout


@pytest.fixture
def repos(tmp_path, monkeypatch):
    origin = tmp_path / "origin.git"
    sh(tmp_path, "init", "-q", "--bare", "-b", "claude/continue", str(origin))
    a, b = tmp_path / "a", tmp_path / "b"
    sh(tmp_path, "clone", "-q", str(origin), str(a))
    sh(a, "checkout", "-q", "-b", "claude/continue")
    (a / "x.txt").write_text("1")
    sh(a, "add", "."); sh(a, "commit", "-qm", "ilk"); sh(a, "push", "-q", "origin", "claude/continue")
    sh(tmp_path, "clone", "-q", "-b", "claude/continue", str(origin), str(b))
    monkeypatch.setattr(LS, "_root", lambda: a)
    monkeypatch.setattr(LS, "token", lambda: "")
    return a, b


def push_from_b(b, name, text):
    (b / name).write_text(text)
    sh(b, "add", "."); sh(b, "commit", "-qm", "b: " + name); sh(b, "push", "-q", "origin", "claude/continue")


def test_needs_restart():
    assert AP.needs_restart(["tools/beyin_graph.py"]) and AP.needs_restart(["losmanchos.py"])
    assert not AP.needs_restart(["tools/beyin_template.html", "tests/test_x.py", "HANDOFF.md", "scripts/a.py"])


def test_nochange_pull_wait(repos):
    a, b = repos
    assert AP.step()["action"] == "nochange"
    push_from_b(b, "y.txt", "2")
    assert AP.step(busy=True)["action"] == "wait" and not (a / "y.txt").exists()
    r = AP.step()
    assert r["action"] == "pulled" and (a / "y.txt").read_text() == "2" and r["files"] == ["y.txt"] and not r["restart"]


def test_python_change_requests_restart(repos):
    a, b = repos
    (b / "tools").mkdir()
    push_from_b(b, "tools/z.py", "x = 1\n")
    assert AP.step()["restart"] is True


def test_yerel_is_korunur_ve_catisma_iptal(repos):
    a, b = repos
    (a / "x.txt").write_text("yerel degisiklik")        # commit edilmemiş yerel iş
    push_from_b(b, "y.txt", "2")
    assert AP.step()["action"] == "pulled" and (a / "x.txt").read_text() == "yerel degisiklik"
    # çatışma: iki taraf aynı dosyanın aynı satırını commit'ler
    sh(a, "checkout", "--", "."); (a / "x.txt").write_text("A"); sh(a, "commit", "-qam", "a")
    push_from_b(b, "x.txt", "B")
    r = AP.step()
    assert r["action"] == "conflict" and (a / "x.txt").read_text() == "A"
    assert "rebase" not in sh(a, "status")


def test_yanlis_dalda_atlar(repos):
    a, b = repos
    sh(a, "checkout", "-q", "-b", "baska")
    push_from_b(b, "y.txt", "2")
    assert AP.step()["action"] == "skipped"


def test_bozuk_kod_yuklenmez(repos, monkeypatch, tmp_path):
    a, b = repos
    (a / "bad.py").write_text("def (:\n")
    ok, why = AP._loadable(["bad.py"])
    assert not ok and "derleme" in why


@pytest.mark.filterwarnings("ignore::pytest.PytestUnhandledThreadExceptionWarning")
def test_start_yeniden_baslatir_yalniz_bosta(monkeypatch):
    calls, said = [], []
    monkeypatch.setattr(AP, "step", lambda busy=False: {"action": "pulled", "msg": "1", "files": ["agent/a.py"], "restart": True})
    monkeypatch.setattr(AP, "_loadable", lambda f: (True, ""))
    monkeypatch.setattr(AP.time, "sleep", lambda s: None)
    n = {"i": 0}

    def is_busy():
        n["i"] += 1
        return n["i"] < 4          # önce meşgul, sonra boşta

    def fake_restart():             # gerçek execv gibi geri dönmez
        calls.append(1)
        raise SystemExit

    t = AP.start(is_busy, said.append, restart=fake_restart)
    t.join(3)
    assert calls == [1] and any("yeniden" in x for x in said)
    assert n["i"] >= 4            # meşgulken yeniden başlatılmadı


def test_load_token_kalici(tmp_path):
    from agent import webterm as W
    p = tmp_path / "s" / "tok"
    t1 = W.load_token(p)
    assert t1 == W.load_token(p) and len(t1) >= 16 and (p.stat().st_mode & 0o777) == 0o600


def test_agent_ask_durum_ve_son_yanit():
    import time
    from agent import webterm as W
    term = W.Term()
    seen = []

    def execute(t, cmd):
        seen.append(cmd)
        t.write("\x1b[1m→ araç: ls\x1b[0m\r\n")
        t.write("─────\n")
        time.sleep(0.4)
        t.write("çıktı…\n")
        t.result = "Tamam, 3 dosya var."
    ev = list(W.agent_ask(term, execute, "dosyaları listele"))
    kinds = [k for k, _ in ev]
    assert ev[-1] == ("t", "Tamam, 3 dosya var.") and kinds.count("t") == 1
    assert ("s", "→ araç: ls") in ev and all("\x1b" not in t and "─" * 3 not in t for k, t in ev if k == "s")
    assert seen[0].startswith("[beyin sohbeti") and seen[0].endswith("dosyaları listele")
    seen.clear()
    list(W.agent_ask(term, execute, "/durum"))
    assert seen == ["/durum"]            # slash komutu olduğu gibi gider


def test_agent_ask_soru_ve_yanit_yolu():
    import threading, time
    from agent import webterm as W
    term = W.Term()

    def execute(t, cmd):
        t.result = "yanıt: " + t.ask("Devam mı?")
    out = []
    th = threading.Thread(target=lambda: out.extend(W.agent_ask(term, execute, "x")))
    th.start()
    # Önce jeneratör promptu ('p') YÜZEYE çıkarsın (UI soruyu gösterir), SONRA yanıtla.
    # (Anında yanıtlamak yarışa girer: prompt poll'dan önce temizlenirse 'p' olayı kaçardı —
    #  gerçek kullanımda insan <250ms'de yanıtlamaz; burada beklemek sözleşmeyi doğru test eder.)
    for _ in range(150):
        if ("p", "Devam mı?") in out:
            break
        time.sleep(0.1)
    assert ("p", "Devam mı?") in out           # soru UI'a iletildi
    assert term.answer("evet")
    th.join(15)                                # jeneratörün son ('t') yield'ini bekle
    assert not th.is_alive()                   # join timeout'u maskelemesin: iş gerçekten bitti
    assert out[-1] == ("t", "yanıt: evet")
