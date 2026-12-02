"""APK düzenleme — 3 kritik araç: overview, read_snippet, edit_snippet."""

import logging
import re
import shutil
import time
from pathlib import Path
from typing import Optional

from config import CONFIG

log = logging.getLogger("los.apk_tools")


# ─────────────────────────────────────────────────────────────
# 1. OVERVIEW
# ─────────────────────────────────────────────────────────────
def apk_overview(decompiled_dir: str) -> str:
    """Decompile edilmiş APK'nın yapısını özetler (dizin boyutları, manifest, sürüm)."""
    root = Path(decompiled_dir)
    if not root.exists():
        return f"❌ Dizin yok: {decompiled_dir}"

    lines = [f"📦 {root.name}"]
    lines.append(f"   Boyut: {_dir_size_mb(root):.1f} MB")

    # Ana klasörler
    for sub in ["smali", "smali_classes2", "smali_classes3",
                "smali_classes4", "smali_classes5",
                "res", "assets", "lib", "original"]:
        p = root / sub
        if p.exists():
            count = sum(1 for _ in p.rglob("*") if _.is_file())
            size = _dir_size_mb(p)
            lines.append(f"   {sub}/: {count} dosya, {size:.1f} MB")

    # apktool.yml
    yml = root / "apktool.yml"
    if yml.exists():
        try:
            content = yml.read_text()
            m = re.search(r"versionName:\s*(.+)", content)
            if m:
                lines.append(f"   Sürüm: {m.group(1).strip().strip(chr(34)).strip(chr(39))}")
            m = re.search(r"minSdkVersion:\s*(\d+)", content)
            if m:
                lines.append(f"   minSdk: {m.group(1)}")
            m = re.search(r"targetSdkVersion:\s*(\d+)", content)
            if m:
                lines.append(f"   targetSdk: {m.group(1)}")
        except Exception:
            pass

    # Manifest özeti
    manifest = root / "AndroidManifest.xml"
    if manifest.exists():
        try:
            text = manifest.read_text(errors="ignore")
            lines.append("")
            lines.append("📋 Manifest:")
            m = re.search(r'package="([^"]+)"', text)
            if m:
                lines.append(f"   Paket: {m.group(1)}")
            perms = re.findall(r'<uses-permission[^>]*android:name="([^"]+)"', text)
            if perms:
                lines.append(f"   İzin: {len(perms)}")
                for p in perms[:8]:
                    lines.append(f"     • {p.split('.')[-1]}")
            activities = re.findall(r'<activity[^>]*android:name="([^"]+)"', text)
            lines.append(f"   Activity: {len(activities)}")
            exported = len(re.findall(r'android:exported="true"', text))
            lines.append(f"   Exported: {exported}")
        except Exception:
            pass

    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
# 2. READ SNIPPET
# ─────────────────────────────────────────────────────────────
def _within(root: Path, rel_path: str):
    """rel_path decompiled_dir İÇİNDE mi? (.. ile dışarı yazma/okuma engeli)
    Döner: (resolved_path, None) güvenliyse, (None, hata_mesajı) değilse."""
    try:
        root_r = root.resolve()
        p = (root / rel_path).resolve()
        p.relative_to(root_r)
        return p, None
    except Exception:
        return None, f"❌ Yol dizin dışı (izin yok): {rel_path}"


def apk_read_snippet(decompiled_dir: str, rel_path: str,
                     start: int = 1, lines: int = 60) -> str:
    """Bir dosyanın belirli satır aralığını okur. Büyük dosyalar için güvenli."""
    root = Path(decompiled_dir)
    p, _err = _within(root, rel_path)
    if _err:
        return _err

    if not p.exists():
        return f"❌ Dosya yok: {rel_path}"
    if not p.is_file():
        return f"❌ Dizin: {rel_path}"

    # Binary güvenlik
    try:
        data = p.read_bytes()
    except Exception as e:
        return f"❌ Okuma: {e}"

    # Binary kontrolü (null byte varsa)
    if b"\x00" in data[:1024]:
        return f"❌ Binary dosya (metin değil): {rel_path} ({len(data)} B)"

    try:
        all_lines = data.decode("utf-8", errors="replace").splitlines()
    except Exception as e:
        return f"❌ Decode: {e}"

    total = len(all_lines)
    start = max(1, min(start, total))
    end = min(total, start + lines - 1)
    snippet = all_lines[start-1:end]

    header = f"📄 {rel_path} ({start}-{end}/{total})"

    # Smali ise metod bölümlerini işaretle
    is_smali = rel_path.endswith(".smali")
    body_lines = []
    for i, line in enumerate(snippet):
        n = i + start
        marker = ""
        if is_smali:
            if line.startswith(".method"):
                marker = " 🔧"
            elif line.startswith(".class"):
                marker = " 📦"
            elif line.startswith(".field"):
                marker = " 🔸"
        body_lines.append(f"{n:4d}: {line}{marker}")

    body = "\n".join(body_lines)

    # Devamı var mı?
    if end < total:
        body += f"\n... ({total - end} satır daha var, apk_read_snippet ile devam et)"

    return f"{header}\n{body}"


