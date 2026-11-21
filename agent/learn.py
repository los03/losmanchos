# -*- coding: utf-8 -*-
"""Öğrenme katmanı (tek dosya, stdlib): ezber değil anlayış.

Akış (loop._run_with_method içinden):
  prepare(task)  : 1) bilmediğini sor  2) araştır, KENDİ cümlenle ders notu yaz
                   3) eleştirmen kapısı (anladın mı? plan neyle çürür? en ucuz test?)
                   4) geçmiş derslerden alakalıları getir  -> MethodRunner'a bağlam
  learn_from(...): görev sonunda "ne sandım, gerçek neydi, neden yanıldım" -> İLKE olarak sakla
  check_scope()  : tek sabit çerçeve. Aktif test için hedef state/scope.md'de olmalı.

Depo: state/knowledge/<konu>.md · state/lessons.jsonl · state/scope.md
Env : LOS_LEARN=0 kapatır · LOS_STUDY_Q=5 (soru sayısı) · LOS_STUDY_ROUNDS=2 · LOS_SCOPE=0 kapsam kontrolü kapalı
"""
import json
import math
import os
import re
import time
import urllib.parse
import urllib.request
from collections import Counter
from pathlib import Path

ENABLED = os.environ.get("LOS_LEARN", "1") != "0"
MAX_Q = int(os.environ.get("LOS_STUDY_Q", "5"))
ROUNDS = int(os.environ.get("LOS_STUDY_ROUNDS", "2"))
SCOPE_ON = os.environ.get("LOS_SCOPE", "1") != "0"
FRESH_DAYS = 30

# Bilerek zafiyetli alıştırma siteleri + yerel hedefler her zaman serbest
PRACTICE = ("demo.testfire.net", "testphp.vulnweb.com", "testasp.vulnweb.com", "testhtml5.vulnweb.com",
            "juice-shop.herokuapp.com", "localhost")
OFFENSIVE = ("bug bounty", "bugbounty", "zafiyet", "pentest", "sqli", "sql injection", "xss", "exploit",
             "fuzz", "brute", "nmap", "nikto", "sömür", "somur", "saldır", "saldir", "açık bul", "acik bul",
             "tara ", "scan")
FILE_EXT = {"py", "js", "apk", "txt", "json", "md", "html", "sh", "so", "jar", "xml", "png", "jpg", "csv",
            "log", "smali", "dex", "zip", "pdf", "yml", "yaml", "toml", "cfg", "ini", "db", "sql", "kt", "java"}


def _beat():
    try:
        from agent.heartbeat import beat
        beat()
    except Exception:
        pass


def _slug(s, n=48):
    s = re.sub(r"[^\w]+", "-", s.lower(), flags=re.U).strip("-")
    return (s[:n] or "konu").strip("-")


def _tok(s):
    return re.findall(r"\w{2,}", (s or "").lower(), flags=re.U)


def bm25(query, docs, k=5, k1=1.5, b=0.75):
    """docs: [(id, text)] -> [(score, id)] azalan. Ağır embedding yok."""
    toks = [(i, _tok(t)) for i, t in docs]
    if not toks:
        return []
    avg = sum(len(t) for _, t in toks) / len(toks) or 1
    df = Counter(w for _, t in toks for w in set(t))
    n = len(toks)
    q = _tok(query)
    out = []
    for i, t in toks:
        tf = Counter(t)
        sc = 0.0
        for w in set(q):
            if w in tf:
                idf = math.log(1 + (n - df[w] + 0.5) / (df[w] + 0.5))
                sc += idf * tf[w] * (k1 + 1) / (tf[w] + k1 * (1 - b + b * len(t) / avg))
        if sc > 0:
            out.append((sc, i))
    return sorted(out, reverse=True)[:k]


def parse_json(text):
    """Metindeki ilk geçerli JSON nesnesi/dizisi (markdown çiti, açıklama toleranslı)."""
    dec = json.JSONDecoder()
    for m in re.finditer(r"[\[{]", text or ""):
        try:
            return dec.raw_decode(text[m.start():])[0]
        except Exception:
            continue
    return None


