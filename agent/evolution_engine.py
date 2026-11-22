# -*- coding: utf-8 -*-
"""Evrim motoru: FITNESS (uygunluk skoru) + VERSİYON SOYAĞACI (nesiller).

Organizma benzetmesi: her başarılı evrim bir NESİL. "Bir üst versiyona geçmek"
ölçülebilir olmalı -> fitness skoru. Soyağacı state/evolution.json'da tutulur:
her nesil {generation, version, fitness, ts, note}.

Fitness = geçen test sayısı (asıl sağlık) + yetenek zenginliği (skill + modül).
Testler fitness'ın çekirdeği: bir mutasyon fitness'ı DÜŞÜRMEDEN geçerse kabul;
düşürürse (test kırılırsa) reddedilir. Böylece organizma "işe yarayanı tutar".

Sadece stdlib + pytest (zaten var). state/ git'e girmez.
"""
import json
import re
import subprocess
import time
from pathlib import Path

from config import CONFIG


def _lineage_file() -> Path:
    return CONFIG.state_dir / "evolution.json"


def measure_fitness(base_dir: Path = None) -> dict:
    """Mevcut sürümün fitness'ını ölç. {score, tests_passed, tests_failed, skills, modules}.
    Çekirdek: geçen test sayısı. Yan: skill + modül zenginliği (yetenek)."""
    base_dir = base_dir or CONFIG.base_dir
    passed = failed = 0
    try:
        r = subprocess.run(["python", "-m", "pytest", "-q", "--no-header",
                            "-p", "no:cacheprovider"],
                           cwd=str(base_dir), capture_output=True, text=True, timeout=300)
        out = (r.stdout or "") + (r.stderr or "")
        mp = re.search(r"(\d+) passed", out)
        mf = re.search(r"(\d+) failed", out)
        passed = int(mp.group(1)) if mp else 0
        failed = int(mf.group(1)) if mf else 0
    except Exception:
        pass
    skills = len(list((base_dir / "skills").glob("*/SKILL.md"))) if (base_dir / "skills").exists() else 0
    modules = len(list((base_dir / "agent").glob("*.py"))) if (base_dir / "agent").exists() else 0
    # Skor: geçen test ağırlıklı; başarısız test AĞIR ceza; yetenek küçük bonus
    score = passed * 10 - failed * 100 + skills * 2 + modules
    return {"score": score, "tests_passed": passed, "tests_failed": failed,
            "skills": skills, "modules": modules}


def load_lineage() -> dict:
    try:
        return json.loads(_lineage_file().read_text(encoding="utf-8"))
    except Exception:
        return {"version": "0.1.0", "generation": 0, "history": []}


def _bump(version: str) -> str:
    parts = (version or "0.1.0").split(".")
    while len(parts) < 3:
        parts.append("0")
    try:
        parts[2] = str(int(parts[2]) + 1)
    except Exception:
        parts = ["0", "1", "1"]
    return ".".join(parts[:3])


def accept_generation(fitness: dict, note: str = "") -> dict:
    """Bir mutasyon fitness'ı koruyarak/artırarak geçti -> yeni NESİL kaydet.
    Versiyonu yükseltir, soyağacına ekler. Dönen: yeni soyağacı başı."""
    lin = load_lineage()
    new_version = _bump(lin.get("version", "0.1.0"))
    gen = lin.get("generation", 0) + 1
    entry = {"generation": gen, "version": new_version, "ts": time.time(),
             "fitness": fitness.get("score", 0),
             "tests_passed": fitness.get("tests_passed", 0),
             "note": (note or "")[:200]}
    lin["version"] = new_version
    lin["generation"] = gen
    lin.setdefault("history", []).append(entry)
    lin["history"] = lin["history"][-100:]
    try:
        _lineage_file().parent.mkdir(parents=True, exist_ok=True)
        _lineage_file().write_text(json.dumps(lin, ensure_ascii=False, indent=2), encoding="utf-8")
    except Exception:
        pass
    return entry


def is_improvement(before: dict, after: dict) -> bool:
    """after, before'dan en az eşit mi (test KIRMADI ve fitness düşmedi)?
    Organizma kuralı: işe yaramayan (fitness düşüren) mutasyon KABUL EDİLMEZ."""
    if after.get("tests_failed", 0) > 0:
        return False
    return after.get("score", 0) >= before.get("score", 0)


def summary() -> str:
    lin = load_lineage()
    h = lin.get("history", [])
    last = h[-1] if h else None
    s = f"🧬 Versiyon v{lin.get('version','0.1.0')} · nesil {lin.get('generation',0)}"
    if last:
        s += f" · fitness {last.get('fitness','?')} ({last.get('tests_passed','?')} test)"
    return s
