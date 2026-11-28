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


def _main(argv):
    sub = argv[0] if argv else "listele"
    rest = argv[1:]
    if sub == "oner":
        return mcp_oner(" ".join(rest))
    if sub == "cagir" and rest:
        return mcp_cagir(rest[0], rest[1] if len(rest) > 1 else "{}")
    if sub == "uret" and rest:
        return mcp_sunucu_uret(rest[0], " ".join(rest[1:]))
    return mcp_listele()


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    print(_main(sys.argv[1:]))


def _cli(argv):
    sub = argv[0] if argv else "listele"
    if sub == "oner":
        return mcp_oner(" ".join(argv[1:]))
    if sub == "cagir" and len(argv) >= 2:
        return mcp_cagir(argv[1], argv[2] if len(argv) > 2 else "{}")
    if sub == "uret" and len(argv) >= 2:
        return mcp_sunucu_uret(argv[1], " ".join(argv[2:]))
    return mcp_listele()


if __name__ == "__main__":
    import sys
    print(_cli(sys.argv[1:]))


def _main(argv):
    sub = argv[0] if argv else "listele"
    rest = argv[1:]
    if sub == "oner":
        return mcp_oner(" ".join(rest))
    if sub == "cagir" and rest:
        return mcp_cagir(rest[0], rest[1] if len(rest) > 1 else "{}")
    if sub == "uret" and rest:
        return mcp_sunucu_uret(rest[0], " ".join(rest[1:]))
    return mcp_listele()


if __name__ == "__main__":
    import sys
    print(_main(sys.argv[1:]))
