# -*- coding: utf-8 -*-
"""Yatay gen aktarımı: GitHub deposundan TEK, kendi kendine yeten fonksiyon çıkar,
karantinada test et, geçerse agent/ext_<ad>.py olarak tut.

Güvenlik hattı (sırayla, biri düşerse aday reddedilir):
  1. LİSANS: sadece izinli (MIT/Apache-2.0/BSD/ISC/Unlicense/CC0). GPL ailesi ve bilinmeyen RED.
  2. STATİK TARAMA: import ALLOWLIST (saf hesaplama stdlib'i), eval/exec/open/getattr/... YASAK,
     dunder öznitelik erişimi YASAK. Fonksiyon kendi kendine yetmeli (tanımsız isim yok).
  3. TEST: LLM test yazar (enjekte edilen `llm` çağrılabilir; ağ yok). Test de taranır, en az 2
     ANLAMLI test (assert yok / sabit assert sayılmaz) ve karantinada geçmeli (zaman aşımlı alt süreç).
  4. TERFİ: agent/ext_<ad>.py + tests/test_ext_<ad>.py + THIRD_PARTY.md atıf; terfi sonrası
     test bir kez daha çalışır, kırılırsa dosyalar geri silinir.

Not: karantina işletim sistemi izolasyonu DEĞİL; koruma statik taramaya + allowlist'e dayanır
(kod dosya/ağ/süreç erişemez). Ağ ve LLM çağrıları bu modülde yok: çağıran enjekte eder.
"""
import ast
import re
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Callable, Optional

SAFE_IMPORTS = {
    "re", "json", "math", "itertools", "functools", "collections", "dataclasses", "typing",
    "string", "textwrap", "datetime", "hashlib", "base64", "difflib", "heapq", "bisect",
    "operator", "statistics", "decimal", "fractions", "enum", "copy", "unicodedata",
    "urllib.parse", "html", "colorsys", "random",
}
BANNED_CALLS = {
    "eval", "exec", "compile", "__import__", "open", "input", "getattr", "setattr", "delattr",
    "globals", "locals", "vars", "breakpoint", "exit", "quit", "memoryview",
}
_SKIP_DIRS = {".git", "__pycache__", "tests", "test", "venv", ".venv", "node_modules",
              "build", "dist", "docs", "examples"}
_ALLOWED_LICENSES = {"MIT", "Apache-2.0", "BSD", "ISC", "Unlicense", "CC0"}


# ───────────────────────── 1) LİSANS ─────────────────────────
def detect_license(repo_dir: Path) -> tuple:
    """-> (spdx_veya_None, izinli_mi). LICENSE/COPYING/LICENCE dosyasının ilk 4KB'ına bakar."""
    repo_dir = Path(repo_dir)
    for f in sorted(repo_dir.iterdir()) if repo_dir.exists() else []:
        if f.is_file() and re.match(r"(?i)^(license|licence|copying|unlicense)", f.name):
            try:
                t = f.read_text(encoding="utf-8", errors="ignore")[:4096].lower()
            except Exception:
                continue
            if "gnu general public" in t or "gnu affero" in t or "gnu lesser" in t:
                return "GPL-family", False
            if "apache license" in t and "2.0" in t:
                spdx = "Apache-2.0"
            elif "this is free and unencumbered software" in t or "unlicense" in t:
                spdx = "Unlicense"
            elif "cc0" in t:
                spdx = "CC0"
            elif "permission is hereby granted, free of charge" in t:
                spdx = "MIT"
            elif "redistribution and use in source and binary forms" in t:
                spdx = "BSD"
            elif "permission to use, copy, modify, and/or distribute" in t:
                spdx = "ISC"
            else:
                return None, False
            return spdx, spdx in _ALLOWED_LICENSES
    return None, False


# ───────────────────────── 2) STATİK TARAMA ─────────────────────────
def scan_safety(source: str) -> list:
    """Sorun listesi (boş = temiz). Import allowlist + yasak çağrılar + dunder erişimi."""
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        return [f"sözdizimi: {e.msg}"]
    problems = []
    for n in ast.walk(tree):
        if isinstance(n, ast.Import):
            for a in n.names:
                if a.name not in SAFE_IMPORTS and a.name.split(".")[0] not in SAFE_IMPORTS - {"urllib.parse"}:
                    problems.append(f"yasak import: {a.name}")
        elif isinstance(n, ast.ImportFrom):
            mod = n.module or ""
            if n.level or not (mod in SAFE_IMPORTS or mod.split(".")[0] in SAFE_IMPORTS - {"urllib.parse"}):
                problems.append(f"yasak import: {'.' * n.level}{mod}")
        elif isinstance(n, ast.Call):
            f = n.func
            name = f.id if isinstance(f, ast.Name) else (f.attr if isinstance(f, ast.Attribute) else "")
            if name in BANNED_CALLS:
                problems.append(f"yasak çağrı: {name}()")
        elif isinstance(n, ast.Attribute) and n.attr.startswith("__") and n.attr.endswith("__"):
            problems.append(f"dunder erişimi: .{n.attr}")
        elif isinstance(n, ast.Name) and n.id in ("__builtins__", "__loader__", "__spec__"):
            problems.append(f"yasak isim: {n.id}")
    return sorted(set(problems))


