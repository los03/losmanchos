"""Tek-atış: soruyu AgentLoop'a sor (losmanchos.py ile AYNI ajan), temiz yanıtı
/tmp/ask_answer.json'a yaz. GitHub Actions (ask.yml) kullanır: yerelde LLM kotası
yokken beyin sohbeti isteği burada, Actions sırlarıyla (DEEPSEEK/EVREN) çalışır.

Soru: ortam değişkeni Q (ya da LOS_ASK_Q), yoksa stdin. Çıktı yalnız yanıt metni;
token/sır redakte edilir (loga/dosyaya sızmaz)."""
from __future__ import annotations

import json
import os
import pathlib
import sys


def _redact(s: str) -> str:
    try:
        from agent import livesync as LS
        return LS._redact(s)
    except Exception:  # noqa: BLE001
        for k in ("DEEPSEEK_TOKEN", "GH_TOKEN", "GITHUB_TOKEN", "LOS_OPENAI_API_KEY",
                  "KAGGLE_KEY"):
            v = os.environ.get(k)
            if v:
                s = s.replace(v, "***")
        return s


def ask(q: str) -> str:
    """Soruyu ajana sor, temiz yanıtı döndür."""
    import losmanchos as L
    client = L.make_client()
    loop, _split = L._make_loop(client)
    return (loop.run(q) or "").strip()


def main() -> None:
    q = os.environ.get("Q") or os.environ.get("LOS_ASK_Q") or ""
    if not q and not sys.stdin.isatty():
        try:
            q = sys.stdin.read()
        except Exception:  # noqa: BLE001
            q = ""
    q = (q or "").strip()
    out = {"q": q[:2000], "text": ""}
    if not q:
        out["text"] = "(boş soru)"
    else:
        try:
            out["text"] = ask(q) or "(boş yanıt)"
        except Exception as e:  # noqa: BLE001
            out["text"] = "Ajan hatası: " + str(e)[:300]
    out["text"] = _redact(out["text"])
    dest = pathlib.Path(os.environ.get("LOS_ASK_OUT") or "/tmp/ask_answer.json")
    dest.write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
    print(out["text"][:800])


if __name__ == "__main__":
    main()
