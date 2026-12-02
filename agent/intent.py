"""LLM tabanli niyet siniflandirici. Kalip yok, ezber yok."""

import re
import logging
from typing import Optional

log = logging.getLogger("los.intent")


import json
from pathlib import Path as _Path


_EVOLUTION_PATHS = (
    r'\bagent/[\w/]+\.py\b',
    r'\btools/[\w/]+\.py\b',
    r'\bui/[\w/]+\.py\b',
    r'\bconfig\.py\b',
    r'\blosmanchos\.py\b',
    r'\b(agent|tools|ui)/\w+',
)

# Kendini gelistirme ifadeleri
_EVOLUTION_EXPRESSIONS = (
    r'\bkendini\s*g[eü]ncel+[ey]?[r]?\b',
    r'\bkendini\s*g[eü]li[şs]tir\b',
    r'\bkendini\s*iyile[şs]tir\b',
    r'\bkendini\s*d[eü]zelt\b',
    r'\bevrimle[şs]\b',
    r'\bevrim\s*modu\b',
    r'\bkendi\s*kodunu\b',
    r'\bsenin\s*kodun\b',
    r'\bajan\s*kodunu\b',
    r'\bgerçekten\s+(g[üu]ncelle|yaz|d[eü]zelt|uygula)\b',
    r'\b(kodu|dosyay[ıi]|executor|client)\s+(g[üu]ncelle|d[eü]zelt|yaz)\b',
)

# Kok dizinde var olan .py dosyalari (config.py, losmanchos.py zaten var;
# bunlara self_tools.py, executor.py vb. de eklensin diye dinamik dolduracagiz)
_BARE_PY_NAMES = set()


def _known_agent_py() -> set:
    """base_dir'deki tum .py dosya adlarini dondur (cache)."""
    global _BARE_PY_NAMES
    if _BARE_PY_NAMES:
        return _BARE_PY_NAMES
    try:
        from config import CONFIG
        base = CONFIG.base_dir
        for sub in ("", "agent", "tools", "ui"):
            d = base / sub if sub else base
            if d.is_dir():
                for f in d.glob("*.py"):
                    _BARE_PY_NAMES.add(f.name)
    except Exception:
        pass
    return _BARE_PY_NAMES


_UI_COMMAND_PATTERNS = (
    r'^/upgrade', r'^/preflight', r'^/help', r'^/reset', r'^/model',
    r'^/search', r'^/exit', r'^/quit', r'^/clear',
    r'^/diff', r'^/rollback', r'^/snapshots', r'^/evolve',
)


def _force_ui_command(message: str) -> bool:
    """Slash komutlari UI_COMMAND'a zorla."""
    msg = message.strip().lower()
    for pat in _UI_COMMAND_PATTERNS:
        if re.match(pat, msg):
            return True
    return False


_READ_VERBS = re.compile(
    r"\b(listele\w*|g[öo]ster\w*|say\w*|ka[çc]\s+(tane|adet|sat[ıi]r|dosya)|oku\w*|bak\w*|"
    r"sat[ıi]r\s+say[ıi]s[ıi]\w*|list|show|count|cat|wc|find)\b", re.IGNORECASE)
_CHANGE_VERBS = re.compile(
    r"(de[ğg]i[şs]tir|d[üu]zelt|ekle\b|ekleyin|sil\b|g[üu]ncelle|geli[şs]tir|iyile[şs]tir|"
    r"refakt[öo]r|kald[ıi]r|yeniden\s*yaz|d[üu]zenle|uygula|implement|refactor|\bfix\b|\bedit\b|"
    r"\bchange\b|\bmodify\b|\bremove\b|\bdelete\b|\bpatch\b|optimi[sz]e|"
    r"(dosya\w*|fonksiyon\w*|kod\w*)\s+yaz\b)", re.IGNORECASE)


def _is_readonly_request(message: str) -> bool:
    """Okuma/listeleme/sayma isteği mi (değişiklik fiili YOK)? True ise yol anıldı diye
    kod tabanı EVRİMİ başlatılmaz (Actions bulgusu: 'agent/ ... listele' 10 turluk evrime düşüyordu)."""
    return bool(_READ_VERBS.search(message or "")) and not _CHANGE_VERBS.search(message or "")