# ───────────────────────── ADAY ÇIKARMA ─────────────────────────
def _used_names(fn) -> set:
    return {n.id for n in ast.walk(fn) if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)}


def extract_candidates(repo_dir: Path, max_files: int = 300, max_lines: int = 80,
                       limit: int = 20) -> list:
    """Depodan kendi kendine yeten, güvenli, tek fonksiyonlu adaylar.
    [{file, name, lineno, doc, source}] — dokümanlı olanlar önde."""
    from agent.test_runner import undefined_names
    repo_dir = Path(repo_dir)
    out = []
    files = [f for f in sorted(repo_dir.rglob("*.py"))
             if not (set(f.relative_to(repo_dir).parts[:-1]) & _SKIP_DIRS)
             and not f.name.startswith(("test_", "setup", "conftest"))][:max_files]
    for f in files:
        try:
            text = f.read_text(encoding="utf-8")
            tree = ast.parse(text)
        except Exception:
            continue
        imports = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        for fn in tree.body:
            if not isinstance(fn, ast.FunctionDef) or fn.decorator_list or fn.name.startswith("_"):
                continue
            span = (fn.end_lineno or fn.lineno) - fn.lineno + 1
            if span < 3 or span > max_lines:
                continue
            used = _used_names(fn)
            needed = []
            for imp in imports:
                bound = {(a.asname or a.name).split(".")[0] for a in imp.names}
                if bound & used:
                    needed.append(ast.get_source_segment(text, imp))
            src = "\n".join(needed) + ("\n\n" if needed else "") + ast.get_source_segment(text, fn) + "\n"
            if undefined_names(src) or scan_safety(src):
                continue
            out.append({"file": str(f.relative_to(repo_dir)), "name": fn.name, "lineno": fn.lineno,
                        "doc": ast.get_docstring(fn) or "", "source": src})
    out.sort(key=lambda c: (not c["doc"], c["file"], c["lineno"]))
    return out[:limit]


# ───────────────────────── 3) TEST + 4) TERFİ ─────────────────────────
def _slug(name: str) -> str:
    return re.sub(r"\W", "_", name).strip("_").lower()


def _code_block(text: str) -> str:
    m = re.search(r"```(?:python|py)?\s*\n(.*?)```", text or "", re.S)
    return (m.group(1) if m else (text or "")).strip() + "\n"


def build_test_prompt(candidate: dict) -> str:
    return (
        "Aşağıdaki Python fonksiyonu için pytest test dosyası yaz.\n"
        f"Kurallar: SADECE `from mod import {candidate['name']}` ve stdlib/pytest kullan; dosya, ağ, süreç YOK; "
        "en az 2 test; her testte GERÇEK assert (sabit assert YASAK); sınır durumları dahil. "
        "Sadece ```python bloğu döndür.\n\n```python\n" + candidate["source"] + "```"
    )


def _run_pytest(cwd: Path, test_file: str, timeout: int = 60) -> tuple:
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin", "HOME": str(cwd), "PYTHONDONTWRITEBYTECODE": "1"}
    try:
        r = subprocess.run([sys.executable, "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider",
                            test_file], cwd=str(cwd), capture_output=True, text=True, timeout=timeout, env=env)
    except subprocess.TimeoutExpired:
        return False, "zaman aşımı"
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or ""))[-400:]


