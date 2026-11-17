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

        # ZORUNLU BOYUT KONTROLU: yeni icerik cok kucukse REDDET
        if target.exists():
            _old_text = target.read_text(encoding="utf-8", errors="replace")
            _size_ratio = len(new_content) / max(1, len(_old_text))
            if _size_ratio < 0.5:
                return PatchResult(
                    False, rel, "rejected",
                    error=f"GUVENLIK: yeni icerik eski icerigin %{_size_ratio*100:.0f}'i. Dosya yok edilmesin diye REDDEDILDI."
                )

        # KUCUK DEGISIKLIK: patch_file ile yap (token limiti sorunu cozumu)
        if target.exists():
            try:
                import difflib
                _old = target.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
                _new = new_content.splitlines(keepends=True)
                _sm = difflib.SequenceMatcher(None, _old, _new)
                _changes = [(t, i1, i2, j1, j2) for t, i1, i2, j1, j2 in _sm.get_opcodes() if t != "equal"]
                _size_ratio = len(new_content) / max(1, len(target.read_text(encoding="utf-8", errors="replace")))
                if 0 < len(_changes) <= 10 and 0.5 < _size_ratio < 2.0:
                    from agent.self_tools import patch_file
                    _ok = True
                    for _t, _i1, _i2, _j1, _j2 in _changes:
                        _ob = "".join(_old[_i1:_i2])
                        _nb = "".join(_new[_j1:_j2])
                        if _ob and _nb:
                            try:
                                patch_file(rel, _ob, _nb)
                            except Exception as _pe:
                                _ok = False
                                break
                    if _ok:
                        return PatchResult(True, rel, "patched", error="")
            except Exception:
                pass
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
            # GUVENLIK: tam yazma yerine patch_file kullan
            if len(new_content) < len(target.read_text(encoding="utf-8", errors="replace")) * 0.5:
                return PatchResult(False, rel, "rejected", error="GUVENLIK: tam yazma reddedildi (cok kucuk)")
            # GUVENLIK: tam yazma YASAK. Sadece patch_file kullan.
            return PatchResult(False, rel, "rejected", error="GUVENLIK: tam dosya yazma reddedildi. patch_file kullanin.")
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

    def patch(self, path, old, new, count=1):
        """Tek bir blogu degistir. Tum dosyayi istemez."""
        try:
            from agent import self_tools as _T
            result = _T.patch_file(path, old, new, count=count)
            print("  [patch] " + result)
            return True
        except Exception as exc:
            print("  [patch] HATA: " + str(exc))
            return False