def _force_evolution(message: str) -> bool:
    """Mesajda kendi kod tabanina isaret eden yol/dosya/ifade geciyorsa EVOLUTION."""
    # 1) Ifade tetikleyicileri (kendini guncelle, evrimles, vb.)
    for pat in _EVOLUTION_EXPRESSIONS:
        if re.search(pat, message, re.IGNORECASE):
            return True
    # 2) Yol/dosya tetikleyicileri (salt-okunur istek + değişiklik fiili yok -> evrim DEĞİL)
    if _is_readonly_request(message):
        return False
    for pat in _EVOLUTION_PATHS:
        if re.search(pat, message, re.IGNORECASE):
            return True
    # Ciplak dosya adi kontrolu: "executor.py", "self_tools.py" vb.
    known = _known_agent_py()
    for m in re.finditer(r'\b([\w-]+\.py)\b', message):
        if m.group(1) in known:
            return True
    return False


# --- BUG_BOUNTY on kontrolu: kelime bazli zayifligi gidermek icin
# guclu sinyal sozlukleri ve yardimci fonksiyonlar.
# Amac: "bug bounty" ifadesini sadece "bug" veya sadece "bounty" kelimesi
# gectiginde degil; anlamli baglamda yakalamak. Ayrica guvenlik testi /
# zafiyet avi gibi es anlamli ifadeleri de kapsamak.
_BB_STRONG_PHRASES = (
    r'\bbug\s*bounty\b',
    r'\bbugbounty\b',
    r'\bbug\s*hunt(ing)?\b',
    r'\bzafiyet\s*avi\b',
    r'\bzafiyet\s*avc[ıi]l[ıi][ğg][ıi]\b',
    r'\bguvenlik\s*testi\b',
    r'\bguvenlik\s*a[çc][ıi][ğg][ıi]\b',
    r'\bpenetrasyon\s*testi\b',
    r'\bpentest\b',
    r'\bsizma\s*testi\b',
    r'\bexploit\b',
)

# Zayif/tek basina anlamsiz kelimeler: "bug" tek basina cogu zaman
# yazilim hatasindan bahseder, BUG_BOUNTY degildir. Yine de yanindaki
# baglam kelimeleriyle birlikte degerlendirilir.
_BB_WEAK_WORDS = {
    "bug", "bounty", "zafiyet", "guvenlik", "acik", "exploit",
    "sizma", "pentest", "hack", "hacker", "odul",
}

# "bug" kelimesinin BUG_BOUNTY baglaminda sayilmasi icin gereken
# eslikci kelimeler (en az biri bulunmali).
_BB_CONTEXT_WORDS = {
    "bounty", "odul", "program", "platform", "hackerone", "bugcrowd",
    "intigriti", "yeswehack", "av", "avi", "avciligi", "avcılığı",
    "zafiyet", "guvenlik", "test", "testi", "pentest", "exploit",
    "sizma", "sızma", "rapor", "raporla", "bul", "ara", "tara",
}

# BUG_BOUNTY kelime bazli on kontrolu guclendirmek icin ek sinyaller:
# "bug" kelimesinin yalniz basina gectiginde BUG_BOUNTY sayilmamasi icin
# olumsuz/negatif baglam kelimeleri. Bu kelimeler varsa "bug" kelimesi
# hata sorma baglamindadir, bounty avi degildir.
_BB_NEGATIVE_WORDS = {
    "var", "varmi", "yok", "yokmu", "neden", "nasil", "niye", "hata",
    "error", "exception", "crash", "cokuyor", "bozuk", "fix", "duzelt",
    "cozum", "solve", "debug",
}

# "bug" kelimesinin cogul/ekli hallerini de yakalamak icin kaliplar.
# Turkce ek almis "buglar", "buglari", "buglarda" gibi formlari kapsar.
_BB_BUG_FORMS = re.compile(r'\bbug(?:lar|leri|lardan|lerden|a|e|i|u|ı)?\b', re.IGNORECASE)


