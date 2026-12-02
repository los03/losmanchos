# -*- coding: utf-8 -*-
"""Losmanchos self-upgrade.
Kullanici onaylarsa, preflight onerilerini LLM ile uygular.
Acilista otomatik (CONFIG.auto_upgrade) veya onayla calisir. Hata olursa bellekteki eski icerigi geri yazar (yedek dosyasi uretmez; kalici gecmis git'te).
"""
from pathlib import Path
from datetime import datetime
import re

BASE = Path(__file__).parent.parent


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

    # HAKEM DOSYASI KORUMASI (defense-in-depth; eskiden yoktu)
    try:
        from config import CONFIG as _C
        if rel in getattr(_C, "judge_files", ()):
            return f"Hakem dosyasi, otomatik degistirilemez: {rel}"
    except Exception:
        pass

    # Syntax ön-kontrolü (dosyaya DOKUNMADAN)
    import py_compile, tempfile, os, subprocess, sys as _sys
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8") as f:
            f.write(new_code)
            tmp_path = f.name
        py_compile.compile(tmp_path, doraise=True)
    except Exception as e:
        return f"Yeni kod SYNTAX HATALI, uygulanmadi: {e}"
    finally:
        if tmp_path:
            try:
                os.unlink(tmp_path)
            except Exception:
                pass

    # PATCH-ONLY POLİTİKA: tam dosya yazma YOK. Değişikliği self_editor.propose'a
    # devret — küçük farkları patch_file ile uygular (judge/tests/kök korumalı),
    # büyük/riskli değişikliği REDDEDER (dosya tam yazma ile ezilmez). Böylece
    # selfupgrade ile self_editor tek güvenlik politikasında birleşir.
    try:
        from agent.self_editor import get_self_editor
        pr = get_self_editor().propose(rel, new_code, reason=suggestion.message,
                                       require_approval=False)
    except Exception as e:
        _log(rel, suggestion.message, f"HATA propose: {e}")
        return f"Uygulama hatasi: {e}"
    if not pr.ok:
        return f"Uygulanmadi (patch-only politika): {pr.error or pr.action}"

    # Import testi: ayri surecte modulu yukle; basarisizsa ESKI icerige tam geri dön
    mod_name = rel[:-3].replace("/", ".") if rel.endswith(".py") else rel
    try:
        check = subprocess.run(
            [_sys.executable, "-c", f"import {mod_name}"],
            cwd=str(BASE), capture_output=True, text=True, timeout=30,
        )
    except Exception:
        check = None
    if check is not None and check.returncode != 0:
        try:
            path.write_text(current, encoding="utf-8")   # birebir geri al
        except Exception:
            pass
        err = (check.stderr or check.stdout or "").strip()[:300]
        _log(rel, suggestion.message, "ROLLBACK import: " + err[:80])
        return f"Import hatasi, geri alindi: {err}"

    _log(rel, suggestion.message, "OK")
    return f"✅ Uygulandi (patch): {rel} (geri alma: git checkout -- {rel})"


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
    high her zaman atlanir. Geri alma git ile yapilir.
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
