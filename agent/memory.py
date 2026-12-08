import json
import re
import time
import logging

from config import CONFIG

log = logging.getLogger("los.memory")


def _load(path, default):
    if not path.exists():
        return default
    try:
        return json.loads(path.read_text())
    except Exception:
        return default


def _save(path, data):
    try:
        path.write_text(json.dumps(data, ensure_ascii=False, indent=2))
    except Exception as e:
        log.warning(f"Memory yazma: {e}")


# "X çalışmaz / erişilemez" gibi OLUMSUZ inanç imleri (tr+en). Doğrulanmış bir ders
# bile olsa, aynı konuda GERÇEK olumlu gözlem gelince geri alınabilsin diye kullanılır.
_NEG_MARKERS = (
    "çalışmıyor", "calismiyor", "çalışmaz", "calismaz", "olmuyor", "olmaz",
    "yapamıyor", "yapamiyor", "yapılamıyor", "yapilamiyor", "başarısız", "basarisiz",
    "erişilemiyor", "erisilemiyor", "erişilmiyor", "desteklenmiyor", "imkansız", "imkansiz",
    "reddedildi", "engellendi", "bozuk", "çöküyor", "cokuyor",
    "fail", "failed", "fails", "error", "broken", "unreachable", "cannot", "can't",
    "timeout", "never works", "does not work", "doesn't work",
)


def _is_negative(text: str) -> bool:
    t = (text or "").lower()
    return any(m in t for m in _NEG_MARKERS)