# Her zaman komut sayılan ilk kelimeler (argümansız bile): çıktı/durum araçları
_ALWAYS_CMD = {
    "ls", "pwd", "whoami", "df", "du", "ps", "top", "free", "uptime", "id",
    "date", "uname", "env", "printenv", "ifconfig", "ip", "netstat", "ss",
    "termux-battery-status", "termux-wifi-connectioninfo", "neofetch",
}
# Komut OLABİLECEK ilk kelimeler — ama argüman/işaret istenir (yanlış pozitif olmasın)
_MAYBE_CMD = {
    "python", "python3", "pip", "pip3", "node", "npm", "git", "pkg", "apt",
    "cat", "head", "tail", "grep", "find", "echo", "mkdir", "rm", "mv", "cp",
    "touch", "chmod", "chown", "curl", "wget", "nmap", "ping", "ssh", "sed",
    "awk", "sort", "uniq", "wc", "tar", "unzip", "zip", "ffuf", "gobuster",
    "sqlmap", "nikto", "whois", "dig", "nslookup", "ps", "kill", "which",
    "nano", "vim", "bash", "sh", "make", "gcc", "java", "go", "ruby", "perl",
}
# Komut işareti: bayrak, yol, pipe/redirect, glob, tırnak, atama, alt kabuk
_CMD_SIGNAL = re.compile(r"(\s-\w|\s--\w|[|><]|\$\(|`|[*]|['\"]|\s~?/|=)")


def _looks_like_shell_command(text: str) -> bool:
    """Metin, LLM'e sorulmadan çalıştırılacak kadar NET bir shell komutu mu?
    Muhafazakar: doğal dil ('cat nedir', 'dosya oluştur') komut sayılmaz."""
    t = (text or "").strip()
    if not t or t.endswith("?") or "\n" in t:
        return False
    # Türkçe doğal dil ipuçları varsa komut değildir
    low = t.lower()
    if any(w in f" {low} " for w in (" nedir ", " mi ", " mı ", " nasıl ", " misin ",
                                      " yap ", " oluştur ", " göster ", " bul ")):
        return False
    parts = t.split()
    first = parts[0]
    if first in _ALWAYS_CMD:
        return True
    if first in _MAYBE_CMD:
        if _CMD_SIGNAL.search(t):
            return True
        # paket/VCS alt komutları da net komuttur: "pip install rich", "git clone ..."
        _sub = {"install", "update", "upgrade", "clone", "pull", "push", "add",
                "remove", "uninstall", "list", "show", "run", "status", "commit",
                "search", "init", "build", "start", "stop", "restart"}
        if len(parts) >= 2 and parts[1] in _sub:
            return True
    return False


