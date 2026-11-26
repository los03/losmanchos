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
