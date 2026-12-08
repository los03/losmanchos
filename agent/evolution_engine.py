# -*- coding: utf-8 -*-
"""Evrim motoru: FITNESS (uygunluk skoru) + VERSİYON SOYAĞACI (nesiller).

Organizma benzetmesi: her başarılı evrim bir NESİL. "Bir üst versiyona geçmek"
ölçülebilir olmalı -> fitness skoru. Soyağacı state/evolution.json'da tutulur:
her nesil {generation, version, fitness, ts, note}.

Fitness = ANLAMLI geçen test sayısı (asıl sağlık) + yetenek zenginliği + test ÇEŞİTLİLİĞİ.
Testler fitness'ın çekirdeği: bir mutasyon fitness'ı DÜŞÜRMEDEN geçerse kabul;
düşürürse (test kırılırsa) reddedilir. Böylece organizma "işe yarayanı tutar".

Test KANDIRMA koruması (ajan kendi skorunu şişirmesin):
- Anlamsız test (assert yok / sadece sabit assert: `assert True`, `assert 1 == 1`)
  skora SAYILMAZ (geçen testten düşülür).
- Modül bonusu sadece gerçek modüllere (içi boş/saplama dosya bonus vermez).
- Çeşitlilik: gerçek testi olan modül sayısı bonus verir; aynı modüle yüzlerce test
  eklemek yerine testsiz modülleri kapsamak daha çok kazandırır.

Sadece stdlib + pytest (zaten var). state/ git'e girmez.
"""
import ast
import json
import re
import subprocess
import time
from pathlib import Path

from config import CONFIG


def _lineage_file() -> Path:
    return CONFIG.state_dir / "evolution.json"


def _const_expr(node) -> bool:
    """Değişken/çağrı/öznitelik/indeks içermeyen ifade (assert True, 1 == 1, not False)."""
    return not any(isinstance(x, (ast.Name, ast.Call, ast.Attribute, ast.Subscript))
                   for x in ast.walk(node))


def _is_meaningful_test(fn) -> bool:
    """En az bir sabit-olmayan assert ya da raises/warns/assertX çağrısı var mı?"""
    for n in ast.walk(fn):
        if isinstance(n, ast.Assert) and not _const_expr(n.test):
            return True
        if isinstance(n, ast.Call):
            f = n.func
            name = f.attr if isinstance(f, ast.Attribute) else getattr(f, "id", "")
            if name in ("raises", "warns") or name.startswith("assert"):
                return True
    return False


def analyze_test_source(src: str) -> tuple:
    """Tek test dosyası kaynağı -> (anlamlı, anlamsız) test sayısı. Bozuk kaynak -> (0, 0)."""
    try:
        tree = ast.parse(src)
    except Exception:
        return 0, 0
    m = t = 0
    for n in ast.walk(tree):
        if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name.startswith("test"):
            if _is_meaningful_test(n):
                m += 1
            else:
                t += 1
    return m, t


def analyze_tests(base_dir: Path) -> dict:
    """tests/test_*.py AST taraması. {meaningful, trivial, tested_modules(set)}.
    Sadece okur; test çalıştırmaz. Bozuk dosya atlanır."""
    meaningful = trivial = 0
    tested = set()
    tdir = base_dir / "tests"
    if not tdir.exists():
        return {"meaningful": 0, "trivial": 0, "tested_modules": tested}
    for tf in sorted(tdir.glob("test_*.py")):
        try:
            src = tf.read_text(encoding="utf-8")
        except Exception:
            continue
        m, t = analyze_test_source(src)
        meaningful += m
        trivial += t
        if m:
            tested.add(tf.stem[len("test_"):])
    return {"meaningful": meaningful, "trivial": trivial, "tested_modules": tested}


def _real_modules(base_dir: Path) -> list:
    """agent/*.py içinde saplama olmayanlar (>= 8 kod satırı). __init__ hariç."""
    out = []
    adir = base_dir / "agent"
    if not adir.exists():
        return out
    for f in sorted(adir.glob("*.py")):
        if f.name == "__init__.py":
            continue
        try:
            lines = [l for l in f.read_text(encoding="utf-8").splitlines()
                     if l.strip() and not l.strip().startswith("#")]
        except Exception:
            continue
        if len(lines) >= 8:
            out.append(f.stem)
    return out


