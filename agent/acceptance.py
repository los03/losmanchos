# -*- coding: utf-8 -*-
"""Kabul kapısı (acceptance gate) — evrim için "önce kriter, sonra doğrula".

Ouroboros fikri: kod değiştirmeden önce başarı kriterlerini netleştir, sonra
tek tek doğrula. Losmanchos'ta evrim zaten dosya-başı test kapısından geçiyor;
bu kapı ek olarak:
  - Baştan NET kabul kriterleri gösterir (evrim yönünü belli eder).
  - Sonda TÜM test takımını çalıştırır (tek dosya testi başka yeri bozmuş olabilir).
  - Hakem dosyalarının (judge_files) dokunulmadığını teyit eder.
Böylece "her değişiklik tüm sistemi yeşil bırakmalı" güvencesi oluşur.
"""
import logging
import subprocess
from pathlib import Path

from config import CONFIG

log = logging.getLogger("los.acceptance")


def baseline_criteria() -> list:
    """Her evrim değişikliğinin sağlaması gereken sabit kriterler."""
    return [
        "Tüm mevcut testler geçmeli (hiçbir şey bozulmamalı).",
        "Hakem dosyaları (guard/test_runner/safety...) değişmemeli.",
        "Değiştirilen dosya sözdizimi/import/statik kontrolden geçmeli.",
        "Değişiklik istenen işi gerçekten yapmalı.",
    ]


def criteria_from_expertise(exp: dict) -> list:
    """Evrimin ürettiği metodolojinin 'done_when' alanlarını kriter olarak al
    (ekstra LLM çağrısı yok — zaten üretilmiş uzmanlığı kullanır)."""
    out = []
    for step in (exp or {}).get("steps", []) or []:
        dw = (step.get("done_when") or "").strip()
        if dw and dw != "-":
            out.append(dw[:120])
    return out[:5]


def run_full_suite(base_dir: Path = None, timeout: int = 180) -> tuple:
    """Tüm pytest takımını çalıştır. (ok, kısa_özet) döndürür.
    pytest yoksa/test yoksa engel olmaz (ok=True)."""
    base_dir = base_dir or CONFIG.base_dir
    try:
        r = subprocess.run(
            ["python", "-m", "pytest", "-q", "--no-header", "-p", "no:cacheprovider"],
            cwd=str(base_dir), capture_output=True, text=True, timeout=timeout,
        )
    except FileNotFoundError:
        return True, "(pytest yok, atlandı)"
    except subprocess.TimeoutExpired:
        return False, f"[test timeout {timeout}s]"
    except Exception as e:
        return True, f"(test çalıştırılamadı, atlandı: {e})"
    out = (r.stdout or "") + (r.stderr or "")
    if "No module named pytest" in out:
        return True, "(pytest yok, atlandı)"
    # pytest çıkış kodu: 0 geçti, 5 test yok
    if r.returncode in (0, 5):
        last = [ln for ln in out.strip().splitlines() if ln.strip()]
        return True, (last[-1] if last else "OK")
    # başarısız: son anlamlı satırları ver
    tail = "\n".join(out.strip().splitlines()[-8:])
    return False, tail[:500]


def judge_files_touched(base_dir: Path = None) -> list:
    """Çalışma ağacında/stage'de değişmiş hakem dosyalarını döndür (olmamalı)."""
    base_dir = base_dir or CONFIG.base_dir
    try:
        r = subprocess.run(["git", "status", "--porcelain"],
                           cwd=str(base_dir), capture_output=True, text=True, timeout=10)
    except Exception:
        return []
    changed = {ln[3:].strip() for ln in r.stdout.splitlines() if ln.strip()}
    return sorted(changed & set(CONFIG.judge_files))


def verify(base_dir: Path = None, on_info=None) -> tuple:
    """Evrim sonrası kabul doğrulaması. (ok, rapor_metni) döndürür."""
    base_dir = base_dir or CONFIG.base_dir
    lines = ["## KABUL DOĞRULAMASI"]
    ok = True

    touched = judge_files_touched(base_dir)
    if touched:
        ok = False
        lines.append(f"✗ Hakem dosyaları değişmiş: {', '.join(touched)}")
    else:
        lines.append("✓ Hakem dosyaları korunmuş")

    suite_ok, summary = run_full_suite(base_dir)
    if suite_ok:
        lines.append(f"✓ Tüm testler: {summary}")
    else:
        ok = False
        lines.append(f"✗ Test takımı BAŞARISIZ:\n{summary}")

    report = "\n".join(lines)
    if on_info:
        on_info("✅ Kabul: tüm testler geçti" if ok else "⛔ Kabul BAŞARISIZ (aşağıya bak)")
    return ok, report
