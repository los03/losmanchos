"""TEK KOMUT otomatik bug bounty: hedefi ver, recon+kapsam+tarama+LLM analiz+rapor hepsi otomatik.

  python -m agent.bugbounty_auto <hedef> [--yes] [--llm-yok]

--yes       : kapsam dosyası yoksa sorma, KONSERVATİF varsayılanla (yalnız hedef+alt alanları) devam et
--llm-yok   : LLM'siz çalıştır (yalnız recon+nuclei+scanner; rapor LLM özetsiz, ham bulgu listesi)

Kapsam dosyası varsa (state/scope/<alan>.json) her zaman onu kullanır, sormaz. Yoksa ve --yes
verilmemişse tek bir onay sorar (programın GERÇEK kapsamı girilmezse yanlış hedefe aktif tarama riski).
Çıktı: reports/bugbounty/<alan>-<zaman>.md (ayrıca stdout'a tam metin) + pano'ya 'bulundu' bildirimi
(kritik/yüksek nuclei veya >=2 doğrulanmış scanner bulgusu varsa).
"""
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse


def _domain(target: str) -> str:
    u = urlparse(target if "://" in target else "http://" + target)
    return (u.netloc or u.path).split(":")[0].split("/")[0]


def _ensure_scope(domain: str, auto_yes: bool, log=print) -> bool:
    """Kapsam dosyası varsa True. Yoksa --yes ile konservatif varsayılan yazar, aksi halde onay ister."""
    from agent.scope import Scope
    p = Path("state/scope") / f"{domain}.json"
    if p.exists():
        return True
    if not auto_yes:
        try:
            ans = input(f"⚠ {domain} için kapsam dosyası yok. Konservatif varsayılanla (yalnız bu alan+alt alanları) "
                        f"devam edilsin mi? [e/H]: ").strip().lower()
        except Exception:
            ans = ""
        if ans not in ("e", "evet", "y", "yes"):
            log(f"İptal. Önce: python -m agent.scope set {domain} --in '*.{domain}' --out '...'")
            return False
    sc = Scope.default_for(domain)
    import json
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps({"in": sc.inc, "out": sc.out}, indent=2), encoding="utf-8")
    log(f"  🛡 kapsam: konservatif varsayılan yazıldı ({p})")
    return True


def run(target: str, auto_yes: bool = False, use_llm: bool = True, log=print) -> str:
    """Uçtan uca: kapsam onayı -> recon/nuclei/scanner (run_expert_mode) -> rapor dosyası. Tam metni döndürür."""
    domain = _domain(target)
    if not _ensure_scope(domain, auto_yes, log):
        return ""

    client = None
    if use_llm:
        try:
            from agent.client import make_client
            client = make_client()
        except Exception as e:
            log(f"  LLM istemcisi kurulamadı ({type(e).__name__}), LLM'siz devam ediliyor")

    from agent.bugbounty import run_expert_mode
    from agent.scanner import ParallelScanner
    url = target if "://" in target else "http://" + target
    scanner = ParallelScanner(url)
    report = run_expert_mode(target, client, scanner, log=log)

    out = Path("reports/bugbounty")
    out.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    fp = out / f"{domain}-{ts}.md"
    fp.write_text(report, encoding="utf-8")
    log(f"\n📄 rapor: {fp}")

    _notify_if_notable(domain, report, fp, log)
    return report


def _notify_if_notable(domain: str, report: str, fp: Path, log=print) -> None:
    """Kritik/yüksek nuclei bulgusu ya da >=2 doğrulanmış bulgu varsa pano'ya 'bulundu' düşer."""
    crit_hi = report.count("[CRITICAL]") + report.count("[HIGH]")
    confirmed = sum(1 for ln in report.splitlines() if ln.startswith("- [") and "%" in ln and "/" not in ln[:3])
    if crit_hi < 1 and confirmed < 2:
        return
    try:
        from agent.autopilot import add_task
        add_task(f"[bugbounty] {domain}: olası bulgu ({crit_hi} kritik/yüksek nuclei, rapor: {fp})")
        log("  📌 pano: bulundu bildirimi eklendi")
    except Exception as e:
        log(f"  pano bildirimi atlandı: {type(e).__name__}")


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else list(argv)
    pos = [x for x in a if not x.startswith("--")]
    if not pos:
        print(__doc__)
        return 1
    rep = run(pos[0], auto_yes="--yes" in a, use_llm="--llm-yok" not in a)
    return 0 if rep else 2


if __name__ == "__main__":
    sys.exit(main())
