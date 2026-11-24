"""APK navigator — büyük decompile dizininde hedefli gezinme."""

import re
import logging
from pathlib import Path
from typing import Optional, List

from config import CONFIG

log = logging.getLogger("los.apk_nav")


class APKNavigator:
    """LLM'in APK içinde 'grep', 'snippet', 'symbol' gibi işlemler yapması için."""

    def __init__(self, decompiled_dir: Path):
        self.root = Path(decompiled_dir)
        if not self.root.exists():
            raise ValueError(f"Dizin yok: {self.root}")

    def _within(self, rel_path: str):
        """rel_path decompiled kök İÇİNDE mi? (.. ile dışarı okuma/yazma engeli)
        Döner: (path, None) güvenliyse, (None, hata) değilse."""
        try:
            root_r = self.root.resolve()
            p = (self.root / rel_path).resolve()
            p.relative_to(root_r)
            return p, None
        except Exception:
            return None, f"❌ Yol dizin dışı (izin yok): {rel_path}"

    # ---- 1. Genel bakış ----
    def overview(self) -> str:
        """APK'nın özet yapısı."""
        lines = [f"📦 {self.root.name}"]
        lines.append(f"   Boyut: {self._dir_size_mb(self.root):.1f} MB")
        lines.append("")

        # Ana klasörler
        for sub in ["smali", "smali_classes2", "smali_classes3",
                    "smali_classes4", "smali_classes5",
                    "res", "assets", "lib", "original"]:
            p = self.root / sub
            if p.exists():
                count = sum(1 for _ in p.rglob("*") if _.is_file())
                size = self._dir_size_mb(p)
                lines.append(f"   {sub}/: {count} dosya, {size:.1f} MB")

        # Manifest
        manifest = self.root / "AndroidManifest.xml"
        if manifest.exists():
            lines.append(f"   AndroidManifest.xml: {manifest.stat().st_size} byte")

        # apktool.yml
        apktool_yml = self.root / "apktool.yml"
        if apktool_yml.exists():
            try:
                content = apktool_yml.read_text()
                m = re.search(r"versionInfo:\s*\n\s*versionName:\s*(.+)", content)
                if m:
                    lines.append(f"   Sürüm: {m.group(1).strip()}")
                m = re.search(r"minSdkVersion:\s*(\d+)", content)
                if m:
                    lines.append(f"   minSdk: {m.group(1)}")
            except Exception:
                pass

        return "\n".join(lines)

    # ---- 2. Dosya arama ----
    def find_files(self, pattern: str, max_results: int = 30) -> str:
        """Glob pattern ile dosya ara. Ör: '*MainActivity*'"""
        try:
            files = list(self.root.rglob(pattern))
            files = [f for f in files if f.is_file()][:max_results]
        except Exception as e:
            return f"❌ Arama hatası: {e}"

        if not files:
            return f"Sonuç yok: {pattern}"

        lines = [f"🔍 {len(files)} sonuç:"]
        for f in files:
            rel = f.relative_to(self.root)
            size = f.stat().st_size
            lines.append(f"   {rel} ({size} B)")
        return "\n".join(lines)

    # ---- 3. Grep ----
    def grep(self, pattern: str, in_subdir: str = "smali",
             max_results: int = 30) -> str:
        """İçerik araması. smali dosyalarında."""
        search_dir = self.root / in_subdir if in_subdir else self.root
        if not search_dir.exists():
            return f"❌ Dizin yok: {in_subdir}"

        try:
            regex = re.compile(pattern, re.IGNORECASE)
        except re.error as e:
            return f"❌ Regex hatası: {e}"

        hits = []
        for f in search_dir.rglob("*.smali"):
            try:
                text = f.read_text(errors="ignore")
            except Exception:
                continue
            for i, line in enumerate(text.splitlines(), 1):
                if regex.search(line):
                    rel = f.relative_to(self.root)
                    hits.append(f"{rel}:{i}: {line.strip()[:120]}")
                    if len(hits) >= max_results:
                        break
            if len(hits) >= max_results:
                break

        if not hits:
            return f"Sonuç yok: {pattern} ({in_subdir})"

        return f"🔍 {len(hits)} sonuç:\n" + "\n".join(hits)

    # ---- 4. Snippet oku ----
    def read_snippet(self, rel_path: str, start: int = 1,
                     lines: int = 60) -> str:
        """Belirli dosyanın belirli satır aralığını oku."""
        p, _err = self._within(rel_path)
        if _err:
            return _err
        if not p.exists():
            return f"❌ Dosya yok: {rel_path}"
        if not p.is_file():
            return f"❌ Dizin: {rel_path}"

        try:
            all_lines = p.read_text(errors="ignore").splitlines()
        except Exception as e:
            return f"❌ Okuma: {e}"

        total = len(all_lines)
        start = max(1, start)
        end = min(total, start + lines - 1)

        snippet = all_lines[start-1:end]
        header = f"📄 {rel_path} (satır {start}-{end}/{total}):"
        body = "\n".join(f"{i+start:4d}: {line}" for i, line in enumerate(snippet))

        # Devamı var mı?
        if end < total:
            body += f"\n... ({total - end} satır daha var)"

        return f"{header}\n{body}"

    # ---- 5. Sembol bulma ----
    def find_class(self, class_name: str) -> str:
        """Smali'de sınıf tanımını bul."""
        # Lpkg/ClassName; formatı
        if not class_name.startswith("L"):
            class_name = "L" + class_name.replace(".", "/") + ";"

        hits = []
        for smali in self.root.rglob("*.smali"):
            try:
                text = smali.read_text(errors="ignore")
            except Exception:
                continue
            if class_name in text:
                rel = smali.relative_to(self.root)
                hits.append(str(rel))
                if len(hits) >= 10:
                    break

        if not hits:
            return f"Sınıf bulunamadı: {class_name}"
        return f"🔍 {len(hits)} sınıf:\n" + "\n".join(f"   {h}" for h in hits)

    # ---- 6. Manifest özeti ----
    def manifest_summary(self) -> str:
        """Manifest'in kritik kısımları."""
        manifest = self.root / "AndroidManifest.xml"
        if not manifest.exists():
            return "❌ AndroidManifest.xml yok"

        try:
            text = manifest.read_text(errors="ignore")
        except Exception as e:
            return f"❌ Okuma: {e}"

        lines = ["📋 AndroidManifest.xml özeti:"]

        # Paket adı
        m = re.search(r'package="([^"]+)"', text)
        if m:
            lines.append(f"   Paket: {m.group(1)}")

        # İzinler
        perms = re.findall(r'<uses-permission[^>]*android:name="([^"]+)"', text)
        if perms:
            lines.append(f"   İzinler ({len(perms)}):")
            for p in perms[:15]:
                lines.append(f"      • {p}")
            if len(perms) > 15:
                lines.append(f"      ... ({len(perms) - 15} daha)")

        # Activity sayısı
        activities = re.findall(r'<activity[^>]*android:name="([^"]+)"', text)
        lines.append(f"   Activity: {len(activities)}")

        # Exported
        exported = re.findall(r'android:exported="true"', text)
        lines.append(f"   Exported bileşen: {len(exported)}")

        return "\n".join(lines)

    # ---- 7. Değişiklik ----
    def edit_snippet(self, rel_path: str, old_text: str,
                     new_text: str, reason: str = "") -> str:
        """Dosyanın belirli bir bölümünü değiştir. TAM dosya yazma yok!"""
        p, _err = self._within(rel_path)
        if _err:
            return _err
        if not p.exists():
            return f"❌ Dosya yok: {rel_path}"

        try:
            content = p.read_text()
        except Exception as e:
            return f"❌ Okuma: {e}"

        if old_text not in content:
            return f"❌ Hedef metin bulunamadı ({len(old_text)} char)"

        # Kaç kez geçiyor?
        count = content.count(old_text)
        if count > 1:
            return f"⚠ Metin {count} kez geçiyor — daha fazla bağlam ver"

        # Snapshot
        import shutil, time
        from config import CONFIG
        snap_dir = CONFIG.state_dir / "apk_snapshots" / time.strftime("%Y%m%d_%H%M%S")
        try:
            snap_dir.mkdir(parents=True, exist_ok=True)
            snap_file = snap_dir / Path(rel_path).name
            shutil.copy2(p, snap_file)
        except Exception as e:
            return f"❌ Snapshot: {e}"

        new_content = content.replace(old_text, new_text, 1)

        # Dosyayı yaz (blok değişimi; snapshot yukarıda alındı)
        try:
            p.write_text(new_content)
        except Exception as e:
            return f"❌ Yazma: {e}"

        return (f"✅ {rel_path} güncellendi\n"
                f"   {len(old_text)} → {len(new_text)} char\n"
                f"   Sebep: {reason[:100]}")

    # ---- Yardımcılar ----
    def _dir_size_mb(self, path: Path) -> float:
        total = 0
        try:
            for f in path.rglob("*"):
                if f.is_file():
                    total += f.stat().st_size
        except Exception:
            pass
        return total / 1024 / 1024


# Global
_NAV: Optional[APKNavigator] = None


def get_navigator(decompiled_dir: str = None) -> Optional[APKNavigator]:
    global _NAV
    if decompiled_dir:
        try:
            _NAV = APKNavigator(Path(decompiled_dir))
            return _NAV
        except Exception:
            return None
    return _NAV