def _looks_like_bug_bounty(message: str) -> bool:
    """Kelime bazli on kontrolu guclendirir.

    Eski davranis: mesajda sadece "bug" veya "bounty" gecmesi yeterliydi
    (zayif). Yeni davranis:
      1) Guclu ifadeler (bug bounty, zafiyet avi, pentest, ...) -> kesin.
      2) "bug" kelimesi tek basina ise: yaninda baglam kelimesi ara;
         negatif baglam (hata sorma) varsa BUG_BOUNTY degil.
      3) "bounty" kelimesi tek basina ise: yaninda "bug"/"program" ara.
    Boylece "bug var mi?" gibi TASK/CHAT mesajlari yanlislikla
    BUG_BOUNTY'ye dusmez; "bug bounty programi ara" gibi mesajlar yakalanir.
    """
    if not message:
        return False

    low = message.lower()

    # 1) Guclu ifadeler: dogrudan BUG_BOUNTY sinyali
    for pat in _BB_STRONG_PHRASES:
        if re.search(pat, low, re.IGNORECASE):
            return True

    # Kelime listesi (Turkce karakterleri de kapsayacak sekilde)
    words = re.findall(r"[a-zA-ZçğıöşüÇĞİÖŞÜ0-9]+", low)
    word_set = set(words)

    # "bug" kelimesinin ekli hallerini de tespit et (buglar, buglari vb.)
    has_bug = bool(_BB_BUG_FORMS.search(low))

    # 2) "bug" tek basina: baglam kelimesi ara
    if has_bug:
        # Negatif baglam varsa (hata sorma) BUG_BOUNTY degil
        if word_set & _BB_NEGATIVE_WORDS:
            # Ama yine de guclu baglam kelimesi varsa (bounty/program/ara)
            # negatifi ezebilir. Ornek: "bug var mi bounty programinda ara"
            # gibi karisik mesajlarda guclu sinyal kazanir.
            strong_ctx = {"bounty", "program", "platform", "hackerone",
                          "bugcrowd", "intigriti", "yeswehack", "avciligi",
                          "avcılığı", "pentest", "exploit"}
            if not (word_set & strong_ctx):
                return False
        if word_set & _BB_CONTEXT_WORDS:
            return True
        # "bug" + baglamsiz -> BUG_BOUNTY degil
        return False

    # 3) "bounty" tek basina: yaninda "bug" veya "program" ara
    if "bounty" in word_set:
        if has_bug or "program" in word_set or "odul" in word_set:
            return True
        return False

    return False

_RULES_PATH = _Path(__file__).parent.parent / "state" / "intent_rules.json"
_CATEGORIES = ["CHAT", "TASK", "APPLY_PREVIOUS", "UI_COMMAND", "EVOLUTION", "BUG_BOUNTY"]

