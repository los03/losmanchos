"""Kendi kodunu güvenli şekilde düzenle."""

import ast
import hashlib
import shutil
import time
import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from config import CONFIG

log = logging.getLogger("los.self_editor")


@dataclass
class PatchResult:
    ok: bool
    file: str
    action: str
    snapshot: str = ""
    error: str = ""
    diff_preview: str = ""


class SelfEditor:
    def __init__(self):
        self.base = CONFIG.base_dir
        self.snap_dir = CONFIG.evolution_snapshots
        self.snap_dir.mkdir(parents=True, exist_ok=True)
        self.patch_count = 0

    def _snapshot_path(self, rel: str) -> Path:
        h = hashlib.md5(rel.encode()).hexdigest()[:8]
        ts = time.strftime("%Y%m%d_%H%M%S")
        return self.snap_dir / f"{ts}_{h}_{Path(rel).name}"

    def snapshot(self, rel: str) -> Optional[str]:
        p = self.base / rel
        if not p.exists():
            return None
        snap = self._snapshot_path(rel)
        try:
            snap.write_bytes(p.read_bytes())
            log.info(f"Snapshot: {snap.name}")
            return str(snap)
        except Exception as e:
            log.warning(f"Snapshot hatası: {e}")
            return None

    def restore(self, rel: str, snapshot_path: str) -> bool:
        try:
            p = self.base / rel
            shutil.copy2(snapshot_path, p)
            log.info(f"Rollback: {rel}")
            return True
        except Exception as e:
            log.error(f"Rollback hatası: {e}")
            return False

    def _check_syntax(self, content: str) -> Optional[str]:
        try:
            ast.parse(content)
            return None
        except SyntaxError as e:
            return f"SyntaxError satır {e.lineno}: {e.msg}"

    def _check_imports(self, content: str) -> Optional[str]:
        try:
            tree = ast.parse(content)
        except SyntaxError:
            return None
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module and "evolution_gate" in node.module:
                    continue
        return None

    def _diff_preview(self, old: str, new: str, max_lines: int = 30) -> str:
        import difflib
        old_lines = old.splitlines()
        new_lines = new.splitlines()
        diff = list(difflib.unified_diff(
            old_lines, new_lines,
            fromfile="önce", tofile="sonra", lineterm="", n=2,
        ))
        if not diff:
            return "(değişiklik yok)"
        return "\n".join(diff[:max_lines])

    def propose(self, rel: str, new_content: str,
                reason: str = "", require_approval: bool = None) -> PatchResult:
        rel = rel.strip().lstrip("/")
        if ".." in rel:
            return PatchResult(False, rel, "blocked", error=".. yasak")

        target = self.base / rel
        try:
            target.resolve().relative_to(self.base.resolve())
        except ValueError:
            return PatchResult(False, rel, "blocked", error="base_dir dışı")

        protected = any(rel.endswith(p) for p in CONFIG.protected_files)
        if protected:
            require_approval = True

        if require_approval is None:
            require_approval = CONFIG.evolution_require_approval

        if self.patch_count >= CONFIG.evolution_max_patches_per_session:
            return PatchResult(False, rel, "blocked",
                               error=f"Oturum limiti: {CONFIG.evolution_max_patches_per_session}")

        action = "update" if target.exists() else "create"
        old_content = target.read_text(errors="replace") if target.exists() else ""

        if old_content == new_content:
            return PatchResult(True, rel, "noop", error="değişiklik yok")

        err = self._check_syntax(new_content)
        if err:
            return PatchResult(False, rel, action, error=err)
        err = self._check_imports(new_content)
        if err:
            return PatchResult(False, rel, action, error=err)

        diff = self._diff_preview(old_content, new_content)

        if require_approval:
            from agent.evolution_gate import request_approval
            if not request_approval(rel, action, diff, reason):
                return PatchResult(False, rel, action, error="kullanıcı reddetti",
                                   diff_preview=diff)

        snap = self.snapshot(rel) if action == "update" else None

        try:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(new_content)
        except Exception as e:
            return PatchResult(False, rel, action, error=f"yazma: {e}")

        try:
            import py_compile
            py_compile.compile(str(target), doraise=True)
        except Exception as e:
            if snap:
                self.restore(rel, snap)
            return PatchResult(False, rel, action, error=f"compile: {e}")

        self.patch_count += 1
        log.info(f"✅ Patch: {rel} ({action})")

        try:
            from agent.self_model import get_self_model
            get_self_model().invalidate()
        except Exception:
            pass

        return PatchResult(True, rel, action, snapshot=snap or "", diff_preview=diff)

    def rollback(self, rel: str, snapshot_path: str) -> bool:
        return self.restore(rel, snapshot_path)


_EDITOR = None


def get_self_editor() -> SelfEditor:
    global _EDITOR
    if _EDITOR is None:
        _EDITOR = SelfEditor()
    return _EDITOR