def transplant(candidate: dict, repo: str, license_spdx: Optional[str], llm: Callable[[str], str],
               base_dir: Path, commit_sha: str = "") -> dict:
    """Adayı karantinada doğrula, geçerse base_dir/agent/ext_<ad>.py olarak terfi ettir.
    -> {ok, stage, reason, name?, module?}. Hiçbir aşamada istisna fırlatmaz."""
    from agent.evolution_engine import _is_meaningful_test
    base_dir = Path(base_dir)
    fail = lambda stage, reason: {"ok": False, "stage": stage, "reason": reason}

    if license_spdx not in _ALLOWED_LICENSES:
        return fail("lisans", f"izinsiz/bilinmeyen lisans: {license_spdx}")
    probs = scan_safety(candidate["source"])
    if probs:
        return fail("tarama", "; ".join(probs[:3]))
    slug = _slug(candidate["name"])
    if not slug:
        return fail("ad", "geçersiz ad")
    mod_path = base_dir / "agent" / f"ext_{slug}.py"
    test_path = base_dir / "tests" / f"test_ext_{slug}.py"
    if mod_path.exists():
        return fail("ad", f"zaten var: ext_{slug}")

    try:
        test_src = _code_block(llm(build_test_prompt(candidate)))
    except Exception as e:
        return fail("llm", f"{type(e).__name__}: {str(e)[:80]}")
    test_src = test_src.replace(f"from ext_{slug} import", "from mod import")
    tprobs = [p for p in scan_safety(test_src.replace("import pytest", "")) if "pytest" not in p
              and not p.startswith("yasak import: mod")]
    if tprobs:
        return fail("test_tarama", "; ".join(tprobs[:3]))
    try:
        ttree = ast.parse(test_src)
    except SyntaxError as e:
        return fail("test_tarama", f"sözdizimi: {e.msg}")
    tests = [n for n in ast.walk(ttree) if isinstance(n, ast.FunctionDef) and n.name.startswith("test")]
    good = [t for t in tests if _is_meaningful_test(t)]
    if len(good) < 2 or len(good) < len(tests):
        return fail("test_kalite", f"{len(good)}/{len(tests)} anlamlı test (en az 2, hepsi anlamlı olmalı)")

    header = (f'# Üçüncü taraf: {repo} · {candidate["file"]}:{candidate["lineno"]} · lisans {license_spdx}'
              f'{(" · " + commit_sha[:10]) if commit_sha else ""}\n'
              "# Otomatik aktarıldı (agent/feature_transplant.py); atıf için THIRD_PARTY.md\n")
    with tempfile.TemporaryDirectory(prefix="los_tp_") as q:
        q = Path(q)
        (q / "mod.py").write_text(header + candidate["source"], encoding="utf-8")
        (q / "test_mod.py").write_text(test_src, encoding="utf-8")
        ok, out = _run_pytest(q, "test_mod.py")
        if not ok:
            return fail("karantina_test", out.strip().splitlines()[-1] if out.strip() else "başarısız")

    # terfi
    (base_dir / "agent").mkdir(parents=True, exist_ok=True)
    (base_dir / "tests").mkdir(parents=True, exist_ok=True)
    mod_path.write_text(header + candidate["source"], encoding="utf-8")
    test_path.write_text(re.sub(r"\bfrom mod import\b", f"from agent.ext_{slug} import", test_src)
                         .replace("import mod\n", f"import agent.ext_{slug} as mod\n"), encoding="utf-8")
    ok, out = _run_pytest(base_dir, f"tests/test_ext_{slug}.py")
    if not ok:
        mod_path.unlink(missing_ok=True)
        test_path.unlink(missing_ok=True)
        return fail("terfi_test", "terfi sonrası test kırıldı, geri alındı")
    tp = base_dir / "THIRD_PARTY.md"
    entry = (f"- `agent/ext_{slug}.py` ← {repo} `{candidate['file']}` `{candidate['name']}` "
             f"(lisans {license_spdx}{', ' + commit_sha[:10] if commit_sha else ''})\n")
    tp.write_text((tp.read_text(encoding="utf-8") if tp.exists()
                   else "# Üçüncü taraf kod atıfları\n\n") + entry, encoding="utf-8")
    return {"ok": True, "stage": "terfi", "reason": "", "name": candidate["name"],
            "module": f"agent.ext_{slug}"}


def transplant_from_repo(repo_dir, llm, base_dir, repo_url: str = "", log=print,
                         max_try: int = 3) -> dict:
    """Bir repodan özellik EDİN (orkestratör): lisans → aday çıkar → sırayla dene.
    İlk başarılı terfiyi döndürür. -> {ok, module?, name?, tried, reason?}."""
    from pathlib import Path as _P
    repo_dir = _P(repo_dir)
    spdx, _why = detect_license(repo_dir)
    log(f"   lisans: {spdx or 'bilinmiyor'}")
    if spdx not in _ALLOWED_LICENSES:
        return {"ok": False, "tried": 0, "reason": f"izinsiz lisans: {spdx}"}
    cands = extract_candidates(repo_dir)
    log(f"   {len(cands)} aday fonksiyon bulundu")
    tried = 0
    for c in cands[:max_try]:
        tried += 1
        log(f"   deneniyor: {c.get('name','?')} ({c.get('file','?')})")
        res = transplant(c, repo_url or str(repo_dir), spdx, llm, base_dir)
        if res.get("ok"):
            log(f"   ✓ edinildi: {res['module']}")
            return {"ok": True, "module": res["module"], "name": res.get("name"), "tried": tried}
        log(f"   ✗ {res.get('stage','?')}: {res.get('reason','')[:60]}")
    return {"ok": False, "tried": tried, "reason": "hiçbir aday terfi edemedi"}
