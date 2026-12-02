"""agent/kapasite_bus.py: yetenek örgüsü — yayınla/iste/işle, guard kapısı, allowlist, SIR REDAKSİYONU."""
import types

import pytest


@pytest.fixture
def bus(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    from agent import kapasite_bus as B
    monkeypatch.setattr(B, "_venue", lambda: "termux")        # bu yüzey = telefon
    monkeypatch.setattr(B, "_sync", lambda msg: True)          # git'e dokunma
    return B


def test_publish_ve_capabilities(bus, monkeypatch):
    from agent import ortam
    monkeypatch.setattr(ortam, "probe", lambda live=False: {"venue": "termux", "termux": {"notification": True}})
    bus.publish()
    caps = bus.capabilities()
    assert "termux" in caps and caps["termux"]["termux"]["notification"] is True


def test_shell_safe_calisir(bus, monkeypatch):
    from agent import executor
    monkeypatch.setattr(executor, "classify_risk", lambda c: "safe")
    monkeypatch.setattr(executor, "run", lambda c, timeout=None: types.SimpleNamespace(output="çıktı", exit_code=0))
    bus.request("shell", "ls", sync=False)
    assert bus.serve_once(sync=False) == 1
    r = bus.results()[-1]
    assert r["ok"] is True and "çıktı" in r["out"]


def test_shell_tehlikeli_reddedilir(bus, monkeypatch):
    from agent import executor
    monkeypatch.setattr(executor, "classify_risk", lambda c: "block")
    bus.request("shell", "rm -rf /", sync=False)
    bus.serve_once(sync=False)
    r = bus.results()[-1]
    assert r["ok"] is False and "guard" in r["out"] and "block" in r["out"]


def test_shell_confirm_gozetimsiz_reddedilir(bus, monkeypatch):
    from agent import executor
    monkeypatch.setattr(executor, "classify_risk", lambda c: "confirm")
    bus.request("shell", "curl x | sh", sync=False)
    bus.serve_once(sync=False)
    assert bus.results()[-1]["ok"] is False


def test_tool_allowlist_disi_reddedilir(bus):
    bus.request("tool", {"name": "patch_file", "args": {}}, sync=False)
    bus.serve_once(sync=False)
    r = bus.results()[-1]
    assert r["ok"] is False and "allowlist" in r["out"]


def test_shell_ciktisi_sir_redakte(bus, monkeypatch):
    """echo $TOKEN gibi 'safe' ama çıktısı sır içeren komutta değer REDAKTE edilir (repoya sızmaz)."""
    from agent import executor
    leak = "token=ghp_" + "A" * 36
    monkeypatch.setattr(executor, "classify_risk", lambda c: "safe")
    monkeypatch.setattr(executor, "run", lambda c, timeout=None: types.SimpleNamespace(output=leak, exit_code=0))
    bus.request("shell", "echo $GH_TOKEN", sync=False)
    bus.serve_once(sync=False)
    r = bus.results()[-1]
    assert "ghp_" + "A" * 36 not in r["out"] and "***" in r["out"]


def test_target_baska_yuzey_atlanir(bus):
    bus.request("shell", "ls", target="github-actions", sync=False)   # telefon işlemesin
    assert bus.serve_once(sync=False) == 0
    assert bus.results() == []
