"""Hedefli kontrol — LLM analizine göre hızlı ön kontrol."""

import logging
from typing import List

from agent import executor
from agent.analyzer import Analysis

log = logging.getLogger("los.quickcheck")


MAX_CHECKS = 3


def run_checks(analysis: Analysis) -> List[dict]:
    """Analizdeki quick_checks komutlarını çalıştır."""
    if not analysis.quick_checks:
        return []

    results = []
    for cmd in analysis.quick_checks[:MAX_CHECKS]:
        try:
            r = executor.run(cmd, timeout=15)
            results.append({
                "command": cmd,
                "output": r.output[:500] if r.output else "",
                "ok": r.ok,
            })
        except Exception as e:
            log.warning(f"Check hatası {cmd}: {e}")
    return results


def summarize_results(results: List[dict]) -> str:
    """Kontrol sonuçlarını özetle."""
    if not results:
        return ""
    lines = []
    for r in results:
        icon = "✅" if r["ok"] else "❌"
        out = r["output"].strip()
        lines.append(f"{icon} {r['command'][:60]}")
        if out:
            for line in out.split("\n")[:3]:
                if line.strip():
                    lines.append(f"   {line[:100]}")
    return "\n".join(lines)


def all_ok(results: List[dict]) -> bool:
    """Tüm kontroller başarılı mı?"""
    if not results:
        return True
    return all(r["ok"] for r in results)
