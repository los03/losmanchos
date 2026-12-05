"""Güvenli gösteri modu (agent/showmode.py): izleyici araç/shell/dosya yazımı çalıştıramaz."""
import pytest

from agent import showmode as S


@pytest.fixture(autouse=True)
def _temiz(monkeypatch):
    monkeypatch.delenv(S.ENV_VAR, raising=False)
    monkeypatch.delenv(S.ENV_TOOLS, raising=False)


def test_varsayilan_kapali():
    assert not S.active() and S.tool_allowed("read_file")


def test_viewer_baglami_acar_kapatir():
    with S.viewer():
        assert S.active() and not S.tool_allowed("read_file")
        with S.viewer():
            assert S.active()
        assert S.active()
    assert not S.active()


def test_env_acar(monkeypatch):
    monkeypatch.setenv(S.ENV_VAR, "1")
    assert S.active()


def test_izinli_arac_listesi(monkeypatch):
    monkeypatch.setenv(S.ENV_TOOLS, "read_range, show")
    with S.viewer():
        assert S.tool_allowed("show") and not S.tool_allowed("patch_file")


def test_executor_komut_calistirmaz(tmp_path):
    from agent import executor
    marker = tmp_path / "x"
    with S.viewer():
        r = executor.run(f"touch {marker}")
    assert not marker.exists() and not r.ok and r.skipped


def test_registry_arac_calistirmaz():
    from tools.registry import ToolRegistry
    reg = ToolRegistry()
    name = next(t["name"] for t in reg.list_tools())
    with S.viewer():
        assert "kapalı" in reg.call(name)


def test_self_editor_yazmaz():
    from agent.self_editor import SelfEditor
    with S.viewer():
        r = SelfEditor().propose("zzz_showmode_test.py", "x = 1\n")
    assert not r.ok and r.action == "blocked"


def test_webterm_viewer_slash_komut_reddi():
    from agent import webterm
    gen = webterm.agent_ask(None, None, "/durum", viewer=True)
    with pytest.raises(ValueError):
        next(gen)
