"""Elle YouTube yuklemesi icin hazir paket: baslik, aciklama, hashtag, etiket, alternatif basliklar, sabit yorum.

  python -m tools.yt_paket paket <senaryo>        # paketi yazdirir (video.sh bunu .txt'ye yazar)
  python -m tools.yt_paket kopyala <video.mp4|.txt>  # panoya SIRAYLA kopyalar (termux-api), Enter ile ilerler

Kurallar (YouTube): baslik <=100; aciklamadaki ilk 3 hashtag basligin ustunde gorunur, 15'ten fazla
hashtag varsa hepsi yok sayilir; Etiketler alani toplam <=500 karakter.
"""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

HANDLE = "@mindenginecore"
DISCLAIMER = ("Animated visualization of how an AI agent works "
              "(demo flow built from the agent's real modules), not a live screen recording.")
EXTRA_TAGS = ["AI agent", "autonomous AI", "AI demo", "Python", "Termux", "LLM",
              "coding with AI", "AI automation", "Mind Engine Core"]
BLOCKS = ("BASLIK", "ACIKLAMA", "ETIKETLER", "ALTERNATIF BASLIKLAR", "SABIT YORUM")


def _title(s: dict) -> str:
    # başlık = CTR'ın 1 numaralı etkeni: baslik > hook > slug (slug en son, zayıf)
    raw = s.get("baslik") or s.get("hook") or s["ad"]
    base = re.sub(r"\s*#shorts\s*$", "", raw, flags=re.I).strip()
    return base[:92].rstrip() + " #Shorts"


def _alt_titles(s: dict, main: str) -> list[str]:
    out = []
    hook = s.get("hook", "").strip()
    if hook:
        out.append(hook[:92].rstrip() + " #Shorts")
    out.append(("🤖 " + main)[:100])
    return [t for t in dict.fromkeys(out) if t != main]


def _hashtags(s: dict, limit: int = 8) -> list[str]:
    tags = ["Shorts"]
    for t in s.get("etiketler", []):
        t = "".join(w[:1].upper() + w[1:] for w in t.lstrip("#").split())
        t = re.sub(r"[^0-9A-Za-z]+", "", t)
        if t:
            tags.append(t)
    tags += ["AIAgent", "Python"]
    seen, out = set(), []
    for t in tags:
        if t.lower() not in seen:
            seen.add(t.lower())
            out.append("#" + t)
    return out[:limit]


def _tag_field(s: dict, cap: int = 450) -> str:
    raw = [t.lstrip("#").strip() for t in s.get("etiketler", [])] + EXTRA_TAGS
    seen, out, n = set(), [], 0
    for t in raw:
        if not t or t.lower() in seen or t.lower() == "shorts":
            continue
        if n + len(t) + 2 > cap:
            break
        seen.add(t.lower())
        out.append(t)
        n += len(t) + 2
    return ", ".join(out)


def _description(s: dict) -> str:
    parts = []
    if s.get("hook"):
        parts.append(s["hook"].strip())
    if s.get("aciklama"):
        parts.append(s["aciklama"].strip())
    if s.get("next"):
        parts.append(f"▶ Next: {s['next'].strip()}")
    parts.append(f"👍 Like if you want more AI experiments\n🔔 Subscribe: {HANDLE}")
    parts.append("⚠️ " + DISCLAIMER)
    parts.append(" ".join(_hashtags(s)))
    return "\n\n".join(parts)[:4900]


def _comment(s: dict) -> str:
    q = "Which task should I give the AI next? 👇"
    return f"{q}\n{s['next'].strip()}" if s.get("next") else q


def build(s: dict) -> str:
    main = _title(s)
    alts = _alt_titles(s, main)
    sections = {
        "BASLIK": main,
        "ACIKLAMA": _description(s),
        "ETIKETLER": _tag_field(s),
        "ALTERNATIF BASLIKLAR": "\n".join(alts),
        "SABIT YORUM": _comment(s),
    }
    return "\n\n".join(f"=== {k} ===\n{v}" for k, v in sections.items()) + "\n"


def parse(txt: str) -> dict[str, str]:
    """build() ciktisini bolumlere ayir."""
    out: dict[str, str] = {}
    cur = None
    for ln in txt.splitlines():
        m = re.fullmatch(r"=== (.+) ===", ln.strip())
        if m:
            cur = m.group(1)
            out[cur] = ""
        elif cur is not None:
            out[cur] += ln + "\n"
    return {k: v.strip() for k, v in out.items()}


def scenario(name: str) -> dict:
    d = json.load(open(Path(__file__).with_name("senaryolar.json"), encoding="utf-8"))
    for x in (d if isinstance(d, list) else d.get("senaryolar", d)):
        if x.get("ad") == name:
            return x
    raise SystemExit(f"senaryo yok: {name}")


def _copy(text: str) -> bool:
    if shutil.which("termux-clipboard-set"):
        subprocess.run(["termux-clipboard-set"], input=text.encode(), check=False)
        return True
    return False


def kopyala(path: str, _input=input) -> None:
    p = Path(path)
    txt = p.with_suffix(".txt") if p.suffix == ".mp4" else p
    sec = parse(txt.read_text(encoding="utf-8"))
    ok = bool(shutil.which("termux-clipboard-set"))
    if not ok:
        print("termux-api yok (pkg install termux-api + Termux:API uygulamasi): bolumleri ekrandan kopyala.\n")
    first = True
    for key, hint in (("BASLIK", "Baslik alani"), ("ACIKLAMA", "Aciklama alani"),
                      ("ETIKETLER", "Etiketler alani (Studio > Duzenle > Daha fazla secenek)"),
                      ("SABIT YORUM", "Yayinlayinca ilk yorum (sabitle)")):
        print(f"--- {key} ---\n{sec.get(key, '')}\n")
        copied = _copy(sec.get(key, ""))
        if first and p.suffix == ".mp4" and shutil.which("termux-share"):
            print("Video paylasim menusu aciliyor: YouTube'u sec, basligi yapistir.")
            subprocess.run(["termux-share", "-a", "send", str(p)], check=False)
        first = False
        if copied:
            _input(f"[{key}] KOPYALANDI -> {hint}'na yapistir; Termux'a don, Enter: ")


def main(argv: list[str]) -> int:
    if len(argv) >= 2 and argv[0] == "paket":
        print(build(scenario(argv[1])))
        return 0
    if len(argv) >= 2 and argv[0] == "kopyala":
        kopyala(argv[1])
        return 0
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
