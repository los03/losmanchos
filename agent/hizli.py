# -*- coding: utf-8 -*-
"""Token tasarrufu: mekanik işi script yapsın, LLM yalnız özeti görsün.

  python -m agent.hizli test            değişen dosyaların testlerini koştur, kısa özet
  python -m agent.hizli test --tam      tüm suite (push öncesi bir kez)
  python -m agent.hizli test --detay    hatalarda kısa traceback
  python -m agent.hizli fark            değişikliklerin kısa özeti (en çok 15 satır)
  python -m agent.hizli kos -- <komut>  herhangi komut: yalnız son 12 satır + çıkış kodu
  python -m agent.hizli olcum           gerçek görev başı ortalama (state/meter.jsonl); --baseline: şimdiki değeri referans kaydet, sonra farkı göster
  python -m agent.hizli boyut           oturum başı okunan dosyaların bayt/~token dökümü + en büyük 5 skill
"""
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
MAX_TEST_FILES = 12
TAIL = 12


def _run(cmd, timeout=900):
    try:
        r = subprocess.run(cmd, cwd=str(BASE), capture_output=True, text=True, timeout=timeout)
        return r.returncode, (r.stdout + r.stderr)
    except subprocess.TimeoutExpired:
        return 124, "zaman aşımı"
    except Exception as e:  # noqa: BLE001
        return 127, str(e)


def degisenler():
    _, a = _run(["git", "diff", "--name-only", "HEAD"])
    _, b = _run(["git", "ls-files", "-o", "--exclude-standard"])
    return sorted({l.strip() for l in (a + "\n" + b).splitlines() if l.strip()})


def ilgili_testler(files, tests_dir=None):
    tdir = Path(tests_dir) if tests_dir else BASE / "tests"
    if not tdir.exists():
        return []
    found = set()
    alltests = sorted(tdir.glob("test_*.py"))
    for f in files:
        p = Path(f)
        if p.suffix != ".py":
            continue
        if p.parent.name == "tests" or p.name.startswith("test_"):
            if (tdir / p.name).exists():
                found.add(tdir / p.name)
            continue
        stem = p.stem
        if (tdir / f"test_{stem}.py").exists():
            found.add(tdir / f"test_{stem}.py")
        mod = ".".join(p.with_suffix("").parts)
        pat = re.compile(r"\b" + re.escape(mod) + r"\b|\bimport\s+" + re.escape(stem) + r"\b|"
                         r"from\s+" + re.escape(".".join(p.parent.parts)) + r"\s+import\s+[^\n]*\b" + re.escape(stem) + r"\b")
        for t in alltests:
            try:
                if pat.search(t.read_text(encoding="utf-8", errors="ignore")):
                    found.add(t)
            except OSError:
                pass
    return sorted(found)


def sikistir_pytest(out, rc):
    lines = [l for l in out.splitlines() if l.strip()]
    summ = next((l for l in reversed(lines) if re.search(r"\b(passed|failed|error|no tests ran)\b", l)), "")
    if rc == 0:
        return summ or "ok"
    fails = [l for l in lines if l.startswith(("FAILED", "ERROR"))][:15]
    body = fails or lines[-TAIL:]
    return "\n".join(body + ([summ] if summ and summ not in body else []))


def cmd_test(args):
    tam = "--tam" in args
    detay = "--detay" in args
    base = [sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider",
            "--tb=short" if detay else "--tb=line"]
    if tam:
        targets = []
    else:
        files = degisenler()
        tests = ilgili_testler(files)
        if not tests:
            print(f"ilgili test bulunamadı ({len(files)} değişen dosya) → --tam öner")
            return 0
        if len(tests) > MAX_TEST_FILES:
            print(f"{len(tests)} test dosyası ilgili (>{MAX_TEST_FILES}) → --tam kullan")
            return 0
        targets = [str(t) for t in tests]
        print("koşan: " + ", ".join(t.name for t in tests))
    rc, out = _run(base + targets)
    print(sikistir_pytest(out, rc))
    return rc


