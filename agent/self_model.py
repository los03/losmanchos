"""Ajanın kendi kod tabanının haritası. LLM'e enjekte edilir."""

import ast
import re
from pathlib import Path
from typing import Dict, List

from config import CONFIG


class SelfModel:
    def __init__(self):
        self.base = CONFIG.base_dir
        self._cache: Dict[str, dict] = {}
        self._dirty = True

    def invalidate(self):
        self._dirty = True

    def scan(self) -> Dict[str, dict]:
        """Tüm .py dosyalarını AST ile tara."""
        if not self._dirty and self._cache:
            return self._cache
        files = {}
        for py in self.base.rglob("*.py"):
            if any(p in str(py) for p in (
                "state", "tests", "__pycache__", ".git",
                "_pre_evolution_backup", "plugins",
            )):
                continue
            try:
                info = self._analyze_file(py)
                if info:
                    files[str(py.relative_to(self.base))] = info
            except Exception:
                pass
        self._cache = files
        self._dirty = False
        return files

    def _analyze_file(self, path: Path) -> dict:
        try:
            text = path.read_text(errors="ignore")
            tree = ast.parse(text)
        except SyntaxError:
            return None

        funcs, classes, imports = [], [], []
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef):
                args = [a.arg for a in node.args.args]
                funcs.append({"name": node.name, "args": args[:5], "line": node.lineno})
            elif isinstance(node, ast.ClassDef):
                classes.append({"name": node.name, "line": node.lineno})
            elif isinstance(node, ast.Import):
                imports.extend(a.name for a in node.names)
            elif isinstance(node, ast.ImportFrom):
                if node.module:
                    imports.append(node.module)

        doc = ast.get_docstring(tree) or ""
        return {
            "path": str(path.relative_to(self.base)),
            "lines": len(text.splitlines()),
            "size": path.stat().st_size,
            "doc": doc[:150],
            "functions": funcs[:15],
            "classes": classes[:10],
            "imports": list(set(imports))[:15],
            "protected": any(str(path).endswith(p) for p in CONFIG.protected_files),
        }

    def prompt_context(self, budget_chars: int = 3500) -> str:
        """LLM'e verilecek özet — kompakt."""
        files = self.scan()
        lines = ["## KENDİ KOD TABANIN (base_dir: {})".format(self.base)]
        lines.append(f"Toplam {len(files)} Python dosyası.\n")

        ordered = sorted(
            files.values(),
            key=lambda x: (x["protected"], x["size"]),
            reverse=True,
        )
        total = 0
        for f in ordered:
            fn = ", ".join(x["name"] for x in f["functions"][:6])
            cls = ", ".join(x["name"] for x in f["classes"][:3])
            prot = " 🔒" if f["protected"] else ""
            lines.append(f"- `{f['path']}`{prot} ({f['lines']} satır)")
            if f["doc"]:
                lines.append(f"    {f['doc'][:80]}")
            if cls:
                lines.append(f"    sınıflar: {cls}")
            if fn:
                lines.append(f"    fonksiyonlar: {fn}")
            total += sum(len(l) for l in lines[-3:])
            if total > budget_chars:
                lines.append("... (daha fazla dosya var, /self tree ile gör)")
                break
        return "\n".join(lines)

    def describe_file(self, rel_path: str, max_lines: int = 200) -> str:
        """Tek dosyayı LLM'e göster."""
        p = self.base / rel_path
        if not p.exists():
            return f"❌ Dosya yok: {rel_path}"
        try:
            text = p.read_text(errors="replace")
        except Exception as e:
            return f"❌ Okuma: {e}"
        lines = text.splitlines()
        if len(lines) > max_lines:
            head = "\n".join(lines[:max_lines // 2])
            tail = "\n".join(lines[-max_lines // 2:])
            return f"```python\n{head}\n# ... ({len(lines) - max_lines} satır) ...\n{tail}\n```"
        return f"```python\n{text}\n```"

    def find_symbol(self, name: str) -> List[dict]:
        """Sembol nerede tanımlı?"""
        hits = []
        for f in self.scan().values():
            for fn in f["functions"]:
                if fn["name"] == name:
                    hits.append({"file": f["path"], "line": fn["line"], "kind": "func"})
            for cls in f["classes"]:
                if cls["name"] == name:
                    hits.append({"file": f["path"], "line": cls["line"], "kind": "class"})
        return hits


_MODEL = None


def get_self_model() -> SelfModel:
    global _MODEL
    if _MODEL is None:
        _MODEL = SelfModel()
    return _MODEL
