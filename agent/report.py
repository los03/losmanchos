import time
from dataclasses import dataclass, field
from typing import List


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
        lines.append(f"⏱ {self.duration()} | {self.steps} adım | ~{self.tokens} token")
        if self.commands:
            lines.append(f"🔧 {len(self.commands)} komut çalıştırıldı")
            for c in self.commands[-5:]:
                lines.append(f"   ⚡ {c[:80]}")
        if self.errors:
            lines.append(f"⚠ {self.errors} hata, düzeltildi")
        if self.backups:
            lines.append(f"💾 {self.backups} yedek alındı")
        if self.result:
            lines.append(f"📌 {self.result[:200]}")
        return "\n".join(lines)
