import json
import sys

import pytest

from agent import mcp_hub
from agent.mcp_client import McpClient


def test_suggest():
    assert mcp_hub.suggest("github repo issue aç")[0]["name"] == "github"
    assert mcp_hub.suggest("panoya görev ekle")[0]["name"] == "losmanchos"
    assert mcp_hub.suggest("zzz qqq") == []


def test_ensure():
    assert "npm" in mcp_hub.ensure("github")
    assert "gerekmez" in mcp_hub.ensure("losmanchos")
    with pytest.raises(KeyError):
        mcp_hub.ensure("yok")


def test_create_server_roundtrip(tmp_path, monkeypatch):
    monkeypatch.setattr(mcp_hub, "SERVERS_DIR", tmp_path)
    monkeypatch.setattr(mcp_hub, "ROOT", tmp_path)
    rel = mcp_hub.create_server("deneme", "test sunucusu")
    assert rel.endswith("deneme.py")
    assert "deneme" in json.loads((tmp_path / "mcp.json").read_text())["servers"]
    c = McpClient("deneme", sys.executable, [str(tmp_path / "deneme.py")])
    try:
        assert c.list_tools()[0]["name"] == "deneme_ornek"
        assert c.call_tool("deneme_ornek", {"girdi": "x"}) == "ornek: x"
    finally:
        c.stop()
    with pytest.raises(FileExistsError):
        mcp_hub.create_server("deneme")
    for bad in ("../x", "A", "a b", ""):
        with pytest.raises(ValueError):
            mcp_hub.create_server(bad)


def test_katalog_genisledi_ve_installed_bayragi():
    # katalog büyüdü (5 -> ~14): git/time/sqlite/puppeteer/brave-search vb.
    for ad in ("git", "time", "sqlite", "puppeteer", "brave-search", "slack",
               "postgres", "sequential-thinking", "everything"):
        assert ad in mcp_hub.CATALOG, ad
    assert len(mcp_hub.CATALOG) >= 14
    for ad in ("firecrawl", "exa", "context7", "notion", "linear", "sentry"):
        assert ad in mcp_hub.CATALOG, ad
    assert mcp_hub.suggest("temiz markdown scrape")[0]["name"] == "firecrawl"
    assert mcp_hub.suggest("güncel kütüphane dokümanı")[0]["name"] == "context7"
    assert mcp_hub.suggest("semantik derin araştırma exa")[0]["name"] == "exa"
    # suggest kurulu-farkındalık bayrağı taşır
    s = mcp_hub.suggest("tarayıcı ile js sayfa render et")
    assert s and "installed" in s[0]
    # yerel sunucu her zaman kurulu; ensure tekrar kurmaz
    assert mcp_hub.installed("losmanchos") is True


def test_ensure_zaten_kuruluyu_atlar(monkeypatch):
    monkeypatch.setattr(mcp_hub, "installed", lambda n: True)
    out = mcp_hub.ensure("git", calistir=True)
    assert "zaten kurulu" in out   # pip çalıştırılmadı


def test_cli(capsys):
    assert mcp_hub._cli(["suggest", "temiz markdown web sayfası çek"]) == 0
    assert "firecrawl" in capsys.readouterr().out
    assert mcp_hub._cli(["ensure", "exa"]) == 0
    assert "exa-mcp-server" in capsys.readouterr().out
    assert mcp_hub._cli(["ensure", "yokboyle"]) == 2
    assert mcp_hub._cli(["liste"]) == 0
    assert "context7" in capsys.readouterr().out
    assert mcp_hub._cli([]) == 0            # yardım


def test_rea_katalogda_ve_surum_sabit():
    from agent import mcp_hub
    e = mcp_hub.CATALOG["rea"]
    assert e["command"] == "npx" and e["args"][-1] == "mcp"
    assert any(a.startswith("rea-agents@") and a[len("rea-agents@"):][0].isdigit() for a in e["args"])   # @latest değil, sabit sürüm
    assert "rea-agents@" in e["install"]
    assert mcp_hub.suggest("binary decompile et tersine")[0]["name"] == "rea"
