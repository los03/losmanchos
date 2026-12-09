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


_TRIVIAL = ("echo ", "true", ":", "pwd", "ls")


def is_junk(meta: dict) -> bool:
    """Otomatik öğrenilen (oto-*) ama içi değersiz skill: komutların hepsi echo/true/pwd/ls gibi
    ya da açıklama anlamsız kısa. Test/deneme artığı bunlar prompt'a sızmasın."""
    if not str(meta.get("name", "")).startswith("oto-"):
        return False
    if len((meta.get("description") or "").strip()) < 8:
        return True
    cmds = re.findall(r"(?m)^\s*\d+\.\s+(.+)$", meta.get("body") or "")
    return bool(cmds) and all(c.strip().startswith(_TRIVIAL) for c in cmds)


def _usable() -> list:
    return [m for m in _skills() if not is_junk(m)]


def index(user_msg: str = "", k: int = 3) -> str:
    """Prompt'a girecek KISA skill listesi. Yoksa ''.
    user_msg verilirse yalniz mesajla EN ILGILI k skill'in aciklamasi gosterilir, digerleri
    sadece adla listelenir (token tasarrufu); verilmezse VEYA eslesme yoksa hepsi ad + aciklama."""
    sk = _usable()
    if not sk:
        return ""
    detay = None
    if (user_msg or "").strip():
        try:
            detay = set(match(user_msg, k=k))
        except Exception:
            detay = None
        if not detay:        # eslesme yok/hata: aciklamalari gizleme, eski tam indeks (kesif korunur)
            detay = None
    lines = ["## YETENEKLER (skill) — ilgili olanı `load_skill(ad)` ile aç"]
    for m in sk:
        if detay is None or m["name"] in detay:
            lines.append(f"- {m['name']}: {(m.get('description') or '')[:90]}")
        else:
            lines.append(f"- {m['name']}")
    return "\n".join(lines)


def _ngrams(s: str, n: int = 3) -> set:
    s = re.sub(r"\s+", " ", (s or "").lower())
    return {s[i:i + n] for i in range(max(0, len(s) - n + 1))} if len(s) >= n else {s}


def _tr_lower(s: str) -> str:
    """Türkçe-uyumlu küçük harf (İ->i, I->ı); python lower() 'İ'yi bozar."""
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def _stems(s: str) -> set:
    """Türkçe ekli kelimeleri kaba kökle eşle: 6+ harfli kelimede ilk 5 harf ('dosyaları'->'dosya',
    'zafiyetlerini'->'zafiy'). Skill etiketi ve kullanıcı mesajı aynı kuraldan geçer."""
    return {w if len(w) < 6 else w[:5] for w in re.findall(r"\w{3,}", _tr_lower(s))}


def _hits(query_words: list, hay: str) -> int:
    """Sorgu kelimelerinden kaçı skill metniyle eşleşiyor: tam kelime, kök (ilk 5 harf) ya da
    'renklerini' ~ 'renk' gibi kısa kökün ek almış hâli (kök >=4 harf)."""
    words = set(re.findall(r"\w{3,}", _tr_lower(hay)))
    stems = _stems(hay)
    n = 0
    for w in query_words:
        if w in words or (w if len(w) < 6 else w[:5]) in stems or any(len(h) >= 4 and w.startswith(h) for h in words):
            n += 1
    return n


def match(user_msg: str, k: int = 2) -> list:
    """Kullanıcı mesajına en ilgili k skill ADINI döndür (n-gram + etiket örtüşmesi)."""
    sk = _usable()
    if not sk or not (user_msg or "").strip():
        return []
    q = _ngrams(user_msg)
    qw = re.findall(r"\w{3,}", _tr_lower(user_msg))
    scored = []
    for m in sk:
        hay = " ".join([m.get("name", ""), m.get("description", ""), m.get("tags", "")])
        ng = _ngrams(hay)
        overlap = len(q & ng) / (len(q) + 1)
        kw = _hits(qw, hay)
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


# ── H7: skill_manage (create / patch / delete; agentskills.io uyumlu frontmatter) ──
_NAME_RX = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
NAME_MAX, DESC_MAX = 64, 1024


def valid_name(name: str) -> str | None:
    """agentskills.io ad kuralı: küçük harf/rakam/tek tire, <=64. None = geçerli, aksi halde neden."""
    if not isinstance(name, str) or not name:
        return "ad boş"
    if len(name) > NAME_MAX:
        return f"ad {NAME_MAX} karakteri aşıyor"
    if not _NAME_RX.match(name):
        return "ad yalnız küçük harf/rakam/tire olmalı (başta/sonda/çift tire yok, boşluk ve / yok)"
    return None


def _scan(text: str) -> str | None:
    """Skill gövdesi prompt'a girer: gizli anahtar / talimat enjeksiyonu reddedilir."""
    from agent.curated_memory import SECRET_RX, INJECT_RX
    if SECRET_RX.search(text or ""):
        return "gizli anahtar benzeri içerik skill'e yazılamaz"
    if INJECT_RX.search(text or ""):
        return "talimat-enjeksiyonu / kontrol etiketi içeren içerik skill'e yazılamaz"
    return None


def _skill_file(name: str) -> Path | None:
    """Skill dosyasının yolu; geçersiz ad ya da skills/ dışına kaçan yol -> None."""
    if valid_name(name):
        return None
    base = _dir().resolve()
    p = (base / name / "SKILL.md").resolve()
    return p if base in p.parents else None