def measure_fitness(base_dir: Path = None) -> dict:
    """Mevcut sürümün fitness'ını ölç.
    {score, tests_passed, tests_failed, skills, modules, trivial_tests, effective_tests,
     covered_modules}. Çekirdek: ANLAMLI geçen test sayısı (anlamsız testler sayılmaz)."""
    base_dir = base_dir or CONFIG.base_dir
    passed = failed = 0
    pytest_ok = True
    try:
        r = subprocess.run(["python", "-m", "pytest", "-q", "--no-header",
                            "-p", "no:cacheprovider"],
                           cwd=str(base_dir), capture_output=True, text=True, timeout=300)
        out = (r.stdout or "") + (r.stderr or "")
        # pytest KURULU DEĞİL mi? (CI/yeni kurulumda olabilir) — 0 testi sessizce
        # geçerli sanma; fitness anlamsız olur, evrim buna güvenmemeli.
        if "No module named pytest" in out or "No module named 'pytest'" in out:
            pytest_ok = False
        mp = re.search(r"(\d+) passed", out)
        mf = re.search(r"(\d+) failed", out)
        passed = int(mp.group(1)) if mp else 0
        failed = int(mf.group(1)) if mf else 0
    except Exception:
        pytest_ok = False
    skills = len(list((base_dir / "skills").glob("*/SKILL.md"))) if (base_dir / "skills").exists() else 0
    mods = _real_modules(base_dir)
    ta = analyze_tests(base_dir)
    covered = len([m for m in mods if m in ta["tested_modules"]])
    effective = max(0, passed - ta["trivial"])
    # Skor: anlamlı geçen test ağırlıklı; başarısız test AĞIR ceza; yetenek + çeşitlilik küçük bonus
    score = effective * 10 - failed * 100 + skills * 2 + len(mods) + covered * 3
    return {"score": score, "tests_passed": passed, "tests_failed": failed,
            "skills": skills, "modules": len(mods), "trivial_tests": ta["trivial"],
            "effective_tests": effective, "covered_modules": covered,
            "pytest_ok": pytest_ok}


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


def _git_head() -> str:
    """O anki git commit'i (kısa sha) — her neslin GERİ-ALMA çıpası. Başarısızsa ''."""
    try:
        from config import CONFIG
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(CONFIG.base_dir),
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except Exception:
        return ""


