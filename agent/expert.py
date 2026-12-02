"""LLM'den alan uzmanligi al — ezber yok, liste yok.

Her gorev icin LLM'e 'bu is nasil yapilir' sorar ve KARAR AGACI alir.
Sabit metodoloji/liste YOK — LLM her gorevde sifirdan uretir.
"""

import json
import re
from typing import Optional


def _extract_json(text: str) -> Optional[dict]:
    if not text:
        return None
    try:
        return json.loads(text)
    except Exception:
        pass
    m = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    m = re.search(r"\{.*\}", text, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return None


def get_expertise(task: str, llm_client, force_domain: Optional[str] = None) -> dict:
    """LLM'e sor: bu gorev hangi alan, adim adim nasil yapilir, ne zaman durulur.

    Donen sozluk:
      domain           : alan adi (security, yazilim, veri, ...)
      steps            : [ {action, observe, on_success, on_failure,
                            on_no_response, done_when}, ... ]
      tools            : kullanilmasi gereken araclar (opsiyonel)
      success_criteria : tek cumle basari kriteri
      pitfalls         : sik yapilan hatalar
    """
    hint = f"\nAlan: {force_domain}" if force_domain else ""

    prompt = f"""Kullanici gorevi: {task}{hint}

Bu gorevi yerine getirmek icin gereken uzmanligi cikar.
SADECE su JSON formatinda dondur:

{{
  "domain": "alan_adi (security, yazilim, veri, arastirma, genel, ...)",
  "steps": [
    {{
      "action": "bu adimda SOMUT olarak ne yapilacak (tek cumle, fiil ile baslasin)",
      "observe": "bu adimdan sonra NEYE BAKILACAK (status kodu, hata mesaji, cikti, dosya, vs.)",
      "on_success": "basariliysa sonraki adim ne (veya 'sonraki adima gec')",
      "on_failure": "basarisizsa ne yapilacak (alternatif yaklasim, farkli arac, vs.)",
      "on_no_response": "yanit hic gelmezse ne yapilacak (timeout/reset/dns — neden olabilir, nasil devam edilir)",
      "done_when": "bu adimin tamamlandigini nasil anlariz (olculebilir)"
    }}
  ],
  "tools": ["gerekli arac varsa yaz, yoksa bos liste"],
  "success_criteria": "tek cumle, net basari kriteri",
  "pitfalls": ["sik yapilan hata 1", "sik yapilan hata 2"],
  "manual_help_template": "takilinca kullaniciya sorulacak soru SABLONU (ornek: 'X parametresinde su hatayi aldim, ne yapmami istersin?')"
}}

KURALLAR:
- steps EN AZ 2, EN FAZLA 8 adim olsun.
- Her adim MUTLAKA observe + done_when icermeli (olculebilir).
- on_no_response BOS BIRAKILAMAZ — 'yanit gelmezse' her zaman bir plan olmali.
- Sabit payload/kelime listesi YAZMA. Somut hedefe uygulanacak YAKLASIM yaz.
- manual_help_template kullaniciya sorulacak soruyu tarif etsin (seçenekler dahil).
- Baska aciklama yazma, sadece JSON dondur."""

    try:
        chunks = []
        for chunk in llm_client.complete(prompt, task_type="chat"):
            chunks.append(chunk)
        raw = "".join(chunks).strip()
    except Exception as e:
        return _fallback(f"LLM hatasi: {e}")

    data = _extract_json(raw)
    if not data:
        return _fallback(f"JSON parse basarisiz: {raw[:200]}")

    steps = data.get("steps") or []
    # Dogrulama: her adimda observe + done_when olmali
    clean_steps = []
    for s in steps:
        if not isinstance(s, dict):
            continue
        action = (s.get("action") or "").strip()
        if not action:
            continue
        clean_steps.append({
            "action": action,
            "observe": (s.get("observe") or "").strip(),
            "on_success": (s.get("on_success") or "sonraki adima gec").strip(),
            "on_failure": (s.get("on_failure") or "alternatif dene").strip(),
            "on_no_response": (s.get("on_no_response") or "nedenini arastir, farkli yaklasim dene").strip(),
            "done_when": (s.get("done_when") or "").strip(),
        })

    if not clean_steps:
        return _fallback("LLM gecerli adim uretemedi")

    return {
        "domain": (data.get("domain") or "genel").strip(),
        "steps": clean_steps,
        "tools": data.get("tools") or [],
        "success_criteria": (data.get("success_criteria") or "Gorev tamamlandi").strip(),
        "pitfalls": data.get("pitfalls") or [],
        "manual_help_template": (data.get("manual_help_template") or "").strip(),
    }


def format_expertise(exp: dict) -> str:
    """Uzmanlik prompt'a eklenecek metne donustur."""
    lines = [f"## ALAN: {exp.get('domain', 'genel').upper()}", ""]
    lines.append("### ADIM ADIM YAKLASIM (ZORUNLU)")
    for i, s in enumerate(exp.get("steps", []), 1):
        lines.append(f"  {i}. EYLEM: {s['action']}")
        if s.get("observe"):
            lines.append(f"     GOZLEM: {s['observe']}")
        if s.get("done_when"):
            lines.append(f"     BITTI: {s['done_when']}")
        if s.get("on_success"):
            lines.append(f"     BASARILI: {s['on_success']}")
        if s.get("on_failure"):
            lines.append(f"     BASARISIZ: {s['on_failure']}")
        if s.get("on_no_response"):
            lines.append(f"     YANIT YOK: {s['on_no_response']}")
        lines.append("")
    if exp.get("tools"):
        lines.append("### ARACLAR: " + ", ".join(exp["tools"]))
    if exp.get("success_criteria"):
        lines.append("### BASARI KRITERI: " + exp["success_criteria"])
    if exp.get("pitfalls"):
        lines.append("### SIK HATALAR")
        for p in exp["pitfalls"]:
            lines.append(f"  - {p}")
    if exp.get("manual_help_template"):
        lines.append("### TAKILINCA SORU SABLONU: " + exp["manual_help_template"])
    return "\n".join(lines)


def _fallback(reason) -> dict:
    return {
        "domain": "genel",
        "steps": [
            {
                "action": "Gorevi anla, hedefi/dosyayi kontrol et",
                "observe": "Hedef/dosya erisilebilir mi, beklenen yapida mi",
                "on_success": "sonraki adima gec",
                "on_failure": "hedefi/dosyayi yeniden kontrol et, alternatif yol ara",
                "on_no_response": "erisim nedenini arastir (ag, izin, yol), kullaniciya sor",
                "done_when": "hedef/dosya dogrulandi",
            },
            {
                "action": "Asil islemi uygula",
                "observe": "Sonuc beklenen mi, hata var mi",
                "on_success": "sonucu kaydet, DONE",
                "on_failure": "hatayi incele, kucuk duzeltme yap, tekrar dene",
                "on_no_response": "islemin neden yanit vermedigini arastir",
                "done_when": "islem tamamlandi veya anlamli hata alindi",
            },
        ],
        "tools": [],
        "success_criteria": "Kullanici istegi karsilandi",
        "pitfalls": ["Acele etmek", "Dogrulamadan bitirmek"],
        "manual_help_template": "Gorevde takildim: <durum ozeti>. Ne yapmami istersin? [1] devam et [2] alternatif dene [3] bilgi ver [4] bitir",
        "_fallback_reason": str(reason),
    }


if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Kullanim: python agent/expert.py 'gorev'")
        sys.exit(1)
    class MockClient:
        def complete(self, prompt, task_type="chat"):
            yield '{"domain": "genel", "steps": [{"action": "test", "observe": "cikti", "on_success": "devam", "on_failure": "tekrar", "on_no_response": "sor", "done_when": "ok"}], "tools": [], "success_criteria": "ok", "pitfalls": [], "manual_help_template": "takildim"}'
    exp = get_expertise(sys.argv[1], MockClient())
    print(format_expertise(exp))