_GEN_RULES_PROMPT = """Sen bir niyet siniflandirici tasarlayicisisin.

Su kategoriler var: {cats}

GOREV: Her kategori icin KISA bir tanim yaz + genel bir karar kurali belirle.

ONEMLI KURALLAR:
- "decision" alani BOS OLAMAZ. Mutlaka doldur.
- UI_COMMAND cok DAR bir kategoridir: SADECE ajanin kendi arayuzunu kontrol eden komutlar (sohbeti temizle, cik, durdur, iptal, token durumu, oturum yenile). 
  "Goster", "ac", "tema degistir", "fontu buyut", "resmi goster" gibi istekler UI_COMMAND DEGIL, TASK'tir.
- APPLY_PREVIOUS: SADECE "onceki komutu calistir", "tekrar dene", "aynisini uygula", "yeniden calistir" gibi ACIK ve NET tekrar istekleri. 
  YASAK: "gostermedin" (sikayet), "neden gostermedin" (sikayet), "olmadi" (geri bildirim), "uygulq" (yazim hatasi), "devam" (belirsiz), "tamam" (onay) → bunlar ASLA APPLY_PREVIOUS DEGIL, TASK veya CHAT'a duser.
  TEST: Eger mesaj "onceki komutu calistir" anlamina GELMIYORSA, APPLY_PREVIOUS degildir.
  
- CHAT vs TASK: "hava durumu goster" bir TASK'tir (bilgi/eylem istegi). "Merhaba nasilsin" CHAT'tir. 
  Soru eki ("mi", "mu") veya soru kelimesi ("neden", "nasil", "ne") varsa ve bir konu hakkinda bilgi istiyorsa → CHAT DEGIL, TASK.

- EVOLUTION vs TASK: "kendini gelistir", "kendi kodunu duzelt", "loop.py'yi iyilestir", 
  "ajan kodunu refactor et", "tools/ veya agent/ altinda yeni dosya olustur" → EVOLUTION.
- "kodlarini incele", "kendini analiz et", "ne iyilestirebilirim", "kod incelemesi" → EVOLUTION.
- "GitHub'dan kutuphane ara", "depo indir", "arac ekle", "kutuphane kur" → TASK (arac edinme, kod degisikligi degil).
- "tools/ dizinine ekle", "fetch_repo", "github_search" → TASK.
- "kodlarini incele", "kendini analiz et", "ne iyilestirebilirim", "kod incelemesi" → EVOLUTION.
  Normal "bir dosya olustur" TASK olabilir AMA "ajanin kendi kod tabaninda dosya olustur/degistir" → EVOLUTION.
- TASK: yeni bir is/eylem/ayar/gorsel/dosya/ag istegi. Cogunlukla buraya duser.
  X ac, X calistir, X oynat, X baslat, X goster -> TASK (eylem istegi).
  Sadece merhaba, nasilsin gibi selamlasma -> CHAT. 'Kendini tanit', 'kimsin', 'neler yapabilirsin', 'merhaba de kendini tanit' -> CHAT.

- BUG_BOUNTY: Kullanici bir bug bounty / zafiyet avi / guvenlik testi gorevi istiyorsa:
  "bug bounty programi ara", "zafiyet avi yap", "guvenlik testi calistir",
  "pentest yap", "exploit ara", "hata odulu programlarini listele" → BUG_BOUNTY.
  DIKKAT: Sadece "bug" veya sadece "bounty" kelimesi gecmesi yeterli DEGILDIR.
  "bug var mi?", "bu kodda bug var" gibi ifadeler TASK/CHAT'tir.
  "bug bounty" ifadesi bir arada gecmeli ya da zafiyet avi/guvenlik testi baglami olmali.

Cikti SADECE su JSON formatinda olsun, baska hicbir sey yazma:

{{
  "rules": {{
    "CHAT": "Kullanici sadece iletisim kurmak, tanismak, hal hatirlamak veya genel bilgi sormak istiyorsa. Cevap sistemde bir degisiklik/eylem GEREKTIRMIYORSA (dosya olusturma, komut calistirma, kod yazma, sistem ayari yoksa) CHAT. Ornek: selamlama, kendini tanitma istegi, genel kultur sorusu.",
    "TASK": "Kullanici sistemde bir EYLEM yapilmasini istiyorsa (dosya olustur/sil/duzenle, komut calistir, kod yaz, sistem ayari degistir, ag istegi, kurulum). Cevap bir cikti/degisiklik uretecekse TASK. Ornek: dosya listele, X kur, Y calistir, kod yaz.",
    "APPLY_PREVIOUS": "tanim + ornek",
    "UI_COMMAND": "tanim + ornek",
    "EVOLUTION": "Kullanici ajanin KENDI KOD TABANINDA degisiklik istiyorsa: config.py, losmanchos.py, agent/*.py, tools/*.py, ui/*.py. Cevap bu dosyalardan birini degistirecekse EVOLUTION. Proje kopyasinda degil, GERCEK dosyada degisiklik yapilmali.",
    "BUG_BOUNTY": "Kullanici bug bounty / zafiyet avi / guvenlik testi gorevi istiyorsa. 'bug bounty', 'zafiyet avi', 'guvenlik testi', 'pentest', 'exploit' gibi ifadeler. Sadece 'bug' kelimesi yeterli degil."
  }},
  "decision": "Genel karar kurali - BOS OLAMAZ"
}}
"""

