"""Kod grafı: her .py dosyası bir DÜĞÜM, importlar KENAR.

Amaç: ajan/insan her oturumda tüm dosyaları okumasın. Önce harita (CODEMAP.md veya
`python -m agent.codegraph ...`), sonra yalnız ilgili düğüm + komşuları.

Artımlı: düğüm önbelleği `state/codegraph.json` (git'e girmez) içeriğin sha1'ini tutar;
sadece değişen dosyalar yeniden ayrıştırılır. Sorgular önbelleği kendiliğinden tazeler,
yani "bayat harita" olmaz.

Komutlar:
  python -m agent.codegraph build            # tazele + CODEMAP.md yaz
  python -m agent.codegraph show <dosya>     # düğüm + kime bağlı + kimler ona bağlı
  python -m agent.codegraph find <kelime>    # özet/sembol/yolda arama
  python -m agent.codegraph impact <dosya>   # değişirse etkilenenler + koşulacak testler
  python -m agent.codegraph orphans          # kimsenin kullanmadığı (ölü) dosyalar
  python -m agent.codegraph check            # grafın CODEMAP.md ile uyumu (çıkış kodu)

Programatik (ajan içi):
  from agent import codegraph as cg
  cg.prompt_context(query)   # evrim/görev promptuna kısa harita
  cg.impact_text(path)       # değişim etki özeti
"""
from __future__ import annotations

import ast
import hashlib
import json
import sys
from pathlib import Path
from typing import Dict, List, Optional, Set

ROOT = Path(__file__).resolve().parent.parent
CACHE = ROOT / "state" / "codegraph.json"
CODEMAP = ROOT / "CODEMAP.md"
SKIP_DIRS = {".git", "state", "download", "download_denizli", "apk", "node_modules",
             "__pycache__", ".venv", "venv", "build", "dist", "lineage", "reports", "inbox"}
VERSION = 2


def _iter_py(root: Path):
    for p in sorted(root.rglob("*.py")):
        rel = p.relative_to(root)
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in rel.parts[:-1]):
            continue
        yield rel.as_posix()


def _judge_files(root: Path) -> Set[str]:
    """Hakem dosyaları (config.py'deki judge_files) — metin olarak oku, import etme."""
    try:
        src = (root / "config.py").read_text(encoding="utf-8", errors="replace")
        tree = ast.parse(src)
    except Exception:
        return set()
    out: Set[str] = set()
    for node in ast.walk(tree):
        name = None
        if isinstance(node, ast.Assign) and node.targets and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
        if name == "judge_files":
            for c in ast.walk(node):
                if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value.endswith(".py"):
                    out.add(c.value)
    return out


def _resolve(mod: str, level: int, rel: str, files: Set[str]) -> Optional[str]:
    """Import adını yerel dosya yoluna çevir (yoksa None = dış kütüphane)."""
    if level:
        base = rel.split("/")[:-1]
        base = base[: len(base) - (level - 1)] if level > 1 else base
        parts = base + (mod.split(".") if mod else [])
    else:
        parts = mod.split(".") if mod else []
    while parts:
        cand = "/".join(parts)
        for c in (cand + ".py", cand + "/__init__.py"):
            if c in files:
                return c
        parts = parts[:-1]  # from a.b import c -> a/b.py'yi yakala
    return None


def _parse(path: Path, rel: str, files: Set[str]) -> dict:
    src = path.read_text(encoding="utf-8", errors="replace")
    node: dict = {"lines": src.count("\n") + 1, "summary": "", "symbols": [], "imports": [], "error": "",
                  "main": "__name__ == \"__main__\"" in src or "__name__ == '__main__'" in src}
    try:
        tree = ast.parse(src)
    except SyntaxError as exc:
        node["error"] = f"syntax: {exc.msg} (satır {exc.lineno})"
        return node
    doc = ast.get_docstring(tree) or ""
    node["summary"] = doc.strip().splitlines()[0][:160] if doc.strip() else ""
    deps: Set[str] = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                t = _resolve(a.name, 0, rel, files)
                if t:
                    deps.add(t)
        elif isinstance(n, ast.ImportFrom):
            base = _resolve(n.module or "", n.level, rel, files)
            if base:
                deps.add(base)
            for a in n.names:  # from agent import method -> agent/method.py
                sub = (n.module + "." if n.module else "") + a.name
                t = _resolve(sub, n.level, rel, files)
                if t and t != base and t.endswith(a.name + ".py"):
                    deps.add(t)
    deps.discard(rel)
    node["imports"] = sorted(deps)
    for n in tree.body:
        if isinstance(n, ast.ClassDef):
            methods = [m.name for m in n.body if isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef))]
            node["symbols"].append({"kind": "class", "name": n.name, "line": n.lineno,
                                    "end": getattr(n, "end_lineno", n.lineno), "methods": methods[:30]})
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node["symbols"].append({"kind": "def", "name": n.name, "line": n.lineno,
                                    "end": getattr(n, "end_lineno", n.lineno)})
    return node