class Memory:
    def __init__(self):
        self.data = _load(CONFIG.memory_file, {
            "semantic": [], "episodic": [], "procedural": [],
            "errors": [], "templates": [],
        })
        for k in ("semantic", "episodic", "procedural", "errors", "templates"):
            self.data.setdefault(k, [])

    def add_lesson(self, text: str):
        """Doğrulanmış ders/bulgu: yüksek güven, kalıcı (model spekülasyonu değil)."""
        self.add_fact(text, confidence=1.0, validated=True)

    def add_fact(self, text: str, confidence: float = 0.4, validated: bool = False):
        if not text:
            return
        text = text.strip()
        # Dedup: aynı not tekrar gelirse güveni ARTIR (tekrar gözlem = daha güvenilir)
        for f in self.data["semantic"]:
            if f.get("text") == text:
                f["ts"] = time.time()
                f["hits"] = f.get("hits", 1) + 1
                f["confidence"] = min(float(f.get("confidence", 0.4)) + 0.15, 1.0)
                if validated:
                    f["validated"] = True
                    f["confidence"] = 1.0
                self._flush()
                return
        # YENİ gözlem olumsuz değilse, aynı konuda TAKILI KALMIŞ olumsuz inancı çeliştir
        # ('X hiç çalışmaz' → sonradan çalıştı). Olumlu/doğrulanmış inançlara dokunmaz.
        if not _is_negative(text):
            self.contradict(text)
        self.data["semantic"].append({
            "text": text, "ts": time.time(), "hits": 1,
            "confidence": 1.0 if validated else float(confidence),
            "validated": bool(validated),
        })
        # Tavan 200: aşınca önce DOĞRULANMAMIŞ en eskiyi at (dersler korunur)
        sem = self.data["semantic"]
        if len(sem) > 200:
            unval = [i for i, f in enumerate(sem) if not f.get("validated")]
            drop = len(sem) - 200
            for i in sorted(unval[:drop], reverse=True):
                del sem[i]
            if len(sem) > 200:          # hepsi doğrulanmışsa yine de tavanı uygula
                self.data["semantic"] = sem[-200:]
        self._flush()

    @staticmethod
    def _words(s: str) -> set:
        # :// ve / ayraçlardır -> URL şeması kelimeye yapışmasın (http://x.com -> x.com)
        return {w for w in re.findall(r"[a-zA-Z0-9_.-]{3,}", (s or "").lower())}

    def recall(self, query: str, k: int = 6, require_relevant: bool = False) -> list:
        """Sorguyla (hedef/görev) EN İLGİLİ öğrenilmiş notları döndür.

        Ezberden kaçınmanın yolu: körlemesine 'son 5 not' değil, o anki hedefe
        dair geçmiş bilgiyi öne çıkar. İlgili yoksa en çok işe yarayanlara (hits)
        ve en yenilere düşer — AMA require_relevant=True iken ilgili yoksa BOŞ döner
        (alakasız notu her göreve enjekte edip token/gürültü yaratma).
        """
        facts = self.data.get("semantic", [])
        if not facts:
            return []
        qw = self._words(query)
        scored = []
        for f in facts:
            fw = self._words(f.get("text", ""))
            overlap = len(qw & fw)
            # ilgi puanı: ortak kelime ağırlıklı + biraz 'işe yaradı' (hits) + tazelik
            # ilgi + GÜVEN (doğrulanmış ders öne çıkar) + işe yararlık
            score = (overlap * 3
                     + float(f.get("confidence", 0.4)) * 2
                     + min(f.get("hits", 1), 5) * 0.3)
            # ilgi EŞİĞİ yalnız ortak-kelimeye bakar (güven tek başına 'ilgili' yapmasın)
            scored.append((score, f.get("ts", 0), f.get("text", ""), overlap))
        # ilgili = en az 1 ortak kelime; require_relevant iken fallback YOK
        relevant = [t for t in scored if t[3] >= 1]
        if require_relevant and not relevant:
            return []
        pool = relevant or scored
        pool.sort(key=lambda t: (t[0], t[1]), reverse=True)
        seen, out = set(), []
        for _, _, txt, _ov in pool:
            if txt and txt not in seen:
                seen.add(txt)
                out.append(txt)
            if len(out) >= k:
                break
        return out

    def contradict(self, observation: str, amount: float = 0.5) -> int:
        """Çelişen OLUMLU gözlem geldi: aynı konudaki YANLIŞ KALMIŞ olumsuz inancı zayıflat.

        Bellek anketlerinin (ExpeL / 2026) işaret ettiği açık: ajan bir kez 'X hiç
        çalışmaz' diye not alırsa, DOĞRULANMIŞ ders olarak güven=1.0'da sonsuza dek
        takılır; recall onu hep öne çıkarır, prune hiç atmaz — gerçek değişse bile asla
        yeniden denenmez. Burada inanç yalnız GERÇEK çelişki gözlemiyle geri alınır:
        olumsuz olmayan (olumlu/nötr) bir gözlem aynı konuyu doğrularsa, o olumsuz inancın
        güveni düşer, 'validated' kalkar (artık kalıcı değil, yeniden test edilebilir) ve
        yeterince çelişince (güven≤0.1 veya 3 çelişki) tamamen düşer. Olumlu/doğrulanmış
        inançlara DOKUNMAZ. Zayıflatılan not sayısını döndürür."""
        obs = (observation or "").strip()
        if not obs or _is_negative(obs):
            return 0   # yalnız olumsuz OLMAYAN gözlem çelişki sayılır
        ow = self._words(obs)
        if not ow:
            return 0
        n = 0
        survivors = []
        for f in self.data.get("semantic", []):
            txt = f.get("text", "")
            if _is_negative(txt) and len(ow & self._words(txt)) >= 2:
                f["confidence"] = max(0.0, float(f.get("confidence", 0.4)) - amount)
                f["contradictions"] = int(f.get("contradictions", 0)) + 1
                f["validated"] = False       # artık kalıcı değil — yeniden denenebilir
                f["ts"] = time.time()
                n += 1
                if f["confidence"] <= 0.1 or f["contradictions"] >= 3:
                    continue                 # tamamen düşür (yanlış inanç silindi)
            survivors.append(f)
        if n:
            self.data["semantic"] = survivors
            self._flush()
        return n

    def add_episode(self, task: str, result: str):
        self.data["episodic"].append({
            "task": task[:500], "result": result[:100], "ts": time.time(),
        })
        self.data["episodic"] = self.data["episodic"][-50:]
        self._flush()

    def add_procedure(self, pattern: str, solution: str):
        self.data["procedural"].append({
            "pattern": pattern, "solution": solution, "ts": time.time(),
        })
        self.data["procedural"] = self.data["procedural"][-50:]
        self._flush()

    def add_error(self, err: str, solution: str = "", command: str = ""):
        err = err.strip()
        if not err:
            return
        first_line = err.split("\n")[0][:200]
        for e in self.data["errors"]:
            if e.get("error") == first_line:
                e["occurrences"] = e.get("occurrences", 1) + 1
                if solution:
                    e["solution"] = solution
                if command:
                    e["command"] = command[:200]
                e["last_seen"] = time.time()
                self._flush()
                return
        self.data["errors"].append({
            "error": first_line,
            "solution": solution,
            "command": command[:200] if command else "",
            "occurrences": 1,
            "last_seen": time.time(),
        })
        self.data["errors"] = self.data["errors"][-50:]
        self._flush()

    def learn_error_solution(self, err: str, solution: str):
        """Hata çözüldükten sonra çağır — öğren."""
        if not err or not solution:
            return
        first_line = err.split("\n")[0][:200]
        for e in self.data["errors"]:
            if e.get("error") == first_line:
                e["solution"] = solution
                e["ts_solved"] = time.time()
                self._flush()
                # Prosedürel belleğe de ekle
                self.add_procedure(first_line, solution)
                return

    def lookup_solution(self, err: str) -> str:
        """Gecmiste ayni/benzer hataya bulunan cozumu dondur."""
        if not err:
            return ""

        err_low = err.lower()[:500]
        err_words = set(w for w in err_low.split() if len(w) > 3)

        best = ""
        best_score = 0.0
        for e in self.data["errors"]:
            sol = e.get("solution", "")
            if not sol:
                continue
            past_err = (e.get("error", "") or "").lower()
            past_words = set(w for w in past_err.split() if len(w) > 3)

            # 1) Alt string eslesmesi (en guclu)
            if past_err and past_err in err_low:
                if len(sol) > len(best):
                    best = sol
                continue

            # 2) Kelime bazli Jaccard benzerligi
            if err_words and past_words:
                inter = len(err_words & past_words)
                union = len(err_words | past_words)
                score = inter / union if union else 0.0
                # En az 2 ortak kelime ve %40 benzerlik
                if inter >= 2 and score >= 0.4 and score > best_score:
                    best_score = score
                    best = sol

        return best

    def prune(self, soft_cap: int = 150) -> int:
        """Hafıza hijyeni: doğrulanmış dersleri KORU, düşük değerli notları buda.
        Not sayısı soft_cap'i aşarsa, doğrulanmamışları (güven*hits*tazelik) puanına
        göre sıralayıp en düşükleri atar. Kaç not atıldığını döndürür."""
        import time as _t
        sem = self.data.get("semantic", [])
        if len(sem) <= soft_cap:
            return 0
        now = _t.time()
        validated = [f for f in sem if f.get("validated")]
        rest = [f for f in sem if not f.get("validated")]
        def _score(f):
            age_days = (now - f.get("ts", now)) / 86400.0
            return (float(f.get("confidence", 0.4)) * 2
                    + min(f.get("hits", 1), 5) * 0.5
                    - min(age_days, 30) * 0.05)
        rest.sort(key=_score, reverse=True)
        keep_rest = rest[:max(0, soft_cap - len(validated))]
        new = validated + keep_rest
        dropped = len(sem) - len(new)
        if dropped > 0:
            # ts'ye göre sırayı koru (okunabilirlik)
            new.sort(key=lambda f: f.get("ts", 0))
            self.data["semantic"] = new
            self._flush()
        return dropped

    def summary(self, query: str = "") -> str:
        parts = []
        # query verilirse hedefe İLGİLİ notlar; yoksa son notlar
        if query:
            # alakasızsa semantic blok hiç eklenmez (token/gürültü tasarrufu)
            s = [{"text": t} for t in self.recall(query, k=6, require_relevant=True)]
        else:
            s = self.data["semantic"][-5:]
        if s:
            parts.append("## BİLDİKLERİN" + (" (bu hedefle ilgili)" if query else ""))
            for f in s:
                parts.append(f"- {f['text']}")
        p = self.data["procedural"][-5:]
        if p:
            parts.append("## ÖĞRENDİĞİN ÇÖZÜMLER")
            for f in p:
                parts.append(f"- {f['pattern'][:80]} → {f['solution'][:80]}")
        return "\n".join(parts)

    def _flush(self):
        _save(CONFIG.memory_file, self.data)
