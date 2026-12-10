"""Kod değişikliği sonrası test + rollback + commit."""

import ast
import builtins
import subprocess
import shutil
import tempfile
import logging
from pathlib import Path
from typing import Tuple, Optional

log = logging.getLogger("los.test_runner")


_MODULE_DUNDERS = {"__file__", "__name__", "__doc__", "__spec__", "__loader__",
                   "__package__", "__builtins__", "__path__", "__dict__", "__class__",
                   "__annotations__", "__qualname__", "__module__"}


def _guards_nameerror(handler) -> bool:
    t = handler.type
    names = t.elts if isinstance(t, ast.Tuple) else [t]
    return any(isinstance(x, ast.Name) and x.id in ("NameError", "Exception", "BaseException")
               for x in names) or t is None


def undefined_names(source: str, filename: str = "<src>") -> list:
    """Dosyada hiçbir yerde bağlanmayan (tanım/import/atama/argüman) ama okunan isimler.
    Kaba ama yanlış alarmı az: "tanım silinmiş, kullanımı kalmış" yamasını yakalar
    (import kontrolü bunu görmez; hata ancak o fonksiyon çalışınca çıkar).
    `except NameError` ile korunan bloklar ve `import *` olan dosyalar muaf."""
    tree = ast.parse(source, filename)
    bound = set(dir(builtins)) | _MODULE_DUNDERS
    guarded = set()
    for n in ast.walk(tree):
        if isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names):
            return []
        if isinstance(n, (ast.Import, ast.ImportFrom)):
            bound.update((a.asname or a.name).split(".")[0] for a in n.names)
        elif isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            bound.add(n.name)
        elif isinstance(n, ast.arg):
            bound.add(n.arg)
        elif isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)):
            bound.add(n.id)
        elif isinstance(n, ast.ExceptHandler) and n.name:
            bound.add(n.name)
        elif isinstance(n, (ast.Global, ast.Nonlocal)):
            bound.update(n.names)
        elif isinstance(n, ast.Try) and any(_guards_nameerror(h) for h in n.handlers):
            for st in n.body:
                guarded.update(id(x) for x in ast.walk(st))
        for attr in ("name", "rest"):  # match/case yakalamaları
            if type(n).__name__ in ("MatchAs", "MatchStar", "MatchMapping") and getattr(n, attr, None):
                bound.add(getattr(n, attr))
    return sorted({(n.lineno, n.id) for n in ast.walk(tree)
                   if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load)
                   and n.id not in bound and id(n) not in guarded})


def static_check(file_path: Path) -> Tuple[bool, str]:
    try:
        bad = undefined_names(file_path.read_text(encoding="utf-8"), str(file_path))
    except SyntaxError as e:
        return False, f"syntax: {e}"
    except Exception as e:  # kontrolün kendisi bozuksa değişikliği engelleme
        return True, f"(statik kontrol atlandi: {e})"
    if bad:
        return False, "tanimsiz isim: " + ", ".join(f"{n} (satir {ln})" for ln, n in bad[:10])
    return True, "OK"


def _run_cmd(cmd: list, cwd: Path, timeout: int = 15) -> Tuple[int, str]:
    try:
        r = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout
        )
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return -1, f"[timeout {timeout}s]"
    except Exception as e:
        return -2, f"[hata: {e}]"


def syntax_check(file_path: Path) -> Tuple[bool, str]:
    """ast.parse ile sentaks kontrolü."""
    code, out = _run_cmd(
        ["python", "-c", f"import ast; ast.parse(open({str(file_path)!r}).read())"],
        file_path.parent,
    )
    if code == 0:
        return True, "OK"
    return False, (out or "syntax error")[:500]


def import_check(file_path: Path, module_path: str) -> Tuple[bool, str]:
    """python -c 'import X' ile import kontrolü."""
    code, out = _run_cmd(
        ["python", "-c", f"import {module_path}"],
        file_path.parent.parent if file_path.parent.name == "agent" else file_path.parent,
        timeout=10,
    )
    if code == 0:
        return True, "OK"
    return False, (out or "import error")[:500]


