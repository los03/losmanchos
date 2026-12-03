# -*- coding: utf-8 -*-
"""Losmanchos pre-flight self-check.
Her acilista calisir: 'en iyi halim bu mu?' sorusunu sorar.
Otomatik iyilestirme icin oneri listesi doner (kullanici onaylarsa uygulanir).
"""
from pathlib import Path
from dataclasses import dataclass, field
from typing import List, Tuple

BASE = Path(__file__).parent.parent

@dataclass
class Suggestion:
    severity: str   # info / low / medium / high
    area: str       # scanner, intent, loop, config, tests
    message: str
    auto_fixable: bool = False
    fix_hint: str = ""

@dataclass
class PreflightResult:
    ok: bool = True
    issues: List[Suggestion] = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    areas: dict = field(default_factory=dict)  # {area: (gecen, toplam)}

    def add(self, s: Suggestion):
        self.issues.append(s)
        if s.severity in ("high", "medium"):
            self.ok = False


def _read(rel_path):
    p = BASE / rel_path
    if not p.exists():
        return ""
    try:
        return p.read_text(encoding="utf-8")
    except Exception:
        return ""


def check_scanner() -> Tuple[List[Suggestion], int]:
    """Doner: (bulgu listesi, bu alanda yapilan TOPLAM kontrol sayisi)."""
    TOTAL = 6
    out = []
    sc = _read("agent/scanner.py")
    if not sc:
        out.append(Suggestion("high", "scanner",
                              "agent/scanner.py yok veya okunamiyor",
                              auto_fixable=False,
                              fix_hint="Scanner modulu eksik, bug bounty calismaz"))
        return out, TOTAL

    has_sqli = "scan_sqli" in sc
    has_headers = "scan_headers" in sc
    has_dir = "scan_dir" in sc
    has_ua_rot = "UA_POOL" in sc and "_try_ua" in sc
    has_traversal = "traversal" in sc
    has_ssrf = "ssrf" in sc

    if not has_sqli:
        out.append(Suggestion("medium", "scanner", "SQLi taramasi eksik",
                              True, "agent/scanner.py'ye scan_sqli() ekle"))
    if not has_headers:
        out.append(Suggestion("low", "scanner", "Guvenlik basliklari taramasi eksik", True))
    if not has_dir:
        out.append(Suggestion("low", "scanner", "Pasif kesif eksik", True))
    if not has_ua_rot:
        out.append(Suggestion("medium", "scanner",
                              "UA rotasyonu yok (bazi hedefler UA'ya gore filtreler)",
                              True))
    if not has_traversal:
        out.append(Suggestion("info", "scanner",
                              "Path traversal testi yok (eklenebilir)", True))
    if not has_ssrf:
        out.append(Suggestion("info", "scanner", "SSRF testi yok (eklenebilir)", True))

    return out, TOTAL


def check_loop() -> Tuple[List[Suggestion], int]:
    TOTAL = 5
    out = []
    lp = _read("agent/loop.py")
    if lp:  # AgentLoop parcalara bolundu: mixin dosyalarini da say
        for part in ("loop_prompts", "loop_bugbounty", "loop_evolution", "loop_ui", "loop_legacy"):
            lp += "\n" + (_read(f"agent/{part}.py") or "")
    if not lp:
        out.append(Suggestion("high", "loop", "agent/loop.py yok", False))
        return out, TOTAL

    if "_iterative_improve" not in lp:
        out.append(Suggestion("medium", "loop", "Oz elestiri dongusu yok", True))
    if "_self_critique" not in lp:
        out.append(Suggestion("medium", "loop", "Oz elestiri metodu yok", True))
    if "parse_tool_call" not in lp or "execute_tool" not in lp:
        out.append(Suggestion("high", "loop",
                              "Arac cagri dongusu eksik (execute_tool kullanilmiyor)", True))
    if "report_box(sonuc" not in lp and "report_box(raw" not in lp:
        out.append(Suggestion("low", "loop", "Renkli rapor kutusu kullanilmiyor", True))
    if "_run_bugbounty_shortcut" in lp and lp.count("def _run_bugbounty_shortcut") > 1:
        out.append(Suggestion("high", "loop",
                              "Ayni isimde 2+ metot tanimi var (cakisma)", True))
    return out, TOTAL


def check_intent() -> Tuple[List[Suggestion], int]:
    TOTAL = 1
    out = []
    it = _read("agent/intent.py")
    if not it:
        return out, TOTAL
    has_deterministic = (
        "_bb_keywords" in it
        or "DETERMINISTIK" in it
        or ('return "BUG_BOUNTY"' in it and any(k in it.lower() for k in ["sql", "xss", "pentest", "zafiyet"]))
    )
    if not has_deterministic:
        out.append(Suggestion("info", "intent",
                              "BUG_BOUNTY kelime bazli on kontrol zayif", True))
    return out, TOTAL


def check_tests() -> Tuple[List[Suggestion], int]:
    TOTAL = 1
    out = []
    tests_dir = BASE / "tests"
    if not tests_dir.exists():
        out.append(Suggestion("low", "tests", "tests/ dizini yok", True))
        return out, TOTAL
    files = list(tests_dir.glob("test_*.py"))
    if len(files) < 2:
        out.append(Suggestion("info", "tests",
                              f"Sadece {len(files)} test dosyasi var; kapsam artirilabilir",
                              True))
    return out, TOTAL


def check_state() -> Tuple[List[Suggestion], int]:
    TOTAL = 1
    out = []
    state = BASE / "state"
    if not state.exists():
        out.append(Suggestion("low", "state", "state/ dizini yok", True))
        return out, TOTAL
    tmp = list(state.glob("*.tmp")) + list(state.glob("*.part"))
    if tmp:
        out.append(Suggestion("low", "state",
                              f"{len(tmp)} adet gecici dosya (temizlenmeli)",
                              True))
    return out, TOTAL


def run_preflight() -> PreflightResult:
    """Tum kontrolleri calistir."""
    res = PreflightResult()
    for checker in (check_scanner, check_loop, check_intent, check_tests, check_state):
        area = checker.__name__.replace("check_", "")
        try:
            issues, total = checker()
            for s in issues:
                res.add(s)
            failed = len(issues)
            passed = max(total - failed, 0)
            res.areas[area] = (passed, total)
        except Exception as e:
            res.add(Suggestion("medium", "preflight", f"{checker.__name__} hatasi: {e}"))
            res.areas[area] = (0, 1)

    res.stats = {
        "total_issues": len(res.issues),
        "high": len([s for s in res.issues if s.severity == "high"]),
        "medium": len([s for s in res.issues if s.severity == "medium"]),
        "low": len([s for s in res.issues if s.severity == "low"]),
        "info": len([s for s in res.issues if s.severity == "info"]),
    }
    return res


def format_preflight(res: PreflightResult) -> str:
    ozet = " · ".join(f"{area} {p}/{t}" for area, (p, t) in res.areas.items())
    if not res.issues:
        return f"✅ En iyi halindeyim. Sorun yok. ({ozet})"
    lines = [f"🩺 En iyi halim kontrolu: {res.stats['total_issues']} bulgu  ·  {ozet}"]
    for s in res.issues[:15]:
        icon = {"high": "🔴", "medium": "🟡", "low": "🟢", "info": "🔵"}.get(s.severity, "⚪")
        lines.append(f"  {icon} [{s.area}] {s.message}")
    if res.stats["high"] > 0:
        lines.append("⚠️  Yüksek öncelikli sorunlar var. Düzeltmek ister misin?")
    return "\n".join(lines)