_CLASSIFY_WITH_RULES = """Kullanicinin mesajini siniflandir.

KATEGORILER VE MEVCUT TANIMLAR (rehber):
{rules}

GENEL KARAR KURALI:
{decision}

Mesaj: "{message}"

ORNEKLER:
- "kendini gelistir: X dosyasi olustur" -> EVOLUTION
- "kendi kodunu duzelt" -> EVOLUTION
- "ajan kodunu refactor et" -> EVOLUTION
- "executor.py'de guvenlik kontrolunu guclendir" -> EVOLUTION (agent/ altinda)
- "loop.py'yi iyilestir" -> EVOLUTION (agent/ altinda)
- "intent.py'yi duzelt" -> EVOLUTION (agent/ altinda)
- "config.py'ye Y ekle" -> EVOLUTION
- "self_tools.py'yi refactor et" -> EVOLUTION
- "X dosyasi olustur" (normal, work_dir icinde) -> TASK
- "losmanchos_work icinde dosya listele" -> TASK
- "indirilen dosyayi tasi" -> TASK
- "bug bounty programi ara" -> BUG_BOUNTY
- "zafiyet avi yap" -> BUG_BOUNTY
- "guvenlik testi calistir" -> BUG_BOUNTY
- "bu kodda bug var mi?" -> TASK (BUG_BOUNTY degil)

KRITIK: Eger mesajda agent/, tools/, ui/ altindan bir .py dosyasi veya config.py/losmanchos.py geciyorsa, bu HER ZAMAN EVOLUTION'dir. "Dosya duzenle" fiili TASK gibi gorunse bile, dosya ajanin kendi kod tabanindaysa EVOLUTION.

BUG_BOUNTY KRITIK: "bug" veya "bounty" kelimeleri tek basina gectiginde BUG_BOUNTY secme. "bug bounty" bir arada veya "zafiyet avi"/"guvenlik testi"/"pentest"/"exploit" gibi guclu ifadeler olmali.

ONEMLI: Tanimlar sadece REHBERDIR. Once mesajin GERCEK niyetini dusun.
- Tanim bu mesaja uymuyorsa, tanima koru korune uyma; mesajin gercek niyetini esas al.
- Ornek: "hatalari bul analiz et" -> guvenlik testi DEGIL, kod analizi olabilir (TASK veya CHAT).
- Eger mevcut tanimlar bu mesaji yanlis yonlendiriyorsa, tanimlari GUNCELLE.

Cikti SADECE su JSON olsun:
{{
  "category": "CHAT|TASK|APPLY_PREVIOUS|UI_COMMAND|EVOLUTION|BUG_BOUNTY",
  "rules_updated": true|false,
  "new_rules": {{"CHAT": "...", "TASK": "...", ...}}  // sadece rules_updated=true ise
}}

Baska hicbir sey yazma.

Cevap:"""