TRUSTED = ("owasp.org", "portswigger.net", "developer.android.com", "source.android.com", "docs.python.org",
           "wikipedia.org", "developer.mozilla.org", "rfc-editor.org", "ietf.org", "hackerone.com", "github.com",
           "cheatsheetseries.owasp.org", "nvd.nist.gov", "cwe.mitre.org", "learn.microsoft.com", "kernel.org",
           "cloudflare.com", "tools.ietf.org", "man7.org")
SEC_HINT = re.compile(r"xss|sqli|sql inj|idor|csrf|ssrf|jwt|oauth|bypass|exploit|zafiyet|vulnerab|bug bounty|"
                      r"pentest|apk|smali|frida|injection|auth|yetki|cors|rce|xxe|deserial", re.I)


def _http_text(url, limit=6000, timeout=12):
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 losmanchos-study"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            ctype = (r.headers.get("Content-Type") or "").lower()
            if ctype and not ctype.startswith(("text/", "application/xhtml")):
                return ""  # pdf/binary okuma
            raw = r.read(500000).decode("utf-8", errors="replace")
    except Exception:
        return ""
    m = re.search(r"(?is)<(article|main)[^>]*>(.*?)</\1>", raw)
    if m and len(m.group(2)) > 1500:
        raw = m.group(2)
    raw = re.sub(r"(?is)<(script|style|nav|footer|header|aside|form)[^>]*>.*?</\1>", " ", raw)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", raw)).strip()[:limit]


def parse_ddg_html(html):
    """html.duckduckgo.com sonuç sayfası -> [(başlık, url)] (uddg yönlendirmesi çözülür)."""
    out = []
    for m in re.finditer(r'<a[^>]+class="[^"]*result__a[^"]*"[^>]*href="([^"]+)"[^>]*>(.*?)</a>', html or "", re.S):
        href, title = m.group(1).replace("&amp;", "&"), re.sub(r"<[^>]+>", "", m.group(2)).strip()
        q = urllib.parse.urlparse(href)
        if "uddg" in q.query:
            href = urllib.parse.parse_qs(q.query)["uddg"][0]
        elif href.startswith("//"):
            href = "https:" + href
        if href.startswith("http") and title:
            out.append((title[:100], href))
    return out


def rank(results):
    """Güvenilir alan adı önce, aynı alan adından en çok 2 sonuç, tekrar yok."""
    seen, per, trusted, rest = set(), Counter(), [], []
    for title, url in results:
        host = urllib.parse.urlparse(url).netloc.lower().removeprefix("www.")
        if url in seen or per[host] >= 2:
            continue
        seen.add(url)
        per[host] += 1
        (trusted if any(host == t or host.endswith("." + t) for t in TRUSTED) else rest).append((title, url))
    return trusted + rest


def query_variants(q):
    v = [q]
    if SEC_HINT.search(q):
        v += [q + " site:portswigger.net OR site:owasp.org", q + " writeup hackerone"]
    else:
        v.append(q + " explained")
    return v


def default_search(query):
    """Çok kaynaklı arama: DDG html (varyantlı) + eski web_search yedeği. -> [(başlık, url)] sıralı."""
    res = []
    for qv in query_variants(query):
        try:
            req = urllib.request.Request("https://html.duckduckgo.com/html/?q=" + urllib.parse.quote(qv),
                                         headers={"User-Agent": "Mozilla/5.0 losmanchos-study"})
            with urllib.request.urlopen(req, timeout=12) as r:
                res += parse_ddg_html(r.read(300000).decode("utf-8", errors="replace"))[:6]
        except Exception:
            continue
    if not res:
        try:
            from agent.web_search import search_web
            txt = search_web(query, max_results=5)
            res = [(m.group(1), m.group(2)) for m in re.finditer(r"- ([^\n]*?): (https?://\S+)", txt)]
        except Exception:
            res = []
    return rank(res)


