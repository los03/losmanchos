"""Görev raporu — analiz + komutlar + sonuç."""

import time
from dataclasses import dataclass, field
from typing import List, Optional


@dataclass
class TaskReport:
    request: str
    start_time: float = field(default_factory=time.time)
    end_time: float = 0
    steps: int = 0
    tokens: int = 0
    commands: List[str] = field(default_factory=list)
    errors: int = 0
    backups: int = 0
    result: str = ""
    analysis_goal: str = ""
    quick_checks: List[dict] = field(default_factory=list)
    project_name: str = ""

    def finish(self):
        self.end_time = time.time()

    def duration(self) -> str:
        if not self.end_time:
            return "—"
        s = int(self.end_time - self.start_time)
        if s < 60:
            return f"{s}s"
        return f"{s // 60}dk {s % 60}s"

    def render(self) -> str:
        lines = []
        lines.append(f"✅ Görev: {self.request[:80]}")

        # Proje
        if self.project_name:
            lines.append(f"📁 Proje: {self.project_name}")
        
        # Analiz hedefi
        if self.analysis_goal:
            lines.append(f"🎯 {self.analysis_goal[:120]}")

        # Süre / token
        lines.append(f"⏱ {self.duration()} | {self.steps} adım | ~{self.tokens} token")

        # Hızlı kontroller
        if self.quick_checks:
            lines.append("⚡ Hızlı kontroller:")
            for qc in self.quick_checks:
                icon = "✅" if qc.get("ok") else "❌"
                cmd = qc.get("command", "")[:60]
                out = qc.get("output", "")[:80].replace("\n", " ")
                lines.append(f"   {icon} {cmd}")
                if out:
                    lines.append(f"      → {out}")

        # Komutlar
        if self.commands:
            lines.append(f"🔧 {len(self.commands)} komut çalıştırıldı")
            for c in self.commands[-5:]:
                lines.append(f"   ⚡ {c[:80]}")

        # Hatalar
        if self.errors:
            lines.append(f"⚠ {self.errors} hata, düzeltildi")

        # Yedek
        if self.backups:
            lines.append(f"💾 {self.backups} yedek alındı")

        # Sonuç (LLM yorumu veya akıllı çıktı)
        if self.result:
            if "Mevcut çalışma dizinimiz" in self.result or "Dizin içeriği" in self.result:
                lines.append(f"📌 {self.result}")
            else:
                lines.append(f"📌 {self.result[:300]}")

        return "\n".join(lines)