def _validate_md(md: str, name: str) -> str | None:
    """Yazılacak SKILL.md geçerli mi: frontmatter name==dizin, description dolu, gövde dolu."""
    if not re.match(r"^\s*---\s*\n.*?\n---\s*\n?", md, re.DOTALL):
        return "frontmatter (--- ... ---) yok"
    meta = _parse(md)
    if meta.get("name") != name:
        return f"frontmatter name '{meta.get('name')}' dizin adıyla ('{name}') aynı olmalı"
    desc = (meta.get("description") or "").strip()
    if not desc:
        return "description boş"
    if len(desc) > DESC_MAX:
        return f"description {DESC_MAX} karakteri aşıyor"
    if not meta.get("body"):
        return "gövde boş"
    return None


def create(name: str, description: str, body: str, tags: str = "") -> tuple:
    """Yeni skill (VAR OLANI EZMEZ). (ok, mesaj)."""
    p = _skill_file(name)
    if p is None:
        return False, f"geçersiz ad: {valid_name(name) or 'yol skills/ dışına çıkıyor'}"
    if p.exists():
        return False, f"skill zaten var: {name} (değiştirmek için patch)"
    desc = " ".join((description or "").split())
    tag = " ".join((tags or "").split())[:120]
    md = f"---\nname: {name}\ndescription: {desc}\ntags: {tag}\n---\n\n{(body or '').strip()}\n"
    err = _validate_md(md, name) or _scan(md)
    if err:
        return False, err
    try:
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(md, encoding="utf-8")
    except OSError as e:
        return False, f"yazma hatası: {e}"
    return True, f"skill oluşturuldu: skills/{name}/SKILL.md"


def patch(name: str, old: str, new: str) -> tuple:
    """Var olan skill'de TEK bir metin parçasını değiştir (old tam 1 kez geçmeli).
    Sonuç geçersizse (frontmatter bozulur, name değişir) HİÇBİR ŞEY yazılmaz."""
    p = _skill_file(name)
    if p is None or not p.exists():
        return False, f"skill yok: {name}"
    if not old:
        return False, "old boş"
    try:
        md = p.read_text(encoding="utf-8")
    except OSError as e:
        return False, f"okuma hatası: {e}"
    n = md.count(old)
    if n != 1:
        return False, ("old bulunamadı" if n == 0 else f"old {n} yerde geçiyor; benzersiz yap")
    out = md.replace(old, new or "", 1)
    err = _validate_md(out, name) or _scan(new or "")
    if err:
        return False, err
    try:
        p.write_text(out, encoding="utf-8")
    except OSError as e:
        return False, f"yazma hatası: {e}"
    return True, f"skill yamalandı: {name}"


def delete(name: str) -> tuple:
    """Skill'i sil. Dizinde SKILL.md dışında dosya varsa REDDEDER (toplu silme yok; git ile geri alınır)."""
    p = _skill_file(name)
    if p is None or not p.exists():
        return False, f"skill yok: {name}"
    others = [x.name for x in p.parent.iterdir() if x.name != "SKILL.md"]
    if others:
        return False, f"dizinde başka dosyalar var ({', '.join(others[:3])}); elle sil"
    try:
        p.unlink()
        p.parent.rmdir()
    except OSError as e:
        return False, f"silme hatası: {e}"
    return True, f"skill silindi: {name} (geri almak için git checkout)"


README_DESC_MAX = 90  # indeks satırı üst sınırı (etiketler yalnız SKILL.md'de)


# ── skills/README.md indeksi (popüler skill repolarındaki gibi, tekrarlanabilir) ──
def readme() -> str:
    """skills/README.md içeriği: başlık + her skill için ad/açıklama/etiket satırı.
    agentskills.io/Anthropic 'Agent Skills' biçimine uygun; _usable() (oto-çöp hariç)."""
    sk = _usable()
    out = [
        "# Skills", "",
        "Tembel yüklenen yetenekler. Her biri `skills/<ad>/SKILL.md`: YAML frontmatter",
        "(`name`, `description`, `tags`) + talimat gövdesi. [Agent Skills] biçimiyle uyumlu",
        "(ad: küçük harf/tire, ≤64; description ≤1024). Ajan ilgili skill'i `load_skill(ad)`",
        "ile talep üzerine yükler — hepsi aynı anda prompt'a girmez.", "",
        f"Toplam: **{len(sk)}** skill. Bu dosya üretilir: `python -m agent.skillbook readme`.", "",
        "| Skill | Ne işe yarar |", "|---|---|",
    ]
    for m in sk:
        name = m.get("name", "")
        desc = (m.get("description") or "").replace("|", "\\|")
        if len(desc) > README_DESC_MAX:  # token tasarrufu: tam metin SKILL.md'de
            desc = desc[:README_DESC_MAX - 1].rstrip() + "…"
        out.append(f"| [`{name}`](./{name}/SKILL.md) | {desc} |")
    out += ["", "[Agent Skills]: https://docs.claude.com/en/docs/agents-and-tools/agent-skills"]
    return "\n".join(out) + "\n"


def write_readme() -> Path:
    """skills/README.md'yi diske yaz; yolu döndür."""
    p = _dir() / "README.md"
    p.write_text(readme(), encoding="utf-8")
    return p


if __name__ == "__main__":  # pragma: no cover
    import sys
    if len(sys.argv) > 1 and sys.argv[1] == "readme":
        print("yazıldı:", write_readme())
    elif len(sys.argv) > 2 and sys.argv[1] == "match":   # dizini okumadan: görevden ≤2 skill adı
        print("\n".join(match(" ".join(sys.argv[2:]))) or "(eşleşen skill yok)")
    else:
        print(index() or "(skill yok)")
