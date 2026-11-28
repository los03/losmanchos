import json


def mcp_listele() -> str:
    """mcp.json'daki MCP sunucularının araçlarını 'sunucu.arac' adıyla listele."""
    from agent.mcp_client import get_manager
    rows = get_manager().list_all()
    if not rows:
        return "MCP sunucusu tanımlı değil (mcp.json boş). mcp_oner ile uygun sunucu bul, mcp_sunucu_uret ile yeni üret."
    return "\n".join("%s — %s" % (r["name"], r.get("description") or r.get("error", "")) for r in rows)


def mcp_cagir(arac: str, argumanlar: str = "{}") -> str:
    """Bir MCP aracını çağır. arac='sunucu.arac', argumanlar=JSON metni."""
    from agent.mcp_client import get_manager, McpError
    try:
        args = json.loads(argumanlar) if isinstance(argumanlar, str) else dict(argumanlar or {})
        return get_manager().call(arac, args)
    except (McpError, ValueError, TypeError) as e:
        return "MCP hatası: %s" % e


def mcp_oner(istek: str) -> str:
    """İsteğe en uygun MCP sunucusunu kataloğdan öner (kurulum komutuyla)."""
    from agent import mcp_hub
    s = mcp_hub.suggest(istek)
    if not s:
        return "Katalogda uygun sunucu yok; mcp_sunucu_uret ile yeni üretilebilir."
    return "\n".join("%s — %s (kurulum: %s)" % (x["name"], x["desc"], mcp_hub.ensure(x["name"])) for x in s)


def mcp_sunucu_uret(ad: str, aciklama: str = "") -> str:
    """Şablondan yeni bağımlılıksız MCP sunucusu üret (agent/mcp_servers/<ad>.py) ve mcp.json'a kaydet."""
    from agent import mcp_hub
    try:
        return "Üretildi: %s (gövdeyi doldur, sonra mcp_listele)" % mcp_hub.create_server(ad, aciklama)
    except (ValueError, FileExistsError) as e:
        return "Üretilemedi: %s" % e
