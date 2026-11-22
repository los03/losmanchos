# -*- coding: utf-8 -*-
"""Tembel skill sistemi (PaiCLI/superpowers esinli): yetenekler dosya olarak.

Her skill `skills/<ad>/SKILL.md` — başında frontmatter (name/description/tags),
altında tam talimat. İŞLEYİŞ:
  - index(): sadece ad + kısa açıklama (prompt'a girer, küçük kalır).
  - match(user_msg): n-gram/kelime örtüşmesiyle en ilgili skill'leri bul (LLM yok).
  - load(name): TAM SKILL.md içeriğini sadece gerektiğinde yükle (tembel).
  - save(name, ...): yeni skill yaz (kendini geliştirme) — ad/format doğrulanır.

Token-dostu: tüm skill'lerin tam metni prompt'a girmez, sadece index girer,
ilgili skill talep üzerine yüklenir. Sadece stdlib.
"""
import re
from pathlib import Path

from config import CONFIG


def _dir() -> Path:
    d = CONFIG.base_dir / "skills"
    return d


def _parse(md: str) -> dict:
    """SKILL.md'yi ayrıştır: --- frontmatter --- + gövde. key: value satırları."""
    meta, body = {}, md
    m = re.match(r"^\s*---\s*\n(.*?)\n---\s*\n?(.*)$", md, re.DOTALL)
    if m:
        for line in m.group(1).splitlines():
            if ":" in line:
                k, v = line.split(":", 1)
                meta[k.strip().lower()] = v.strip()
        body = m.group(2)
    meta["body"] = body.strip()
    return meta


def _skills() -> list:
    """Diskteki tüm skill'leri (meta + yol) döndür."""
    out = []
    d = _dir()
    if not d.exists():
        return out
    for sk in sorted(d.glob("*/SKILL.md")):
        try:
            meta = _parse(sk.read_text(encoding="utf-8"))
        except Exception:
            continue
        meta.setdefault("name", sk.parent.name)
        meta["_path"] = sk
        out.append(meta)
    return out


def index() -> str:
    """Prompt'a girecek KISA skill listesi (ad + açıklama). Yoksa ''."""
    sk = _skills()
    if not sk:
        return ""
    lines = ["## YETENEKLER (skill) — ilgili olanı `load_skill(ad)` ile aç"]
    for m in sk:
        lines.append(f"- {m['name']}: {(m.get('description') or '')[:90]}")
    return "\n".join(lines)


def _ngrams(s: str, n: int = 3) -> set:
    s = re.sub(r"\s+", " ", (s or "").lower())
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))} if len(s) >= n else {s}


def match(user_msg: str, k: int = 2) -> list:
    """Kullanıcı mesajına en ilgili k skill ADINI döndür (n-gram + etiket örtüşmesi)."""
    sk = _skills()
    if not sk or not (user_msg or "").strip():
        return []
    q = _ngrams(user_msg)
    qw = {w for w in re.findall(r"\w{3,}", user_msg.lower())}
    scored = []
    for m in sk:
        hay = " ".join([m.get("name", ""), m.get("description", ""), m.get("tags", "")])
        ng = _ngrams(hay)
        overlap = len(q & ng) / (len(q) + 1)
        kw = len(qw & {w for w in re.findall(r"\w{3,}", hay.lower())})
        # En az 1 anlamlı kelime örtüşmesi ZORUNLU (n-gram gürültüsü tek başına yetmez)
        if kw >= 1:
            scored.append((kw + overlap, m["name"]))
    scored.sort(reverse=True)
    return [name for _, name in scored[:k]]


def load(name: str) -> str:
    """Skill'in TAM içeriğini döndür (tembel). Yoksa ''."""
    name = re.sub(r"[^\w-]", "", (name or "").strip())
    if not name:
        return ""
    p = _dir() / name / "SKILL.md"
    if not p.exists():
        return ""
    try:
        meta = _parse(p.read_text(encoding="utf-8"))
        return meta.get("body", "")
    except Exception:
        return ""


def save(name: str, description: str, body: str, tags: str = "") -> tuple:
    """Yeni skill yaz (kendini geliştirme). (ok, mesaj). Ad/format doğrulanır."""
    name = re.sub(r"[^\w-]", "", (name or "").strip())
    if not name or len(name) < 2:
        return False, "geçersiz ad"
    if not (body or "").strip():
        return False, "boş gövde"
    p = _dir() / name
    try:
        p.mkdir(parents=True, exist_ok=True)
        md = (f"---\nname: {name}\ndescription: {description[:200]}\n"
              f"tags: {tags[:120]}\n---\n\n{body.strip()}\n")
        (p / "SKILL.md").write_text(md, encoding="utf-8")
        return True, f"skill kaydedildi: skills/{name}/SKILL.md"
    except Exception as e:
        return False, f"yazma hatası: {e}"