def unit_test_check(file_path: Path, repo_root: Path) -> Tuple[bool, str]:
    """tests/test_X.py varsa pytest ile çalıştır."""
    name = file_path.stem
    test_file = repo_root / "tests" / f"test_{name}.py"
    if not test_file.exists():
        return True, "(test yok, atlandi)"

    import os
    env = dict(os.environ)
    env["PYTHONPATH"] = str(repo_root) + ((":" + env["PYTHONPATH"]) if env.get("PYTHONPATH") else "")

    try:
        try:
            r = subprocess.run(
                ["python", "-m", "pytest", str(test_file), "-q", "--no-header", "-p", "no:cacheprovider"],
                cwd=str(repo_root),
                capture_output=True, text=True, timeout=60,
                env=env,
            )
        except FileNotFoundError:
            r = subprocess.run(
                ["python", str(test_file)],
                cwd=str(repo_root),
                capture_output=True, text=True, timeout=30,
                env=env,
            )
        if r.returncode == 0:
            return True, ((r.stdout or "")[-300:]) or "OK"
        return False, ((r.stdout or "") + (r.stderr or ""))[-500:]
    except subprocess.TimeoutExpired:
        return False, "[test timeout 60s]"
    except Exception as e:
        return False, f"[test hata: {e}]"



def full_test(file_path: Path, repo_root: Path) -> Tuple[bool, str]:
    """Sıralı test: syntax → import → unit test."""
    # 1) Syntax
    ok, msg = syntax_check(file_path)
    if not ok:
        return False, f"SYNTAX: {msg}"

    # 1b) Tanımsız isim (silinmiş tanım) — import bunu yakalamaz
    if file_path.suffix == ".py":
        ok, msg = static_check(file_path)
        if not ok:
            return False, f"STATIK: {msg}"

    # 2) Import (sadece .py ise)
    if file_path.suffix == ".py":
        # module path: agent/loop.py → agent.loop
        try:
            rel = file_path.relative_to(repo_root)
            parts = list(rel.with_suffix("").parts)
            module_path = ".".join(parts)
        except ValueError:
            module_path = None

        if module_path:
            ok, msg = import_check(file_path, module_path)
            if not ok:
                return False, f"IMPORT: {msg}"

    # 3) Unit test
    ok, msg = unit_test_check(file_path, repo_root)
    if not ok:
        return False, f"TEST: {msg}"

    return True, "tum testler OK"


def snapshot_file(file_path: Path) -> Optional[Path]:
    """Dosyayı geçici bir yere kopyala (rollback için)."""
    try:
        tmp = Path(tempfile.gettempdir()) / f"{file_path.name}.snapshot"
        shutil.copy2(file_path, tmp)
        return tmp
    except Exception as e:
        log.warning(f"snapshot alinamadi: {e}")
        return None


def rollback_file(file_path: Path, snapshot: Path) -> bool:
    """Snapshot'tan geri yükle."""
    try:
        shutil.copy2(snapshot, file_path)
        return True
    except Exception as e:
        log.warning(f"rollback basarisiz: {e}")
        return False


def git_commit_file(file_path: Path, repo_root: Path, message: str) -> Tuple[bool, str]:
    """Değişikliği git'e commit et (kalıcı)."""
    try:
        # git yok mu?
        if not (repo_root / ".git").exists():
            return False, "git repo yok"

        rel = file_path.relative_to(repo_root)
        # add + commit
        _run_cmd(["git", "add", str(rel)], repo_root, timeout=10)
        code, out = _run_cmd(
            ["git", "-c", "user.name=los03",
             "-c", "user.email=34426628+los03@users.noreply.github.com",
             "commit", "-m", message[:200]],
            repo_root, timeout=15,
        )
        if code == 0:
            try:
                from agent.handoff import note as _hn
                _hn(f"evrim commit: {message[:120]}")
            except Exception:
                pass
            return True, "commit OK"
        # değişiklik yoksa hata değil
        if "nothing to commit" in out or "no changes" in out.lower():
            return True, "commit (degisiklik yok)"
        return False, out[:300]
    except Exception as e:
        return False, f"commit hatasi: {e}"
