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
  python -m agent.codegraph check            # grafın CODEMAP.md ile uyumu (çıkış kodu)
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
VERSION = 1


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
    node: dict = {"lines": src.count("\n") + 1, "summary": "", "symbols": [], "imports": [], "error": ""}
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
    """İnsan/LLM için tek dosyalık harita (git'te görünür, deterministik)."""
    out = ["# CODEMAP — otomatik üretilir, ELLE DÜZENLEME",
           "",
           "`python -m agent.codegraph build` ile yenilenir. Her satır bir düğüm: "
           "`dosya (satır) — özet` ve `→ bağımlı olduğu` / `← kullananlar`.",
           "Hakem dosyaları 🔒 ile işaretli: ajan değiştiremez.",
           ""]
    groups: Dict[str, List[str]] = {}
    for rel, n in nodes.items():
        if n["kind"] == "test":
            continue
        top = rel.split("/")[0] if "/" in rel else "(kök)"
        groups.setdefault(top, []).append(rel)
    for g in sorted(groups):
        out.append(f"## {g}")
        for rel in sorted(groups[g]):
            n = nodes[rel]
            lock = " 🔒" if n["judge"] else ""
            out.append(f"- **{rel}**{lock} ({n['lines']}) — {n['summary'] or '(özet yok)'}")
            if n["imports"]:
                out.append("  - → " + ", ".join(n["imports"][:12]) + (" …" if len(n["imports"]) > 12 else ""))
            users = [u for u in n["imported_by"] if nodes[u]["kind"] != "test"]
            if users:
                out.append("  - ← " + ", ".join(users[:12]) + (" …" if len(users) > 12 else ""))
            tests = [u for u in n["imported_by"] if nodes[u]["kind"] == "test"]
            if tests:
                out.append("  - test: " + ", ".join(tests[:6]) + (" …" if len(tests) > 6 else ""))
        out.append("")
    ntest = sum(1 for n in nodes.values() if n["kind"] == "test")
    out.append(f"_Toplam: {len(nodes) - ntest} kaynak düğümü, {ntest} test düğümü._")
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