def cmd_fark(_args):
    _, stat = _run(["git", "diff", "--stat", "HEAD"])
    _, new = _run(["git", "ls-files", "-o", "--exclude-standard"])
    lines = [l for l in stat.splitlines() if l.strip()]
    newf = [l for l in new.splitlines() if l.strip()]
    out = lines[:12]
    if len(lines) > 12:
        out.append(f"… +{len(lines) - 12} satır")
    if newf:
        out.append("yeni: " + ", ".join(newf[:8]) + (f" … +{len(newf) - 8}" if len(newf) > 8 else ""))
    print("\n".join(out) or "değişiklik yok")
    return 0


def cmd_kos(args):
    if args and args[0] == "--":
        args = args[1:]
    if not args:
        print("kullanım: kos -- <komut>")
        return 2
    rc, out = _run(args)
    lines = out.splitlines()
    if len(lines) > TAIL:
        print(f"[… {len(lines) - TAIL} satır kesildi]")
    print("\n".join(lines[-TAIL:]))
    print(f"[çıkış {rc}]")
    return rc


def _tok(n):
    return max(1, n // 3)  # kaba: ~3 bayt ≈ 1 token (Türkçe/UTF-8)


def cmd_boyut(_args):
    """Oturum başı maliyet: hangi dosya pahalı? (yalnız bayt sayar, içerik basmaz)"""
    rows = []
    for f in ("CLAUDE.md", "HANDOFF.md"):   # skills/README.md okunmaz (skillbook match)
        p = BASE / f
        if p.exists():
            rows.append((f, p.stat().st_size))
    rc, out = _run([sys.executable, "-m", "agent.durum"])
    rows.append(("agent.durum çıktısı", len(out.encode("utf-8"))))
    top = int(sum(n for _, n in rows))
    for name, n in rows:
        print(f"{name:<22}{n:>7} B  ~{_tok(n):>5} tok")
    print(f"{'TOPLAM (oturum başı)':<22}{top:>7} B  ~{_tok(top):>5} tok")
    sk = sorted(((p.stat().st_size, p.parent.name) for p in (BASE / "skills").glob("*/SKILL.md")), reverse=True)
    print("\nen büyük skill'ler (yalnız yüklenince):")
    for n, name in sk[:5]:
        print(f"  {name:<20}{n:>6} B  ~{_tok(n):>5} tok")
    return 0


def cmd_olcum(args):
    """Önce/sonra: `olcum --baseline` (değişiklikten önce) → birkaç görev koştur → `olcum` (fark)."""
    import json
    sys.path.insert(0, str(BASE))
    from config import CONFIG
    from tools.meter import aggregate
    cur = aggregate()
    bp = Path(CONFIG.state_dir) / "meter_baseline.json"
    if "--baseline" in args:
        bp.parent.mkdir(parents=True, exist_ok=True)
        bp.write_text(json.dumps(cur), encoding="utf-8")
        print(f"referans kaydedildi: {cur.get('tasks', 0)} görev, görev başı ~{cur.get('avg_est_tokens', 0)} tok")
        return 0
    if not cur.get("tasks"):
        print("kayıt yok: önce Termux'ta birkaç görev koştur (state/meter.jsonl dolar)")
        return 0
    print(f"{cur['tasks']} görev | görev başı ~{cur['avg_est_tokens']} tok, {cur['avg_calls']} çağrı, {cur['avg_secs']} sn")
    try:
        base = json.loads(bp.read_text(encoding="utf-8"))
    except Exception:  # noqa: BLE001
        print("(referans yok: `olcum --baseline` ile kaydet)")
        return 0
    # referanstan SONRAKİ görevleri ayır: toplamdan referans toplamını çıkar
    dn = cur["tasks"] - base.get("tasks", 0)
    if dn <= 0:
        print("referanstan beri yeni görev yok")
        return 0
    new_tok = (cur["total_est_tokens"] - base.get("total_est_tokens", 0)) // dn
    old = base.get("avg_est_tokens", 0)
    pct = f"{(new_tok - old) * 100 // old:+d}%" if old else "n/a"
    print(f"referans ~{old} tok → yeni ({dn} görev) ~{new_tok} tok ({pct})")
    return 0


def main(argv=None):
    a = list(sys.argv[1:] if argv is None else argv)
    if not a or a[0] not in ("test", "fark", "kos", "boyut", "olcum"):
        print(__doc__)
        return 2
    return {"test": cmd_test, "fark": cmd_fark, "kos": cmd_kos, "boyut": cmd_boyut, "olcum": cmd_olcum}[a[0]](a[1:])


if __name__ == "__main__":
    sys.exit(main())
