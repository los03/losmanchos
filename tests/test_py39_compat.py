"""pyproject requires-python >=3.9: f-string ifade kısmında ters bölü (\\) yalnız 3.12+'da
geçerli (PEP 701). Eski Python'da modül hiç yüklenmez (AgentLoop açılmaz). Bu test
depoyu 3.12'de çalışırken bile 3.9 uyumsuzluğunu yakalar."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKIP = {"download", "download_denizli", "skills", "tests", ".git", ".github"}


def _py_files():
    for p in ROOT.rglob("*.py"):
        if not (set(p.relative_to(ROOT).parts) & SKIP):
            yield p


def violations():
    out = []
    for p in _py_files():
        src = p.read_text(encoding="utf-8", errors="replace")
        try:
            tree = ast.parse(src)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.FormattedValue):
                seg = ast.get_source_segment(src, node.value) or ""
                if "\\" in seg:
                    out.append(f"{p.relative_to(ROOT)}:{node.value.lineno}: {seg[:50]!r}")
    return out


def test_fstring_ifadesinde_ters_bolu_yok():
    v = violations()
    assert not v, "f-string ifadesinde '\\' (3.12+ gerektirir):\n" + "\n".join(v)
