"""H6a: toolset sistemi (agent/toolsets.py)."""
import pytest

from agent import toolsets as T
from tools.registry import ToolRegistry


def test_registry_her_arac_bir_kumede():
    names = [t["name"] for t in ToolRegistry().list_tools()]
    assert T.unassigned(names) == [], "yeni araç eklendi: agent/toolsets.py'de bir kümeye ata"


def test_kumelerde_hayalet_arac_yok():
    names = {t["name"] for t in ToolRegistry().list_tools()}
    assert T.all_assigned() <= names, sorted(T.all_assigned() - names)


def test_include_genisler():
    assert "read_file" in T.expand("code")
    assert T.expand("files") < T.expand("code") < T.expand("core")
    assert T.expand("all") == T.all_assigned()


def test_bilinmeyen_kume_hata():
    with pytest.raises(T.ToolsetError):
        T.resolve("core,yoktur")


def test_bos_ve_all_kisitsiz():
    assert T.resolve(None) is None and T.resolve("") is None
    assert T.resolve("all") is None and T.resolve("memory, all") is None


def test_resolve_birlesim_ve_buyuk_kucuk():
    assert T.resolve("Memory,SKILLS") == T.expand("memory") | T.expand("skills")


def test_active_names_env(monkeypatch):
    monkeypatch.delenv(T.ENV_VAR, raising=False)
    assert T.active_names() is None
    monkeypatch.setenv(T.ENV_VAR, "memory")
    assert "memory_manage" in T.active_names() and "read_file" not in T.active_names()
    monkeypatch.setenv(T.ENV_VAR, "typo")
    with pytest.raises(T.ToolsetError):
        T.active_names()


def test_dongu_korumasi(monkeypatch):
    monkeypatch.setitem(T.TOOLSETS, "a", {"desc": "", "tools": ["x"], "includes": ["b"]})
    monkeypatch.setitem(T.TOOLSETS, "b", {"desc": "", "tools": ["y"], "includes": ["a"]})
    assert T.expand("a") == {"x", "y"}


def test_describe_tum_kumeleri_listeler():
    d = T.describe()
    assert all(n in d for n in T.TOOLSETS)


# ── H6b: registry süzgeci ──
def test_registry_env_yok_kisitsiz(monkeypatch):
    monkeypatch.delenv(T.ENV_VAR, raising=False)
    reg = ToolRegistry()
    assert len(reg.list_tools()) == len(reg.list_tools(respect_toolsets=False)) > 20


def test_registry_list_suzulur(monkeypatch):
    monkeypatch.setenv(T.ENV_VAR, "memory")
    reg = ToolRegistry()
    names = {t["name"] for t in reg.list_tools()}
    assert names == T.expand("memory") & {t["name"] for t in reg.list_tools(respect_toolsets=False)}
    assert "read_file" not in names


def test_registry_call_kapali_arac_reddedilir(monkeypatch):
    monkeypatch.setenv(T.ENV_VAR, "memory")
    out = ToolRegistry().call("read_file", path="README.md")
    assert "kapalı" in out and "toolset" in out.lower()


def test_registry_call_acik_arac_calisir(monkeypatch):
    monkeypatch.setenv(T.ENV_VAR, "skills")
    out = ToolRegistry().call("list_skills")
    assert "kapalı" not in out


def test_registry_bozuk_env_fail_closed(monkeypatch):
    monkeypatch.setenv(T.ENV_VAR, "typo")
    reg = ToolRegistry()
    assert reg.list_tools() == []
    assert "kapalı" in reg.call("list_skills")
    assert len(reg.list_tools(respect_toolsets=False)) > 20


def test_doctor_ve_capabilities_suzgecsiz(monkeypatch):
    monkeypatch.setenv(T.ENV_VAR, "memory")
    from agent.capabilities import inventory
    assert "read_file" in inventory()["tools"]


# ── H6c: doctor + /araclar + CLI ──
def test_doctor_toolset_denetimi(monkeypatch):
    from agent import doctor
    monkeypatch.delenv(T.ENV_VAR, raising=False)
    assert doctor.check_toolsets()[0] == "ok"
    monkeypatch.setenv(T.ENV_VAR, "memory")
    assert doctor.check_toolsets()[0] == "uyari"
    monkeypatch.setenv(T.ENV_VAR, "typo")
    st, msg = doctor.check_toolsets()
    assert st == "hata" and "typo" in msg
    assert ("toolset", doctor.check_toolsets) in doctor.CHECKS


def test_status_text_ve_cli(monkeypatch, capsys):
    monkeypatch.setenv(T.ENV_VAR, "skills")
    assert "Aktif: skills" in T.status_text()
    assert T.main(["show", "skills"]) == 0
    assert "load_skill" in capsys.readouterr().out
    assert T.main(["show", "yok"]) == 1
    monkeypatch.setenv(T.ENV_VAR, "typo")
    assert "HATA" in T.status_text()


def test_araclar_komutu(monkeypatch, capsys):
    import losmanchos
    monkeypatch.setenv(T.ENV_VAR, "memory")

    class _S:
        def error(self, m=""):
            raise AssertionError(m)

    for cmd in ("/araclar", "/toolset"):
        assert losmanchos.handle_command(cmd, None, None, None, _S()) is True
    out = capsys.readouterr().out
    assert "Aktif: memory" in out and "core:" in out