def _load_cache(root: Path) -> dict:
    cache = root / "state" / "codegraph.json"
    try:
        data = json.loads(cache.read_text(encoding="utf-8"))
        if data.get("version") == VERSION:
            return data
    except Exception:
        pass
    return {"version": VERSION, "nodes": {}}


def update(root: Path = ROOT) -> dict:
    """Grafı artımlı tazele. Dönüş: {"nodes": {...}, "changed": [...], "removed": [...]}."""
    files = set(_iter_py(root))
    data = _load_cache(root)
    nodes: Dict[str, dict] = data["nodes"]
    changed: List[str] = []
    sig = _sig(files)  # dosya kümesi değiştiyse import çözümü için hepsi tazelenir
    for rel in sorted(files):
        raw = (root / rel).read_bytes()
        h = hashlib.sha1(raw).hexdigest()
        old = nodes.get(rel)
        if old and old.get("sha") == h and old.get("files_sig") == sig:
            continue
        n = _parse(root / rel, rel, files)
        n["sha"] = h
        n["files_sig"] = sig
        nodes[rel] = n
        changed.append(rel)
    removed = [r for r in list(nodes) if r not in files]
    for r in removed:
        del nodes[r]
    judge = _judge_files(root)
    for rel, n in nodes.items():
        n["dynamic"] = _is_dynamic(rel)
        n["kind"] = "test" if rel.startswith("tests/") or rel.split("/")[-1].startswith("test_") else "src"
        n["judge"] = rel in judge
    # ters kenarlar
    for n in nodes.values():
        n["imported_by"] = []
    for rel, n in nodes.items():
        for d in n["imports"]:
            if d in nodes:
                nodes[d]["imported_by"].append(rel)
    for n in nodes.values():
        n["imported_by"].sort()
    data["nodes"] = nodes
    cache = root / "state" / "codegraph.json"
    cache.parent.mkdir(parents=True, exist_ok=True)
    cache.write_text(json.dumps(data, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    return {"nodes": nodes, "changed": changed, "removed": removed}


def _is_dynamic(rel: str) -> bool:
    """Import edilmeden yüklenenler: tools/*.py (registry autoload), agent/ext_*.py, agent/domains/*, plugins."""
    parts = rel.split("/")
    if parts[0] == "tools" and len(parts) == 2 and not parts[1].startswith("_"):
        return True
    if rel.startswith("agent/ext_") or rel.startswith("agent/domains/"):
        return True
    return False


def orphans(nodes: Dict[str, dict]) -> List[str]:
    """Gerçek öksüzler: kimse import etmiyor, dinamik yüklenmiyor, giriş noktası değil."""
    out = []
    for rel, n in sorted(nodes.items()):
        if n["kind"] != "src" or n["imported_by"] or n["dynamic"] or n.get("main"):
            continue
        if rel.endswith("__init__.py") or rel in ("losmanchos.py", "config.py", "setup.py"):
            continue
        out.append(rel)
    return out


def _sig(files: Set[str]) -> str:
    return hashlib.sha1("\n".join(sorted(files)).encode()).hexdigest()[:12]


def impact(nodes: Dict[str, dict], target: str) -> dict:
    """target değişirse: dolaylı olarak etkilenen dosyalar + koşulması gereken testler."""
    seen: Set[str] = set()
    stack = [target]
    while stack:
        cur = stack.pop()
        for up in nodes.get(cur, {}).get("imported_by", []):
            if up not in seen:
                seen.add(up)
                stack.append(up)
    seen.discard(target)
    tests = sorted(r for r in seen if nodes[r]["kind"] == "test")
    src = sorted(r for r in seen if nodes[r]["kind"] != "test")
    return {"target": target, "affected_src": src, "tests": tests}


def render_codemap(nodes: Dict[str, dict]) -> str:
    """Tek dosyalık YALIN harita: düğüm başına 1 satır (token dostu). Kenarlar için CLI: show/impact."""
    out = ["# CODEMAP (otomatik, elle düzenleme)",
           "",
           "Düğüm başına 1 satır: `dosya (satır) ←kullanan sayısı — özet`. 🔒 = hakem dosyası (ajan değiştiremez).",
           "Ayrıntı/bağlantı için dosyayı açma: `python -m agent.codegraph show|impact|find ...`. Yenile: `build`.",
           ""]
    groups: Dict[str, List[str]] = {}
    for rel, n in nodes.items():
        if n["kind"] == "test" or n["lines"] <= 1:
            continue
        groups.setdefault(rel.split("/")[0] if "/" in rel else "(kök)", []).append(rel)
    for g in sorted(groups):
        out.append(f"## {g}")
        for rel in sorted(groups[g]):
            n = nodes[rel]
            users = len([u for u in n["imported_by"] if nodes[u]["kind"] != "test"])
            tag = ("🔒" if n["judge"] else "") + ("⚡" if n.get("dynamic") else "")
            name = rel.split("/", 1)[1] if "/" in rel else rel
            summ = (n["summary"] or "").rstrip(".")[:70]
            out.append(f"- {name}{tag} ({n['lines']}) ←{users} {summ}".rstrip())
        out.append("")
    ntest = sum(1 for n in nodes.values() if n["kind"] == "test")
    out.append(f"⚡ = dinamik yüklenir (import yok). Toplam: {len(nodes) - ntest} kaynak, {ntest} test.")
    return "\n".join(out) + "\n"


def _fmt_node(rel: str, n: dict) -> str:
    lines = [f"{rel}{' 🔒 HAKEM' if n['judge'] else ''}  ({n['lines']} satır, {n['kind']})",
             f"  özet: {n['summary'] or '-'}"]
    if n.get("error"):
        lines.append(f"  HATA: {n['error']}")
    for s in n["symbols"][:40]:
        extra = f" [{', '.join(s['methods'][:8])}{'…' if len(s.get('methods', [])) > 8 else ''}]" if s["kind"] == "class" else ""
        lines.append(f"  {s['kind']} {s['name']}  L{s['line']}-{s['end']}{extra}")
    lines.append("  → bağımlı: " + (", ".join(n["imports"]) or "-"))
    lines.append("  ← kullanan: " + (", ".join(n["imported_by"]) or "-"))
    return "\n".join(lines)


def load_nodes(root: Path = ROOT) -> Dict[str, dict]:
    """Güncel graf düğümleri (artımlı önbellek)."""
    return update(root)["nodes"]


def find_nodes(nodes: Dict[str, dict], query: str, limit: int = 12) -> List[str]:
    """Özet/sembol/yolda alt dize araması; en alakalı yollar."""
    q = (query or "").lower().strip()
    if not q:
        return []
    hits = []
    for rel, n in nodes.items():
        hay = " ".join([rel, n.get("summary") or ""] + [s["name"] for s in n.get("symbols") or []]).lower()
        if q in hay or any(part in hay for part in q.split() if len(part) > 2):
            hits.append(rel)
            if len(hits) >= limit:
                break
    return hits


def impact_text(target: str, root: Path = ROOT, nodes: Optional[Dict[str, dict]] = None) -> str:
    """Tek dosya için insan/LLM okunaklı etki özeti."""
    nodes = nodes or load_nodes(root)
    key = target.replace("\\", "/").lstrip("./")
    if key not in nodes:
        hits = [r for r in nodes if key in r]
        if len(hits) == 1:
            key = hits[0]
        else:
            return f"(graf: düğüm yok {target})"
    r = impact(nodes, key)
    n = nodes[key]
    lines = [
        f"GRAF ETKİ: {key} ({n.get('lines', '?')} satır, kind={n.get('kind')})",
        f"  ← doğrudan kullanan: {', '.join(n.get('imported_by') or []) or '-'}",
        f"  → import: {', '.join(n.get('imports') or []) or '-'}",
        f"  etkilenen kaynak: {', '.join(r['affected_src'][:12]) or '-'}",
        f"  koşulacak test: {', '.join(r['tests'][:12]) or '-'}",
    ]
    if n.get("judge"):
        lines.append("  🔒 HAKEM DOSYASI — ajan değiştiremez")
    return "\n".join(lines)


def prompt_context(query: str = "", budget_chars: int = 1800, root: Path = ROOT) -> str:
    """Evrim/görev promptuna gömülecek kısa kod grafı özeti.

    Ajan bunu okuyunca rastgele dosya gezmek yerine önce ilgili düğüm + komşulara gider.
    """
    try:
        nodes = load_nodes(root)
    except Exception as e:
        return f"(kod grafı yok: {e})"
    lines = ["## KOD GRAFI (codegraph — önce bunu kullan, tüm dosyaları okuma)"]
    q = (query or "").strip()
    targets = find_nodes(nodes, q, limit=8) if q else []
    if not targets:
        # sorgu yoksa: en çok kullanılan src düğümler
        scored = sorted(
            ((len(n.get("imported_by") or []), rel) for rel, n in nodes.items() if n.get("kind") == "src"),
            reverse=True,
        )
        targets = [rel for _, rel in scored[:6]]
    for rel in targets:
        n = nodes.get(rel) or {}
        users = len([u for u in (n.get("imported_by") or []) if (nodes.get(u) or {}).get("kind") != "test"])
        tag = "🔒" if n.get("judge") else ""
        summ = (n.get("summary") or "")[:60]
        lines.append(f"- {rel}{tag} ←{users} {summ}".rstrip())
        # komşular (1 hop)
        neigh = list(dict.fromkeys((n.get("imports") or [])[:4] + (n.get("imported_by") or [])[:4]))
        if neigh:
            lines.append(f"  komşu: {', '.join(neigh[:8])}")
    # öksüz uyarısı (kısa)
    o = orphans(nodes)[:5]
    if o:
        lines.append("öksüz aday: " + ", ".join(o))
    text = "\n".join(lines)
    if len(text) > budget_chars:
        text = text[: budget_chars - 20] + "\n…(kısaltıldı)"
    return text



def main(argv: Optional[List[str]] = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    cmd = argv[0] if argv else "build"
    res = update()
    nodes = res["nodes"]
    if cmd == "build":
        CODEMAP.write_text(render_codemap(nodes), encoding="utf-8")
        print(f"graf: {len(nodes)} düğüm, {len(res['changed'])} yeniden okundu, "
              f"{len(res['removed'])} silindi → CODEMAP.md")
        return 0
    if cmd == "orphans":
        o = orphans(nodes)
        print("\n".join(o) if o else "öksüz yok")
        return 0
    if cmd == "check":
        want = render_codemap(nodes)
        have = CODEMAP.read_text(encoding="utf-8") if CODEMAP.exists() else ""
        if want == have:
            print("CODEMAP güncel")
            return 0
        print("CODEMAP bayat: `python -m agent.codegraph build` çalıştır")
        return 1
    if cmd in ("show", "impact") and len(argv) > 1:
        key = argv[1].replace("\\", "/").lstrip("./")
        if key not in nodes:
            hits = [r for r in nodes if key in r]
            if len(hits) != 1:
                print(f"düğüm yok: {key}" + (f" (adaylar: {', '.join(hits[:8])})" if hits else ""))
                return 2
            key = hits[0]
        if cmd == "show":
            print(_fmt_node(key, nodes[key]))
        else:
            r = impact(nodes, key)
            print(f"{key} değişirse etkilenen kaynak: {', '.join(r['affected_src']) or '-'}")
            print("koşulacak testler: " + (" ".join(r["tests"]) or "-"))
        return 0
    if cmd == "find" and len(argv) > 1:
        q = argv[1].lower()
        for rel, n in nodes.items():
            hay = " ".join([rel, n["summary"]] + [s["name"] for s in n["symbols"]]).lower()
            if q in hay:
                print(f"{rel} — {n['summary'] or '-'}")
        return 0
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