def _ensure_rules(client) -> dict:
    """Tanitim dosyasi yoksa LLM'e urettir ve kaydet. Varsa oku."""
    if _RULES_PATH.exists():
        try:
            return json.loads(_RULES_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning(f"intent_rules.json okunamadi: {e}")

    # LLM'e urettir
    prompt = _GEN_RULES_PROMPT.format(cats=", ".join(_CATEGORIES))
    try:
        chunks = []
        for chunk in client.complete(prompt, task_type="chat"):
            chunks.append(chunk)
        raw = "".join(chunks).strip()
        data = _extract_json(raw)
        # LLM "rules" sarmalayicisini atladiysa duzelt
        if "rules" not in data:
            data = {"rules": data, "decision": ""}
        # decision bos kalirsa LLM'e ayrica sor
        if not data.get("decision"):
            try:
                _dec_prompt = (
                    "Su kategoriler icin TEK bir karar kurali yaz (1-2 cumle): "
                    + ", ".join(_CATEGORIES)
                    + ". Kural: hangi durumda hangi kategori secilir. "
                    "Sadece kural metnini yaz, baska sey yazma."
                )
                _dec_chunks = []
                for _c in client.complete(_dec_prompt, task_type="chat"):
                    _dec_chunks.append(_c)
                _dec = "".join(_dec_chunks).strip()
                if _dec:
                    # LLM'in dusunce metnini at, son anlamli cumleyi al.
                    # Turkce karakter iceren son cumleyi bul.
                    import re as _re2
                    # Turkce cumleleri bul (nokta ile biten)
                    _sentences = _re2.findall(r'[^.!?]*[çğıöşüÇĞİÖŞÜa-zA-Z0-9][^.!?]*[.!?]', _dec)
                    _turkish = [s.strip() for s in _sentences
                                if any(c in s for c in "çğıöşüÇĞİÖŞÜ")]
                    if _turkish:
                        # Son 2 Turkce cumleyi birlestir
                        data["decision"] = " ".join(_turkish[-2:]).strip()
                    else:
                        # Turkce cumle yoksa son 300 karakter
                        data["decision"] = _dec[-300:]
                    print(f"  ℹ  decision temizlendi ({len(data['decision'])} karakter)")
                    print(f"  ℹ  decision ayrica uretildi ({len(data['decision'])} karakter)")
            except Exception as _e:
                log.warning(f"decision uretilemedi: {_e}")
        _RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
        _RULES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
        log.info(f"Niyet kurallari olusturuldu: {_RULES_PATH}")
        return data
    except Exception as e:
        log.warning(f"Niyet kurallari uretilemedi (deneme 1): {e}")
        # Tekrar dene
        try:
            chunks = []
            for chunk in client.complete(prompt, task_type="chat"):
                chunks.append(chunk)
            raw = "".join(chunks).strip()
            data = _extract_json(raw)
            if data:
                if "rules" not in data:
                    data = {"rules": data, "decision": ""}
                _RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
                _RULES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
                log.info(f"Niyet kurallari olusturuldu (2. deneme): {_RULES_PATH}")
                return data
        except Exception as e2:
            log.warning(f"Niyet kurallari uretilemedi (deneme 2): {e2}")
        return {"rules": {}, "decision": ""}


def get_rules() -> dict:
    """Kurallari oku (CLI icin)."""
    if _RULES_PATH.exists():
        try:
            return json.loads(_RULES_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_rules(data: dict):
    """Kurallari kaydet (CLI duzenleme icin)."""
    _RULES_PATH.parent.mkdir(parents=True, exist_ok=True)
    _RULES_PATH.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")




def _extract_json(raw: str) -> dict:
    """LLM ciktisindaki geçerli JSON objesini bul.
    Strateji: son '{' ile son '}' arasini dene; olmazsa
    bilinen anahtar kaliplarini ara."""
    if not raw:
        raise ValueError("Bos cikti")

    # 1) En basit: son '{' ve son '}' arasi
    first = raw.find("{")
    last = raw.rfind("}")
    if first != -1 and last > first:
        candidate = raw[first:last + 1]
        try:
            obj = json.loads(candidate)
            if isinstance(obj, dict):
                return obj
        except json.JSONDecodeError:
            pass

    # 2) "rules" anahtarini iceren JSON blogu ara
    for m in re.finditer(r'\{[^{}]*"rules"\s*:', raw):
        start = m.start()
        # Bu '{'den itibaren dengeli parantez say
        depth = 0
        for i in range(start, len(raw)):
            if raw[i] == "{":
                depth += 1
            elif raw[i] == "}":
                depth -= 1
                if depth == 0:
                    candidate = raw[start:i + 1]
                    try:
                        obj = json.loads(candidate)
                        if isinstance(obj, dict) and "rules" in obj:
                            return obj
                    except json.JSONDecodeError:
                        pass
                    break

    # 3) Sondan geriye dogru dene (TUM metin, sadece son 2000 degil)
    for start in range(len(raw) - 1, -1, -1):
        if raw[start] != "{":
            continue
        depth = 0
        for i in range(start, len(raw)):
            if raw[i] == "{":
                depth += 1
            elif raw[i] == "}":
                depth -= 1
                if depth == 0:
                    candidate = raw[start:i + 1]
                    try:
                        obj = json.loads(candidate)
                        if isinstance(obj, dict) and len(obj) >= 1:
                            return obj
                    except json.JSONDecodeError:
                        pass
                    break

    raise ValueError("Gecerli JSON bulunamadi")


def classify_intent(text: str, client=None) -> str:
    """LLM hem karar verir hem gerekirse tanimlari gunceller."""
    _t = text.strip() if text else ""

    # ═══ Slash komutlari → UI_COMMAND (on kontrol) ═══
    if _t.startswith("/") and _force_ui_command(_t):
        log.info(f"force_ui_command: {_t.split()[0]}")
        return "UI_COMMAND"

    # ═══ Ifade/yol tetikleyicisi → EVOLUTION (on kontrol) ═══
    if _force_evolution(_t):
        log.info(f"force_evolution: {_t[:60]}")
        return "EVOLUTION"

    # ═══ Düz shell komutu → RUN_COMMAND (LLM'e sokma, direkt çalıştır) ═══
    # Token tasarrufu: "python3 -c ...", "ls -la", "nmap -sV x" gibi net komutlar
    # metodoloji motoruna gitmesin. Muhafazakar: yanlis pozitif olmasin.
    if _looks_like_shell_command(_t):
        log.info(f"run_command: {_t[:60]}")
        return "RUN_COMMAND"

    # Tek sayi (1-9) veya kisa secim -> TASK (baglamda secenek varsa)
    if _t.isdigit() and 1 <= int(_t) <= 9:
        try:
            from agent.context import get_context
            _ctx = get_context()
            _last = _ctx.data.get("last_assistant_msg", "")
            # Son mesajda "1." "2." "3." gibi secenekler varsa
            if any(f"{i}." in _last or f"{i})" in _last for i in range(1, 10)):
                return "TASK"
        except Exception:
            pass
        return "TASK"

    if not text or len(text.strip()) < 2:
        return "CHAT"

    # KISA METIN ON KONTROLU (ezber degil, prensip):
    # Eger metin 3 kelimeden azsa ve soru/komut yapisi yoksa, bu bir sohbet
    # girisi olma egilimindedir. LLM'e sormadan hizli karar veriyoruz.
    _words = _t.split()
    if len(_words) <= 3 and not any(c in _t for c in "?:!/"):
        return "CHAT"

    # BUG_BOUNTY KELIME BAZLI ON KONTROL (guclendirildi):
    # Eski zayif kontrol sadece "bug" veya "bounty" kelimesi gecmesine
    # bakiyordu; bu yuzden "bug var mi?" gibi mesajlar yanlislikla
    # BUG_BOUNTY'ye dusuyordu. Yeni kontrol anlamli ifadeleri ve
    # baglam kelimelerini birlikte degerlendirir.
    if _looks_like_bug_bounty(_t):
        return "BUG_BOUNTY"

    if client is None:
        try:
            from agent.client import DeepSeekClient
            client = DeepSeekClient()
        except Exception as e:
            log.warning(f"Client olusturulamadi: {e}")
            return "TASK"

    try:
        data = _ensure_rules(client)
        rules = data.get("rules", {})
        decision = data.get("decision", "")
        rules_txt = "\n".join(f"- {k}: {v}" for k, v in rules.items()) if rules else "(tanim yok)"

        prompt = _CLASSIFY_WITH_RULES.format(
            rules=rules_txt,
            decision=decision or "(yok)",
            message=text[:500],
            cats=", ".join(_CATEGORIES),
        )

        chunks = []
        for chunk in client.complete(prompt, task_type="chat"):
            chunks.append(chunk)
        raw = "".join(chunks).strip()
        log.info(f"Intent raw: {raw[:100]}")

        # JSON ayikla
        try:
            result = _extract_json(raw)
        except Exception:
            # JSON yoksa: eski yontemle kategori ara
            up = raw.upper()
            for cat in ("APPLY_PREVIOUS", "UI_COMMAND", "EVOLUTION", "BUG_BOUNTY", "TASK", "CHAT"):
                if cat in up:
                    return cat
            return "TASK"

        category = (result.get("category") or "").upper().strip()
        if category not in _CATEGORIES:
            # Gecersiz kategori: eski yontemle bul
            for cat in ("APPLY_PREVIOUS", "UI_COMMAND", "EVOLUTION", "BUG_BOUNTY", "TASK", "CHAT"):
                if cat in raw.upper():
                    category = cat
                    break
            else:
                category = "TASK"

        # Tanim guncellemesi varsa kaydet
        if result.get("rules_updated") and isinstance(result.get("new_rules"), dict):
            try:
                new_data = {
                    "rules": result["new_rules"],
                    "decision": result.get("new_decision", decision) or decision,
                }
                save_rules(new_data)
                log.info("Niyet tanimlari LLM tarafindan guncellendi.")
            except Exception as e:
                log.warning(f"Tanim guncellemesi kaydedilemedi: {e}")

        return category
    except Exception as e:
        log.warning(f"Intent hatasi: {e}")
        return "TASK"