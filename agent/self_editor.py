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

    def _apply_small_patch(self, rel: str, target: Path, new_content: str) -> bool:
        """<=10 degisiklik blogunu patch_file ile uygula. Saf ekleme/silme bloklari baglam
        satirina demirlenir. Sonuc new_content ile BIREBIR eslesmezse dosya eski haline doner
        ve False doner (eskiden eksik uygulanip 'patched' deniyordu)."""
        import difflib
        try:
            old_text = target.read_text(encoding="utf-8", errors="replace")
        except Exception:
            return False
        ratio = len(new_content) / max(1, len(old_text))
        if not (0.5 < ratio < 2.0):
            return False
        old = old_text.splitlines(keepends=True)
        new = new_content.splitlines(keepends=True)
        ops = [op for op in difflib.SequenceMatcher(None, old, new).get_opcodes() if op[0] != "equal"]
        if not (0 < len(ops) <= 10):
            return False
        from agent.self_tools import patch_file
        try:
            for _t, i1, i2, j1, j2 in ops:
                ob, nb = "".join(old[i1:i2]), "".join(new[j1:j2])
                if not ob:   # saf ekleme: onceki satirlara demirle (yoksa sonrakine)
                    before = next((a for k in (1, 2, 3, 5) if (a := "".join(old[max(0, i1 - k):i1]))
                                   and old_text.count(a) == 1), "")
                    if before:
                        ob, nb = before, before + nb
                    elif i1 == 0 and old:
                        ob, nb = old[0], nb + old[0]
                    else:
                        raise ValueError("ekleme icin benzersiz baglam yok")
                patch_file(rel, ob, nb)
            if target.read_text(encoding="utf-8", errors="replace") != new_content:
                raise ValueError("uygulanan sonuc istenenle eslesmiyor")
            return True
        except Exception as e:
            log.info(f"Kucuk patch uygulanamadi, geri alindi: {e}")
            try:
                target.write_text(old_text, encoding="utf-8")
            except Exception:
                pass
            return False

    def propose(self, rel: str, new_content: str,
                reason: str = "", require_approval: bool = None) -> PatchResult:
        rel = rel.strip().lstrip("/")
        from agent import showmode as _sm
        if _sm.active():
            return PatchResult(False, rel, "blocked", error=_sm.MSG)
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
        if target.exists() and self._apply_small_patch(rel, target, new_content):
            return PatchResult(True, rel, "patched", error="")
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

        # GUVENLIK: tam dosya yazma YASAK (kucuk degisiklikler _apply_small_patch ile uygulanir).
        # Yan etkisiz ret: klasor olusturma/snapshot yok.
        return PatchResult(False, rel, "rejected",
                           error="GUVENLIK: tam dosya yazma reddedildi. patch_file kullanin.",
                           diff_preview=diff)

    def rollback(self, rel: str, snapshot_path: str) -> bool:
        return self.restore(rel, snapshot_path)


_EDITOR = None


def get_self_editor() -> SelfEditor:
    global _EDITOR
    if _EDITOR is None:
        _EDITOR = SelfEditor()
    return _EDITOR
