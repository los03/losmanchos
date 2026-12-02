"""Selfheal devre kesici: kalıcı ağ engelinde boşa denemeyi bırakıp dürüst bildirir."""
import selfheal


def test_net_block_tespiti():
    assert selfheal._is_net_block("<urlopen error [Errno 104] Connection reset by peer>")
    assert selfheal._is_net_block("No address associated with hostname")
    assert not selfheal._is_net_block("ZeroDivisionError: division by zero")


def test_solve_ag_engelinde_erken_durur(monkeypatch):
    calls = {"n": 0}
    # Her denemede: kod üretilir, çalışır ama ağ hatası + ilerleme yok (new=[])
    monkeypatch.setattr(selfheal, "llm_safe", lambda msgs: "```python\nprint('x')\n```")
    monkeypatch.setattr(selfheal, "code_of", lambda t: "print('x')")
    def fake_run(code):
        calls["n"] += 1
        return 1, "", "<urlopen error [Errno 104] Connection reset by peer>", []
    monkeypatch.setattr(selfheal, "run", fake_run)
    monkeypatch.setattr(selfheal, "judge", lambda *a: {"ok": False, "neden": "exit=1"})

    ok, msg = selfheal.solve("overpass'tan sokak çek", maxn=6)
    assert ok is False
    assert "ORTAM ENGELİ" in msg          # dürüst bildirim
    assert "Tor" in msg                   # Tor denendiği belirtilir
    assert calls["n"] == 2                # 1. netblok Tor dener, 2. durur (6 değil)


def test_solve_kod_hatasinda_devam_eder(monkeypatch):
    # Ağ hatası DEĞİL (gerçek kod hatası) -> devre kesici tetiklenmez, denemeye devam
    calls = {"n": 0}
    monkeypatch.setattr(selfheal, "llm_safe", lambda msgs: "```python\nx\n```")
    monkeypatch.setattr(selfheal, "code_of", lambda t: "x")
    def fake_run(code):
        calls["n"] += 1
        return 1, "", "NameError: name 'x' is not defined", []
    monkeypatch.setattr(selfheal, "run", fake_run)
    monkeypatch.setattr(selfheal, "judge", lambda *a: {"ok": False, "neden": "exit=1"})
    ok, msg = selfheal.solve("hedef", maxn=3)
    assert ok is False and calls["n"] == 3 and "ORTAM ENGELİ" not in msg
