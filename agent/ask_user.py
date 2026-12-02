"""Kullaniciya seçenekli soru sor — gorev sonunda takilinca.

LLM her duruma OZEL seçenekler uretir (sabit liste yok).
Kullanici secince cevap memory'ye kaydedilir ve runner devam eder.
"""

import json
import re
from typing import Callable


def _ask_llm_options(client, context: str, unresolved: list) -> list:
    """LLM'e 'bu durumda kullaniciya hangi seçenekleri sunalim' diye sor."""
    unresolved_txt = "\n".join(
        f"- Adim {r.step_idx + 1}: {r.action[:80]}\n"
        f"  gozlem: {r.observation.kind}"
        + (f" ({r.observation.reason})" if r.observation.reason else "")
        + f"\n  detay: {r.observation.detail[:200]}"
        for r in unresolved
    )

    prompt = (
        f"DURUM:\n{context}\n\n"
        f"COZULEMEYEN ADIMLAR:\n{unresolved_txt}\n\n"
        "Kullaniciya bu durumda NE YAPACAGINI sormak istiyorsun. "
        "Ona SOMUT, UYGULANABILIR seçenekler sun.\n\n"
        "Her seçenek bir SAYI + kisa aciklama + (opsiyonel) 'bilgi' seçenegi olmali.\n"
        "Ornek seçenekler (duruma gore uyarla, aynen kopyalama):\n"
        "  1. Devam et — farkli encoding/UA dene (otomatik)\n"
        "  2. Devam et — bu parametreyi birak, baska parametrelere gec\n"
        "  3. Bilgi ver — ben manuel bir sey biliyorum (header, bypass, vs.)\n"
        "  4. Bitir — bu noktayi 'erisilemedi' olarak raporla\n\n"
        "EN AZ 2, EN FAZLA 5 seçenek olsun. Her seçenek FIIL ile baslasin. "
        "Seçenekler birbirinden FARKLI olsun (kopya olmasin).\n\n"
        "Cevabini SADECE su JSON formatinda ver:\n"
        '{"question": "kullaniciya sorulacak soru (1-2 cumle)",\n'
        ' "options": [\n'
        '   {"n": 1, "label": "kisa baslik (max 60 char)", "hint": "bu secilirse ne olacak"},\n'
        '   {"n": 2, ...}\n'
        ' ]}\n\n'
        "Baska aciklama yazma."
    )

    try:
        chunks = []
        for c in client.complete(prompt, task_type="chat"):
            chunks.append(c)
        raw = "".join(chunks).strip()
    except Exception:
        return _default_options()

    data = _parse_json(raw)
    if not data or not data.get("options"):
        return _default_options()

    opts = []
    for o in data["options"]:
        if not isinstance(o, dict):
            continue
        try:
            n = int(o.get("n", len(opts) + 1))
        except Exception:
            n = len(opts) + 1
        label = (o.get("label") or "").strip()
        if not label:
            continue
        opts.append({"n": n, "label": label[:80],
                     "hint": (o.get("hint") or "").strip()[:160]})
    if not opts:
        return _default_options()
    return [{"question": data.get("question", "Ne yapmami istersin?"), "options": opts}]


def _default_options() -> list:
    return [{
        "question": "Bu noktada takildim. Ne yapmami istersin?",
        "options": [
            {"n": 1, "label": "Devam et — farkli yaklasim dene", "hint": "otomatik devam"},
            {"n": 2, "label": "Bilgi ver — manuel mudahale", "hint": "sen bilgi gireceksin"},
            {"n": 3, "label": "Bitir — erisilemedi olarak raporla", "hint": "durmadan bitir"},
        ],
    }]


def _parse_json(raw: str):
    if not raw:
        return None
    try:
        return json.loads(raw)
    except Exception:
        pass
    m = re.search(r"```(?:json)?\s*\n(.*?)```", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(1))
        except Exception:
            pass
    m = re.search(r"\{.*\}", raw, re.DOTALL)
    if m:
        try:
            return json.loads(m.group(0))
        except Exception:
            pass
    return None


def ask_with_options(client, context: str, unresolved: list,
                     on_info: Callable[[str], None] = None) -> str:
    """Kullaniciya seçenekli soru sor, cevabi dondur.

    Donen: kullanicinin sectigi label + (bilgi girildiyse) metin.
    """
    on_info = on_info or (lambda s: None)
    spec = _ask_llm_options(client, context, unresolved)[0]
    question = spec.get("question", "Ne yapmami istersin?")
    options = spec.get("options", [])

    # Ekrani ciz
    print()
    print("┌" + "─" * 56 + "┐")
    print("│ 🤔 " + question[:52].ljust(52) + "│")
    print("├" + "─" * 56 + "┤")
    for o in options:
        line = f"[{o['n']}] {o['label']}"
        if o.get("hint"):
            line += f"  — {o['hint']}"
        print("│ " + line[:54].ljust(54) + "│")
    print("└" + "─" * 56 + "┘")

    # Cevap al
    while True:
        try:
            raw = input("Seçim (sayı veya serbest metin): ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return "4. Bitir — kullanici iptal etti"

        if not raw:
            continue

        # Sayi mi?
        if raw.isdigit():
            n = int(raw)
            for o in options:
                if o["n"] == n:
                    label = o["label"]
                    # "Bilgi ver" seçeneği mi? Ek bilgi iste
                    if "bilgi" in label.lower() or "manuel" in label.lower():
                        try:
                            extra = input("Bilgi (tek satır): ").strip()
                        except (EOFError, KeyboardInterrupt):
                            extra = ""
                        if extra:
                            return f"{n}. {label} — KULLANICI BILGISI: {extra}"
                    return f"{n}. {label}"
            # Gecersiz sayi
            print(f"⚠ {raw} gecerli bir seçenek degil, tekrar dene.")
            continue

        # Serbest metin -> kullanici kendi cevabini yazdi
        return f"serbest: {raw}"


# ═══════════════════════════════════════════════════════════════
# YENI: kullaniciya SORMADAN seçenek öner — method.py sırayla dener
# ═══════════════════════════════════════════════════════════════
def propose_options(client, context: str, unresolved: list,
                    on_info: Callable[[str], None] = None) -> dict:
    """LLM'den seçenek listesi al, kullaniciya SORMADAN dondur.

    Donen: {"question": str, "options": [{"n", "label", "hint", "action_spec"?}, ...]}
    method.py bunlari sirayla _execute eder.
    """
    on_info = on_info or (lambda s: None)
    spec = _ask_llm_options(client, context, unresolved)[0]
    return spec