# ─────────────────────────────────────────────────────────────
# 3. EDIT SNIPPET
# ─────────────────────────────────────────────────────────────
def apk_edit_snippet(decompiled_dir: str, rel_path: str,
                     old_text: str, new_text: str,
                     reason: str = "") -> str:
    """Dosyanın belirli bir bloğunu değiştirir. Snapshot alır, TAM dosya yazmaz."""
    root = Path(decompiled_dir)
    p, _err = _within(root, rel_path)
    if _err:
        return _err

    if not p.exists():
        return f"❌ Dosya yok: {rel_path}"
    if not p.is_file():
        return f"❌ Dizin: {rel_path}"

    try:
        content = p.read_text(errors="replace")
    except Exception as e:
        return f"❌ Okuma: {e}"

    # Hedef var mı?
    if old_text not in content:
        # Yakın eşleşme öner
        return _suggest_close_match(content, old_text, rel_path)

    # Kaç kez geçiyor?
    count = content.count(old_text)
    if count > 1:
        return (f"⚠ '{old_text[:50]}...' metni {count} kez geçiyor.\n"
                f"   Daha fazla bağlam ekle (önceki/sonraki satırlar).")

    # Snapshot
    snapshot_dir = CONFIG.state_dir / "apk_snapshots" / time.strftime("%Y%m%d_%H%M%S")
    try:
        snapshot_dir.mkdir(parents=True, exist_ok=True)
        snap_file = snapshot_dir / Path(rel_path).name
        shutil.copy2(p, snap_file)
    except Exception as e:
        return f"❌ Snapshot: {e}"

    # Değiştir
    new_content = content.replace(old_text, new_text, 1)

    # Yaz
    try:
        p.write_text(new_content)
    except Exception as e:
        return f"❌ Yazma: {e}"

    # Doğrulama — smali ise satır sayısı kontrolü
    if rel_path.endswith(".smali"):
        if new_content.count(".method") != content.count(".method"):
            # Metot sayısı değişmiş — uyar
            return (f"⚠️  {rel_path} yazıldı AMA metot sayısı değişti!\n"
                    f"   Önce: {content.count('.method')}, Sonra: {new_content.count('.method')}\n"
                    f"   Snapshot: {snap_file}\n"
                    f"   Kontrol et ve gerekirse geri dön.")

    return (f"✅ {rel_path} güncellendi\n"
            f"   {len(old_text)} → {len(new_text)} char\n"
            f"   Snapshot: {snap_file}\n"
            f"   Sebep: {reason[:100]}")


def _suggest_close_match(content: str, old_text: str, rel_path: str) -> str:
    """old_text bulunamadıysa yakın eşleşme öner."""
    import difflib
    old_lines = old_text.strip().splitlines()
    content_lines = content.splitlines()

    if not old_lines:
        return "❌ old_text boş"

    # İlk satırı ara
    first = old_lines[0].strip()
    candidates = [(i, line) for i, line in enumerate(content_lines)
                  if first in line]

    if not candidates:
        return f"❌ Hedef bulunamadı: {rel_path}\n   İlk satır: {first[:100]}"

    lines = [f"❌ Tam eşleşme yok, ama yakın satırlar var:"]
    for idx, line in candidates[:5]:
        lines.append(f"   satır {idx+1}: {line.strip()[:100]}")

    lines.append("")
    lines.append("💡 İpucu: apk_read_snippet ile o satırları oku, tam metni al.")
    return "\n".join(lines)


# ─────────────────────────────────────────────────────────────
# YARDIMCILAR
# ─────────────────────────────────────────────────────────────
def _dir_size_mb(path: Path) -> float:
    total = 0
    try:
        for f in path.rglob("*"):
            if f.is_file():
                total += f.stat().st_size
    except Exception:
        pass
    return total / 1024 / 1024