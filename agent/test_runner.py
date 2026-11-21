"""Kod değişikliği sonrası test + rollback + commit."""

import subprocess
import shutil
import tempfile
import logging
from pathlib import Path
from typing import Tuple, Optional

log = logging.getLogger("los.test_runner")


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
            ["git", "-c", "user.name=losmanchos",
             "-c", "user.email=local@local",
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