def accept_generation(fitness: dict, note: str = "") -> dict:
    """Bir mutasyon fitness'ı koruyarak/artırarak geçti -> yeni NESİL kaydet.
    Versiyonu yükseltir, soyağacına ekler, o neslin git commit'ini (head) ÇIPA olarak
    saklar — böylece sonra o nesle tek tek geri dönülebilir (lider kendini geliştiren
    ürünlerin 'update history + rollback' özelliği; Prime Intellect / Ouroboros 2026).
    Dönen: yeni soyağacı başı."""
    lin = load_lineage()
    new_version = _bump(lin.get("version", "0.1.0"))
    gen = lin.get("generation", 0) + 1
    entry = {"generation": gen, "version": new_version, "ts": time.time(),
             "fitness": fitness.get("score", 0),
             "tests_passed": fitness.get("tests_passed", 0),
             "head": _git_head(),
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


def find_generation(gen: int) -> dict:
    """Soyağacından bir neslin kaydını döndür (yoksa {})."""
    for e in load_lineage().get("history", []):
        if e.get("generation") == gen:
            return e
    return {}


def rollback_plan(gen: int) -> dict:
    """Bir nesle GERİ DÖNME planı (tavsiye; git'i KENDİ çalıştırmaz — güvenlik + dal
    politikası: force-push/history yeniden yazma YOK). O neslin git çıpasını (head) ve
    güvenli, yıkıcı-olmayan komutları döndürür: o neslden sonrasını geri alan 'git revert'
    ve farkı inceleme komutu. head yoksa plan yapılamaz. Dönen: {var, gen, version, head,
    revert_cmd, inspect_cmd, note}."""
    e = find_generation(gen)
    if not e:
        return {"var": False, "reason": f"nesil {gen} soyağacında yok"}
    head = (e.get("head") or "").strip()
    if not head:
        return {"var": False, "gen": gen, "reason": "bu neslin git çıpası (head) kayıtlı değil "
                "(eski kayıt); yalnız head'li nesiller geri alınabilir"}
    return {"var": True, "gen": gen, "version": e.get("version", ""), "head": head,
            "note": e.get("note", ""),
            # yıkıcı değil: history yeniden yazılmaz, yeni 'revert' commit'leri üretir
            "revert_cmd": f"git revert --no-edit {head}..HEAD",
            "inspect_cmd": f"git diff {head}..HEAD"}


GENEL_TOL = 0.1          # genel skor düşüş toleransı (seed başına varyans: 11 görev)


def is_improvement(before: dict, after: dict) -> bool:
    """after, before'dan en az eşit mi (test KIRMADI ve fitness düşmedi)?
    Organizma kuralı: işe yaramayan (fitness düşüren) mutasyon KABUL EDİLMEZ."""
    if after.get("tests_failed", 0) > 0:
        return False
    # GENEL yetenek (agent.evalgen, ezber-karşıtı) iki tarafta da ölçüldüyse: sabit set/test iyileşirken
    # genel skor belirgin düşüyorsa aşırı uyum -> reddet. Ölçüm yoksa eski davranış (geriye uyumlu).
    bg, ag = before.get("genel_score"), after.get("genel_score")
    if bg is not None and ag is not None and ag < bg - GENEL_TOL:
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


def history_text(n: int = 15) -> str:
    """Son n neslin fitness trendini göster (organizmanın gelişim soyağacı)."""
    lin = load_lineage()
    h = lin.get("history", [])
    if not h:
        return "🧬 Henüz evrim nesli yok. '/evrimles N' ile başlat."
    import time as _t
    lines = [f"🧬 EVRİM SOYAĞACI — v{lin.get('version','0.1.0')}, {lin.get('generation',0)} nesil"]
    prev = None
    for e in h[-n:]:
        f = e.get("fitness", 0)
        arrow = "" if prev is None else (" ↑" if f > prev else (" ↓" if f < prev else " ="))
        ts = _t.strftime("%m-%d %H:%M", _t.localtime(e.get("ts", 0)))
        head = e.get("head") or ""
        anchor = f" · {head}" if head else ""     # geri-alma çıpası (git commit)
        lines.append(f"  nesil {e.get('generation','?')} · v{e.get('version','?')} · "
                     f"fitness {f}{arrow} · {ts}{anchor}")
        prev = f
    if any(e.get("head") for e in h[-n:]):
        lines.append("  (geri alma: python -m agent.evolution_engine rollback <nesil>)")
    return "\n".join(lines)


def _rollback_cli(gen: int, uygula: bool) -> int:
    """CLI yardımcısı: planı yazdır; --uygula ile yıkıcı-olmayan revert'i çalıştır."""
    plan = rollback_plan(gen)
    if not plan.get("var"):
        print(f"❌ {plan.get('reason', 'plan yapılamadı')}")
        return 1
    print(f"🧬 Nesil {plan['gen']} (v{plan['version']}) · çıpa {plan['head']}")
    if plan.get("note"):
        print(f"   not: {plan['note']}")
    print(f"   incele:  {plan['inspect_cmd']}")
    print(f"   geri al: {plan['revert_cmd']}  (yıkıcı değil — yeni revert commit'leri)")
    if not uygula:
        print("   (çalıştırmak için: ... rollback <nesil> --uygula)")
        return 0
    from config import CONFIG
    r = subprocess.run(plan["revert_cmd"].split(), cwd=str(CONFIG.base_dir),
                       capture_output=True, text=True, timeout=120)
    print((r.stdout or "")[-800:])
    if r.returncode != 0:
        print(f"⚠ revert başarısız (çakışma olabilir): {(r.stderr or '')[-400:]}")
        print("   çözüm: çakışmaları elle gider veya 'git revert --abort'")
        return r.returncode
    print("✅ geri alındı (yeni revert commit'leri). Push etmeyi unutma.")
    return 0


if __name__ == "__main__":
    import sys
    args = sys.argv[1:]
    cmd = args[0] if args else "history"
    if cmd == "rollback" and len(args) >= 2:
        try:
            _gen = int(args[1])
        except ValueError:
            print("kullanım: python -m agent.evolution_engine rollback <nesil> [--uygula]")
            sys.exit(2)
        sys.exit(_rollback_cli(_gen, "--uygula" in args))
    elif cmd == "summary":
        print(summary())
    else:
        print(history_text())