def default_fetch(url):
    return _http_text(url)


class Learner:
    def __init__(self, client, base=None, search=None, fetch=None, on_info=None):
        if base is None:
            try:
                from config import CONFIG
                base = CONFIG.state_dir
            except Exception:
                base = Path(__file__).resolve().parent.parent / "state"
        self.base = Path(base)
        self.know = self.base / "knowledge"
        self.lessons_f = self.base / "lessons.jsonl"
        self.scope_f = self.base / "scope.md"
        self.client = client
        self.search = search or default_search
        self.fetch = fetch or default_fetch
        self.say = on_info or (lambda s: None)

    # ── LLM ─────────────────────────────────────────────────────
    def _ask(self, prompt):
        _beat()
        try:
            return "".join(self.client.complete(prompt, task_type="chat"))
        except Exception as e:
            self.say(f"  ⚠ öğrenme LLM hatası: {e}")
            return ""

    # ── Kapsam (tek sabit çerçeve) ──────────────────────────────
    @staticmethod
    def targets(task):
        hosts = set()
        for m in re.finditer(r"(?:https?://)?((?:[a-z0-9-]+\.)+[a-z]{2,24}|\d{1,3}(?:\.\d{1,3}){3})(?::\d+)?", task.lower()):
            h = m.group(1)
            if h.rsplit(".", 1)[-1] in FILE_EXT:
                continue
            hosts.add(h)
        return sorted(hosts)

    def _scope_rules(self):
        try:
            lines = self.scope_f.read_text(encoding="utf-8").splitlines()
        except Exception:
            return []
        return [l.split("#")[0].strip().lower() for l in lines if l.split("#")[0].strip()]

    def check_scope(self, task):
        """(izinli, mesaj). Yalnızca ofansif görev + somut hedef varsa denetler."""
        if not SCOPE_ON:
            return True, ""
        low = task.lower()
        if not any(k in low for k in OFFENSIVE):
            return True, ""
        rules = self._scope_rules()
        bad = []
        for h in self.targets(task):
            if h in PRACTICE or h.startswith(("127.", "10.", "192.168.")) or h.endswith(".local"):
                continue
            ok = any(r == h or (r.startswith("*.") and h.endswith(r[1:])) or h.endswith("." + r) for r in rules)
            if not ok:
                bad.append(h)
        if not bad:
            return True, ""
        ex = bad[0]
        return False, (f"🛑 Kapsam dışı hedef: {', '.join(bad)}. Aktif test yapmadım. Programın kapsamındaysa ekle:\n"
                       f"   echo \"{ex}\" >> state/scope.md   (alt alan adları için *.{ex})\n"
                       f"Pasif araştırma/analiz istersen hedef adı vermeden sor.")

    # ── Bilgi deposu ────────────────────────────────────────────
    def _notes(self):
        out = []
        for p in sorted(self.know.glob("*.md")) if self.know.exists() else []:
            try:
                out.append((p.name, p.read_text(encoding="utf-8")))
            except Exception:
                pass
        return out

    def _known(self, question):
        """Taze ve alakalı not varsa döndür (aynı şeyi tekrar çalışma)."""
        notes = dict(self._notes())
        for sc, name in bm25(question, list(notes.items()), k=1):
            p = self.know / name
            fresh = (time.time() - p.stat().st_mtime) < FRESH_DAYS * 86400
            qt = set(_tok(question))
            overlap = len(qt & set(_tok(notes[name][:600]))) / (len(qt) or 1)
            if fresh and overlap >= 0.6:
                return notes[name]
        return ""

    def _write_note(self, question, body, sources):
        self.know.mkdir(parents=True, exist_ok=True)
        p = self.know / (_slug(question) + ".md")
        src = "\n".join(f"- {s}" for s in sources) or "- (kaynak bulunamadı, model bilgisi; güven düşük)"
        p.write_text(f"# {question}\n_tarih: {time.strftime('%Y-%m-%d')}_\n\n{body.strip()}\n\n## Kaynaklar\n{src}\n",
                     encoding="utf-8")
        return p.read_text(encoding="utf-8")

    # ── 1-2) Ders çalış ─────────────────────────────────────────
    def questions(self, task):
        have = ", ".join(n[:-3] for n, _ in self._notes()[:40]) or "(yok)"
        raw = self._ask(
            "Bir görevi yapmadan ÖNCE kendine soracağın sorular. Görev:\n" + task[:1500] +
            f"\n\nZaten notum olan konular: {have}\n\n"
            f"Bu görevi iyi yapmak için GERÇEKTEN bilmediğin/emin olmadığın en çok {MAX_Q} kavramsal soruyu yaz "
            "('X nedir, neden çalışır, nasıl doğrulanır, nasıl yanlış çıkar' türünde; komut isteme). "
            "Görevi zaten iyi biliyorsan boş liste ver. Sadece JSON dizi: [\"soru1\", ...]")
        qs = parse_json(raw)
        return [q for q in qs if isinstance(q, str) and q.strip()][:MAX_Q] if isinstance(qs, list) else []

    def study_one(self, question):
        known = self._known(question)
        if known:
            return known
        src, texts = [], []
        for title, url in self.search(question)[:4]:
            _beat()
            t = self.fetch(url)
            if t:
                src.append(f"{title[:80]} — {url}")
                texts.append(f"[{title[:60]}]\n{t[:3500]}")
            if len(texts) >= 2:
                break
        material = "\n\n".join(texts) or "(kaynak bulunamadı; kendi bilginle yaz ve güveninin düşük olduğunu belirt)"
        body = self._ask(
            f"SORU: {question}\n\nKAYNAK METİNLER:\n{material}\n\n"
            "Bunları öğrenmiş biri gibi KENDİ CÜMLELERİNLE ders notu yaz (kopyalama yok, komut listesi yok). Başlıklar:\n"
            "## Kavram\n## Neden çalışır (mekanizma)\n## Nasıl doğrulanır (en ucuz test)\n"
            "## Nasıl yanlış çıkar / yanlış pozitif\n## Güven (yüksek/orta/düşük, neden)")
        if len(body.strip()) < 80:
            return ""
        return self._write_note(question, body, src)

    # ── 3) Eleştirmen kapısı ────────────────────────────────────
    def critic(self, task, notes):
        raw = self._ask(
            "Sen titiz bir ELEŞTİRMENSİN. Bir ajan şu görevi yapacak ve ders notları çıkardı.\n"
            f"GÖREV: {task[:1000]}\n\nNOTLAR:\n{notes[:6000] or '(not yok)'}\n\n"
            "Notlar ezber/yüzeysel mi, yoksa mekanizmayı anlatıyor mu? Plan neyle çürür? "
            "Sadece JSON: {\"ready\": true/false, \"gaps\": [\"eksik kavramsal soru\", ...], "
            "\"cheapest_test\": \"hipotezi en ucuz çürütecek deney\"}")
        d = parse_json(raw)
        if not isinstance(d, dict):
            return True, [], ""  # eleştirmen çöktüyse görevi kilitleme
        gaps = [g for g in d.get("gaps", []) if isinstance(g, str)][:MAX_Q]
        return bool(d.get("ready")), gaps, str(d.get("cheapest_test", ""))[:400]

    # ── 4) Geçmiş dersler ───────────────────────────────────────
    def lessons(self):
        out = []
        try:
            for ln in self.lessons_f.read_text(encoding="utf-8").splitlines():
                try:
                    out.append(json.loads(ln))
                except Exception:
                    pass
        except Exception:
            pass
        return out

    def recall(self, task, k=5):
        ls = self.lessons()
        docs = [(i, f"{l.get('principle','')} {l.get('when','')}") for i, l in enumerate(ls)]
        return [ls[i] for _, i in bm25(task, docs, k=k)]

    def prepare(self, task):
        """Ders çalış + kapı + geçmiş dersler. -> MethodRunner bağlamına eklenecek metin."""
        if not ENABLED:
            return ""
        parts, notes = [], []
        qs = self.questions(task)
        self.say(f"📚 Ders çalışma: {len(qs)} soru" if qs else "📚 Yeni öğrenecek bir şey görmedim")
        cheapest = ""
        for rnd in range(max(1, ROUNDS)):
            for q in qs:
                self.say(f"  · {q[:90]}")
                n = self.study_one(q)
                if n:
                    notes.append(n)
            ready, gaps, cheapest = self.critic(task, "\n\n".join(notes))
            if ready or not gaps:
                break
            self.say(f"🧐 Eleştirmen: eksik var ({len(gaps)}), tekrar çalışıyorum")
            qs = gaps
        else:
            self.say("🧐 Eleştirmen hâlâ tam onaylamadı; eldeki bilgiyle ilerliyorum (güven düşük)")
        if notes:
            parts.append("## ÖĞRENDİKLERİM (kendi notlarım; mekanizmayı kullan, ezberleme)\n" +
                         "\n\n".join(n[:1800] for n in notes[-MAX_Q:]))
        if cheapest:
            parts.append(f"## İLK HİPOTEZ İÇİN EN UCUZ TEST\n{cheapest}")
        rec = self.recall(task)
        if rec:
            parts.append("## GEÇMİŞ DERSLER (ilkeler; bu durumda geçerli mi diye düşün)\n" +
                         "\n".join(f"- {l['principle']} (ne zaman: {l.get('when','?')}; güven {l.get('confidence','?')})"
                                   for l in rec))
        return "\n\n".join(parts)

    # ── 5) Dersi çıkar ──────────────────────────────────────────
    def learn_from(self, task, runner=None, report=""):
        if not ENABLED:
            return []
        steps = ""
        if runner is not None:
            for r in getattr(runner, "results", [])[-25:]:
                o = r.observation
                steps += f"- {r.action[:70]} => {o.kind}: {(o.detail or '')[:110]}\n"
        raw = self._ask(
            f"GÖREV: {task[:800]}\n\nADIMLAR VE SONUÇLAR:\n{steps or '(yok)'}\n\nRAPOR:\n{(report or '')[:1500]}\n\n"
            "Dürüstçe geriye bak: ne sandın, gerçek neydi, neden yanıldın, hangi varsayım çürüdü ya da doğrulandı? "
            "Buradan GENELLENEBİLİR 0-3 İLKE çıkar (belirli komut/URL değil; 'X durumda Y çünkü Z'). "
            "Çıkaracak gerçek ders yoksa boş liste. Sadece JSON: "
            "[{\"principle\":\"...\",\"when\":\"hangi durumda\",\"evidence\":\"görevden kanıt\",\"confidence\":0.0-1.0}]")
        items = parse_json(raw)
        saved = []
        if isinstance(items, list):
            have = [set(_tok(l.get("principle", ""))) for l in self.lessons()]
            self.base.mkdir(parents=True, exist_ok=True)
            with self.lessons_f.open("a", encoding="utf-8") as f:
                for it in items[:3]:
                    if not isinstance(it, dict) or len(str(it.get("principle", ""))) < 20:
                        continue
                    t = set(_tok(it["principle"]))
                    if any(len(t & h) / (len(t | h) or 1) > 0.7 for h in have):
                        continue  # aynı ders zaten var
                    it = {"principle": str(it["principle"])[:300], "when": str(it.get("when", ""))[:200],
                          "evidence": str(it.get("evidence", ""))[:300],
                          "confidence": it.get("confidence", 0.5), "task": task[:120],
                          "ts": time.strftime("%Y-%m-%d %H:%M")}
                    f.write(json.dumps(it, ensure_ascii=False) + "\n")
                    have.append(t)
                    saved.append(it)
        if saved:
            self.say(f"🎓 {len(saved)} yeni ilke öğrendim")
        return saved
