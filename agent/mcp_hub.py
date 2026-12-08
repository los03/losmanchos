"""MCP hub: katalog + öneri + kurulum komutu + şablondan yeni MCP sunucusu üretme.

suggest(metin)        -> en uygun katalog girdileri (anahtar kelime puanı)
ensure(ad, calistir)  -> kurulum komutu; calistir=True ise YALNIZ katalogdaki sabit komutu çalıştırır
create_server(ad, ac) -> agent/mcp_servers/<ad>.py (bağımlılıksız stdio sunucu şablonu) + mcp.json kaydı
"""
import importlib.util
import json
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERVERS_DIR = ROOT / "agent" / "mcp_servers"
_NAME = re.compile(r"^[a-z][a-z0-9_]{1,30}$")

CATALOG = {
    "rea": {"desc": "REA: derlenmiş yazılımı (ikili, Electron/JS, paket) decompile edip kanıtlı çözümler — YALNIZ yetkili hedef; Node>=22 ister, yerel native analiz Ghidra/JDK ister",
            "kw": ["rea", "tersine", "decompile", "disassemble", "binary", "ikili", "electron", "asar", "reverse", "firmware"],
            "install": "npm install --global rea-agents@6.10.1", "command": "npx", "args": ["-y", "rea-agents@6.10.1", "mcp"]},
    "github": {"desc": "GitHub repo, issue, PR, commit işlemleri", "kw": ["github", "repo", "issue", "pr", "pull", "commit", "branch", "dal"],
               "install": "npm install -g @modelcontextprotocol/server-github", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-github"]},
    "filesystem": {"desc": "Dosya okuma/yazma/arama", "kw": ["dosya", "file", "klasor", "dizin", "oku", "yaz", "ara"],
                   "install": "npm install -g @modelcontextprotocol/server-filesystem", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-filesystem", "."]},
    "fetch": {"desc": "Web sayfası çekme / HTTP", "kw": ["web", "http", "url", "sayfa", "indir", "fetch", "site"],
              "install": "pip install mcp-server-fetch", "command": "python", "args": ["-m", "mcp_server_fetch"]},
    "memory": {"desc": "Kalıcı bilgi grafı belleği", "kw": ["bellek", "hafiza", "hatirla", "memory", "graf", "not"],
               "install": "npm install -g @modelcontextprotocol/server-memory", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-memory"]},
    "losmanchos": {"desc": "Bu projenin kendi sunucusu: pano, görev ekleme, durum", "kw": ["gorev", "pano", "durum", "ajan", "losmanchos", "otopilot"],
                   "install": "", "command": "python", "args": ["-m", "agent.mcp_server"]},
    "git": {"desc": "Yerel git deposu: log, diff, commit, branch", "kw": ["git", "commit", "diff", "log", "merge", "checkout", "depo"],
            "install": "pip install mcp-server-git", "command": "python", "args": ["-m", "mcp_server_git"]},
    "time": {"desc": "Saat/zaman dilimi/tarih dönüşümü", "kw": ["saat", "zaman", "tarih", "time", "timezone", "takvim"],
             "install": "pip install mcp-server-time", "command": "python", "args": ["-m", "mcp_server_time"]},
    "sqlite": {"desc": "SQLite veritabanı sorgu/şema", "kw": ["sqlite", "veritabani", "sql", "sorgu", "tablo", "db"],
               "install": "pip install mcp-server-sqlite", "command": "python", "args": ["-m", "mcp_server_sqlite"]},
    "puppeteer": {"desc": "Tarayıcı otomasyonu (JS sayfa, ekran görüntüsü)", "kw": ["tarayici", "browser", "puppeteer", "ekran", "render", "js", "spa"],
                  "install": "npm install -g @modelcontextprotocol/server-puppeteer", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-puppeteer"]},
    "brave-search": {"desc": "Web araması (Brave API)", "kw": ["arama", "search", "web", "brave", "sorgu", "bul"],
                     "install": "npm install -g @modelcontextprotocol/server-brave-search", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-brave-search"]},
    "slack": {"desc": "Slack kanal/mesaj işlemleri", "kw": ["slack", "mesaj", "kanal", "bildirim", "chat"],
              "install": "npm install -g @modelcontextprotocol/server-slack", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-slack"]},
    "postgres": {"desc": "PostgreSQL okuma/sorgu", "kw": ["postgres", "postgresql", "veritabani", "sql", "sorgu"],
                 "install": "npm install -g @modelcontextprotocol/server-postgres", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-postgres"]},
    "sequential-thinking": {"desc": "Adım adım akıl yürütme yardımcısı", "kw": ["dusun", "akil", "reasoning", "plan", "adim", "cozumleme"],
                            "install": "npm install -g @modelcontextprotocol/server-sequential-thinking", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-sequential-thinking"]},
    "everything": {"desc": "Referans/deneme sunucusu (tüm MCP özellikleri)", "kw": ["ornek", "referans", "deneme", "test", "everything"],
                   "install": "npm install -g @modelcontextprotocol/server-everything", "command": "npx", "args": ["-y", "@modelcontextprotocol/server-everything"]},
    "firecrawl": {"desc": "Web'i temiz Markdown olarak çeker (token-dostu scraping)", "kw": ["scrape", "markdown", "temiz", "firecrawl", "sayfa", "crawl", "icerik"],
                  "install": "npm install -g firecrawl-mcp", "command": "npx", "args": ["-y", "firecrawl-mcp"]},
    "exa": {"desc": "Derin/semantik web araması", "kw": ["derin arama", "exa", "semantik", "arastirma", "research", "kaynak"],
            "install": "npm install -g exa-mcp-server", "command": "npx", "args": ["-y", "exa-mcp-server"]},
    "context7": {"desc": "Güncel kütüphane/paket dokümanı", "kw": ["dokuman", "kutuphane", "context7", "api docs", "surum", "paket doc"],
                 "install": "npm install -g @upstash/context7-mcp", "command": "npx", "args": ["-y", "@upstash/context7-mcp"]},
    "notion": {"desc": "Notion sayfa/veritabanı işlemleri", "kw": ["notion", "not", "sayfa", "veritabani", "doc"],
               "install": "npm install -g @notionhq/notion-mcp-server", "command": "npx", "args": ["-y", "@notionhq/notion-mcp-server"]},
    "linear": {"desc": "Linear issue/görev yönetimi", "kw": ["linear", "issue", "gorev", "ticket", "sprint"],
               "install": "npm install -g mcp-linear", "command": "npx", "args": ["-y", "mcp-linear"]},
    "sentry": {"desc": "Sentry hata/log sorgulama", "kw": ["sentry", "hata", "log", "error", "crash", "izleme"],
               "install": "npm install -g @sentry/mcp-server", "command": "npx", "args": ["-y", "@sentry/mcp-server"]},
}


def _norm(s):
    return (s or "").lower().translate(str.maketrans("çğıöşü", "cgiosu"))


def installed(name):
    """Sunucu zaten kullanılabilir mi? (ajan kuruluyu tekrar kurmaya çalışmasın).
    python -m <mod>: modül import edilebiliyor mu; npx/node vb.: komut PATH'te mi."""
    e = CATALOG.get(name)
    if not e:
        return False
    cmd = e.get("command", "")
    args = e.get("args", [])
    if cmd == "python" and "-m" in args:
        mod = args[args.index("-m") + 1]
        try:
            if importlib.util.find_spec(mod) is not None:
                return True
            return importlib.util.find_spec(mod.split(".")[0]) is not None
        except (ImportError, ValueError, ModuleNotFoundError):
            return False
    return bool(shutil.which(cmd)) if cmd else True


def suggest(text, limit=3):
    words = set(re.findall(r"\w+", _norm(text)))
    scored = []
    for name, e in CATALOG.items():
        score = sum(1 for k in e["kw"] if k in words or any(w.startswith(k) for w in words if len(k) > 3))
        if score:
            scored.append((score, name))
    scored.sort(key=lambda x: (-x[0], x[1]))
    # kurulu-farkındalık: ajan öneriyi görünce zaten kuruluyu tekrar kurmaz
    return [{"name": n, "desc": CATALOG[n]["desc"], "score": s, "installed": installed(n)}
            for s, n in scored[:limit]]


def ensure(name, calistir=False):
    e = CATALOG.get(name)
    if not e:
        raise KeyError("katalogda yok: %s" % name)
    if not calistir or not e["install"]:
        return e["install"] or "(kurulum gerekmez)"
    if installed(name):
        return "(zaten kurulu: %s)" % name   # tekrar kurma (token/zaman tasarrufu)
    r = subprocess.run(e["install"], shell=True, capture_output=True, text=True, timeout=300)
    return (r.stdout + r.stderr).strip()[-2000:]


TEMPLATE = '''"""{desc}  (otomatik üretildi: agent/mcp_hub.create_server)"""
import json
import sys

TOOLS = {{"{name}_ornek": ("Örnek araç — gövdeyi doldurun.", {{"type": "object", "properties": {{"girdi": {{"type": "string"}}}}, "required": []}})}}


def _call(tool, args):
    if tool == "{name}_ornek":
        return "ornek: %s" % args.get("girdi", "")
    raise ValueError("bilinmeyen araç")


def main():
    for line in sys.stdin:
        try:
            m = json.loads(line)
        except ValueError:
            continue
        rid, meth = m.get("id"), m.get("method")
        if rid is None:
            continue
        try:
            if meth == "initialize":
                r = {{"protocolVersion": "2025-06-18", "capabilities": {{"tools": {{}}}}, "serverInfo": {{"name": "{name}", "version": "1"}}}}
            elif meth == "tools/list":
                r = {{"tools": [{{"name": k, "description": d, "inputSchema": s}} for k, (d, s) in TOOLS.items()]}}
            elif meth == "tools/call":
                p = m.get("params", {{}})
                r = {{"content": [{{"type": "text", "text": str(_call(p.get("name"), p.get("arguments") or {{}}))}}]}}
            elif meth == "ping":
                r = {{}}
            else:
                raise ValueError("desteklenmiyor: %s" % meth)
            out = {{"jsonrpc": "2.0", "id": rid, "result": r}}
        except Exception as e:
            out = {{"jsonrpc": "2.0", "id": rid, "error": {{"code": -32000, "message": str(e)}}}}
        print(json.dumps(out), flush=True)


if __name__ == "__main__":
    main()
'''


def create_server(name, desc="", register=True):
    if not _NAME.match(name or ""):
        raise ValueError("geçersiz ad (küçük harf/rakam/_, 2-31 kr)")
    path = SERVERS_DIR / (name + ".py")
    if path.exists():
        raise FileExistsError(str(path))
    SERVERS_DIR.mkdir(parents=True, exist_ok=True)
    path.write_text(TEMPLATE.format(name=name, desc=(desc or name).replace('"', "'")[:200]), encoding="utf-8")
    if register:
        cfg_path = ROOT / "mcp.json"
        cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if cfg_path.exists() else {}
        cfg.setdefault("servers", {})[name] = {"command": "python", "args": ["-m", "agent.mcp_servers." + name]}
        cfg_path.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    return str(path.relative_to(ROOT))


def _cli(argv):
    """python -m agent.mcp_hub <alt> ...
      suggest <görev metni>   görev başına ≤2 ilgili MCP (ad/açıklama/kurulu)
      ensure  <ad> [--kur]    kurulu değilse kurulum komutu (ya da --kur ile kur)
      liste                   tüm katalog
    """
    if not argv or argv[0] in ("-h", "--help"):
        print(_cli.__doc__); return 0
    alt = argv[0]
    if alt == "liste":
        for ad, v in sorted(CATALOG.items()):
            print(f"{'✓' if installed(ad) else ' '} {ad:20} {v['desc']}")
        return 0
    if alt == "suggest":
        metin = " ".join(argv[1:]).strip()
        if not metin:
            print("kullanım: suggest <görev metni>"); return 2
        s = suggest(metin)[:2]
        if not s:
            print("eşleşen MCP yok"); return 0
        for m in s:
            print(f"{'✓kurulu' if m['installed'] else '✗kur   '}  {m['name']:14} {m['desc']}")
        return 0
    if alt == "ensure":
        if len(argv) < 2:
            print("kullanım: ensure <ad> [--kur]"); return 2
        try:
            print(ensure(argv[1], calistir="--kur" in argv[2:]))
        except KeyError:
            print(f"katalogda yok: {argv[1]}"); return 2
        return 0
    print(f"bilinmeyen alt komut: {alt}"); return 2


if __name__ == "__main__":  # pragma: no cover
    import sys as _sys
    raise SystemExit(_cli(_sys.argv[1:]))
