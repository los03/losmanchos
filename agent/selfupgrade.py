# -*- coding: utf-8 -*-
"""Losmanchos self-upgrade.
Kullanici onaylarsa, preflight onerilerini LLM ile uygular.
Acilista otomatik (CONFIG.auto_upgrade) veya onayla calisir. Her degisiklikten once .bak alir, hata olursa geri yukler.
"""
from pathlib import Path
from datetime import datetime
import re

BASE = Path(__file__).parent.parent


def _backup(rel_path: str) -> str:
    src = BASE / rel_path
    if not src.exists():
        return ""
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    dst = src.with_name(src.name + f".bak_selfupgrade_{ts}")
    dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return str(dst)


def _log(rel: str, msg: str, status: str) -> None:
    try:
        lf = BASE / "state" / "selfupgrade.log"
        lf.parent.mkdir(parents=True, exist_ok=True)
        line = f"[{datetime.now().isoformat()}] {rel} | {msg[:100]} | {status}".replace("\n", " ")
        with open(lf, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def apply_suggestion(agent_loop, suggestion, confirm=False) -> str:
    """Tek bir oneriyi LLM ile uygula. confirm=True ise gercekten yazar."""
    rel = {
        "scanner": "agent/scanner.py",
        "loop": "agent/loop.py",
        "intent": "agent/intent.py",
        "config": "config.py",
    }.get(suggestion.area, "agent/scanner.py")

    path = BASE / rel
    if not path.exists():
        return f"Dosya yok: {rel}"

    current = path.read_text(encoding="utf-8")

    prompt = (
        "Sen bir Python gelistiricisisin. Asagidaki dosyayi OKU ve "
        "belirtilen iyilestirmeyi UYGULA.\n\n"
        f"DOSYA: {rel}\n"
        f"IYILESTIRME: {suggestion.message}\n"
        f"IPUCU: {suggestion.fix_hint or '(yok)'}\n\n"
        "KURALLAR:\n"
        "- Mevcut kodun calismasini BOZMA\n"
        "- Sadece EKLE veya kucuk duzeltme yap; buyuk refactor YAPMA\n"
        "- Yorumlari Turkce yaz\n"
        "- Cevabini SADECE ```python ... ``` blogunda ver\n"
        "- Baska aciklama yazma\n\n"
        "MEVCUT DOSYA:\n"
        "```python\n" + current + "\n```"
    )

    try:
        raw = agent_loop._ask(prompt, task_type="command")
    except Exception as e:
        return f"LLM hatasi: {e}"

    m = re.search(r"```(?:python)?\s*\n(.*?)```", raw or "", re.DOTALL)
    if not m:
        return "LLM kod uretmedi (python blogu yok)"
    new_code = m.group(1).strip()

    if len(new_code) < 50:
        return "LLM cok kisa kod uretti, atlandi"

    if not confirm:
        # Onizleme
        return f"ONERI ({rel}):\n{new_code[:800]}\n... (onay icin 'uygula' yaz)"

    # Boyut-kucalme korumasi: LLM dosyayi kissaltip/kesmis olabilir
    if len(new_code) < 0.6 * len(current):
        return (f"Yeni kod cok kucuk ({len(new_code)} < {current and int(0.6*len(current))} "
                f"bayt beklenirdi), LLM dosyayi kesmis olabilir -- atlandi")

    # Yedek al
    bak = _backup(rel)
    try:
        # Py compile kontrolu
        import py_compile, tempfile, os, subprocess, sys as _sys
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(new_code)
            tmp_path = f.name
        try:
            py_compile.compile(tmp_path, doraise=True)
        except Exception as e:
            os.unlink(tmp_path)
            return f"Yeni kod SYNTAX HATALI, uygulanmadi: {e}"
        os.unlink(tmp_path)

        # Gercek import testi: ayri bir Python surecinde modulu import etmeyi dene
        path.write_text(new_code, encoding="utf-8")
        mod_name = rel[:-3].replace("/", ".") if rel.endswith(".py") else rel
        check = subprocess.run(
            [_sys.executable, "-c", f"import {mod_name}"],
            cwd=str(BASE), capture_output=True, text=True, timeout=30,
        )
        if check.returncode != 0:
            # Geri al
            if bak and Path(bak).exists():
                path.write_text(Path(bak).read_text(encoding="utf-8"), encoding="utf-8")
            err = (check.stderr or check.stdout or "").strip()[:300]
            _log(rel, suggestion.message, "ROLLBACK import: " + err[:80])
            return f"Import hatasi, geri alindi: {err}"

        # Log
        try:
            log_file = BASE / "state" / "selfupgrade.log"
            log_file.parent.mkdir(parents=True, exist_ok=True)
            from datetime import datetime as _dt
            with open(log_file, "a", encoding="utf-8") as f:
                f.write(f"[{_dt.now().isoformat()}] {rel} | {suggestion.message[:100]} | OK\n")
        except Exception:
            pass

        return f"✅ Uygulandi: {rel}\nYedek: {bak}"
    except Exception as e:
        try:
            if bak and Path(bak).exists():
                path.write_text(Path(bak).read_text(encoding="utf-8"), encoding="utf-8")
        except Exception:
            pass
        _log(rel, suggestion.message, f"HATA geri alindi: {e}")
        return f"Uygulama hatasi (geri alindi): {e}"


def upgrade_all(agent_loop, confirm=False) -> str:
    from agent.preflight import run_preflight
    pres = run_preflight()
    fixable = [s for s in pres.issues if s.auto_fixable]
    if not fixable:
        return "Otomatik duzeltilebilir sorun yok."
    results = []
    for s in fixable[:3]:  # en fazla 3 oneri
        r = apply_suggestion(agent_loop, s, confirm=confirm)
        results.append(f"[{s.area}] {s.message}\n  -> {r[:400]}")
    return "\n\n".join(results)

def auto_upgrade(agent_loop, max_suggestions: int = 3, auto_medium: bool = True) -> str:
    """OTOMATIK: low/info (ve istege bagli medium) onerileri otomatik uygula.
    high her zaman atlanir. Her degisiklikte .bak alinir.
    """
    from agent.preflight import run_preflight
    pres = run_preflight()

    # Filtrele: hangi oneriler otomatik uygulanabilir?
    applicable = []
    for s in pres.issues:
        if not s.auto_fixable:
            continue
        if s.severity == "high":
            continue  # asla otomatik
        if s.severity == "medium" and not auto_medium:
            continue
        applicable.append(s)

    if not applicable:
        return "Otomatik uygulanabilir oneri yok (veya hepsi 'high')."

    results = []
    applied = 0
    for s in applicable[:max_suggestions]:
        if not agent_loop:
            results.append(f"[{s.area}] {s.message} -> atlandi (agent yok)")
            continue
        try:
            r = apply_suggestion(agent_loop, s, confirm=True)
            results.append(f"[{s.severity}/{s.area}] {s.message}\n  -> {r[:200]}")
            if "✅" in r:
                applied += 1
        except Exception as e:
            results.append(f"[{s.area}] {s.message} -> HATA: {e}")

    header = f"🤖 OTOMATIK YUKSELTME: {applied}/{len(applicable[:max_suggestions])} uygulandi\n"
    return header + "\n".join(results)


def format_auto_result(res: str) -> str:
    return res
