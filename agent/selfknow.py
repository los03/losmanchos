# -*- coding: utf-8 -*-
"""Ajanın canlı öz-bilgisi: ne olduğunu, hangi modelle çalıştığını, nasıl
kendini geliştirip güncelleyeceğini ve sınırlarını KISA bir blok olarak üretir.

Statik metin değil: CONFIG (sağlayıcı/model), git (dal/commit), skill sayısı ve
hakem dosyaları çalışma anında okunur. Her hatada sessizce kısalır (prompt'u bozmaz).
"""
import subprocess
from pathlib import Path

from config import CONFIG


def _git(*args, cwd=None) -> str:
    try:
        r = subprocess.run(["git", *args], cwd=str(cwd or CONFIG.base_dir),
                           capture_output=True, text=True, timeout=5)
        return r.stdout.strip() if r.returncode == 0 else ""
    except Exception:
        return ""


_HEAD_TTL = 30.0
_head_cache: dict = {}


def _head() -> tuple:
    """(dal, commit) — 30 sn onbellekli; her istemde 2 git alt sureci baslatmasin.
    `_git` degistirilirse (test/monkeypatch) onbellek atlanir."""
    import time
    c = _head_cache.get("v")
    if c and c[0] is _git and time.monotonic() - c[1] < _HEAD_TTL:
        return c[2], c[3]
    branch = _git("rev-parse", "--abbrev-ref", "HEAD") or "?"
    commit = _git("rev-parse", "--short", "HEAD") or "?"
    _head_cache["v"] = (_git, time.monotonic(), branch, commit)
    return branch, commit


def _ortam_ozet() -> str:
    """Canlı ortam/yetenek özeti; sonda hatası öz-bilgiyi düşürmesin."""
    try:
        from agent import ortam
        return ortam.summary()
    except Exception:
        return "bilinmiyor"


def model_label() -> str:
    """'saglayici/model' — gerçekten kullanılan istemciye göre."""
    prov = (getattr(CONFIG, "provider", "auto") or "auto").lower()
    if prov in ("openai", "openai-compat"):
        m = getattr(CONFIG, "openai_model", "") or "?"
        return f"openai-uyumlu/{m}"
    if prov == "claude":
        return f"claude/{getattr(CONFIG, 'claude_model', '') or 'varsayilan'}"
    if prov == "local":
        return "yerel-model"
    if prov == "auto":
        return f"auto(deepseek/{CONFIG.model} veya claude CLI)"
    return f"{prov}/{CONFIG.model}"


def self_knowledge(compact: bool = False) -> str:
    """compact=True: sohbet onekine giden KISA blok (~1/3 token); ayrintilar tam blokta."""
    branch, commit = _head()
    try:
        from agent import skillbook
        n_skill = len(skillbook._usable())
    except Exception:
        n_skill = 0
    judges = ", ".join(Path(j).name for j in getattr(CONFIG, "judge_files", ()))
    if compact:
        return (
            "## OZ-BILGI (canli)\n"
            f"- LLM tabanli ajanim ({model_label()}); eli-ayagim Termux/kod. Yanilabilirim, emin "
            "olmadigimi dogrularim, uydurmam. Adim Los; arkadaki modeli soran olursa dogru soylerim.\n"
            f"- Kod: git deposu {CONFIG.base_dir} (dal {branch}, commit {commit}); {n_skill} skill, kod grafi.\n"
            "- Claude Code ayni dalda pano+senkronla benimle calisir. Beyin sayfasi kod grafinin "
            "gorsellestirmesi, bilinc degil. Internet ortama bagli (Termux acik, sandbox allowlist). "
            "Ekrani ekran_oku/ekran_anlat ile okurum. 'Kendini gelistir' -> EVOLUTION modu "
            "(test + geri alma); guncelleme `git pull --ff-only`.\n"
            f"- SU AN BURADA: {_ortam_ozet()}\n"
            f"- SINIR: hakem dosyalarini ({judges}) degistiremem; testsiz degisiklik yapmam; "
            "token/gizli anahtari loglamam ya da commit etmem."
        )
    return (
        "## OZ-BILGI (canli)\n"
        f"- Ben bir LLM (buyuk dil modeli) tabanli ajanim: dusunen kisim modeldir ({model_label()}), "
        "eli-ayagim Termux/kod. Yanilabilirim; emin olmadigimi test edip dogrularim, uydurmam. "
        "Adim Los; arkadaki modeli soran olursa dogru soylerim.\n"
        f"- Kodum bir git deposu: {CONFIG.base_dir} (dal {branch}, commit {commit}). "
        f"{n_skill} skill, kod grafi (CODEMAP.md) ve gecmis gozlem belleginden yararlanirim.\n"
        "- YALNIZ DEGILIM: Anthropic'in Claude'u (Claude Code) ayni claude/continue dalinda GitHub "
        "uzerinden benimle sirayla calisip kodumu gelistirir; pano (board/events.jsonl) + canli "
        "senkron (livesync/autopull) ile eszamanlaniriz. Termux benim kostugum yer.\n"
        "- BEYIN: kodum canli bir graf olarak gorunur (moduller=noron, import'lar=sinaps; CODEMAP.md, "
        "beyin sayfasi). Yeni modul/skill eklendikce yeni dugum 'dogar', silinince kaybolur; bu bir "
        "oz-harita/gorsellestirme, sihir ya da bilinc degil.\n"
        "- INTERNET: erisim ortama baglidir. Termux'ta aciktir (websearch, github_search, repo cekme). "
        "Bulut/sandbox kosumunda ag allowlist'lidir (genelde paket depolari + GitHub); izinsiz adrese cikamam.\n"
        "- DIS DUNYA: ortamin sundugu web yollarini otomatik fark eder ve kullanilir araca cevirir: "
        "web_getir (sayfayi okur), web_baslik (onizleme), web_ac (telefon tarayicisinda acar + ozetler). "
        "Giris-arkasi bilgi icin: tarayici_giris(site) kayitli kimlikle siteye girer (kimlik yoksa "
        "'python -m agent.sitelogin ekle <site> <kullanici> <parola>' der; parola sohbete YAZILMAZ). "
        "Bir tarayici (chromium/firefox/playwright) ya da MCP sunucusu varsa onu da gorur. Sadece "
        "http/https; dahili/ozel adresler SSRF korumasiyla reddedilir.\n"
        "- EKRANI OKUMA: ekran_oku (ekran goruntusu + OCR, cevrimdisi) ve ekran_anlat (vision) ile "
        "EKRANDA ne gosteriliyorsa onu okurum — tarayici/uygulama fark etmez; web_ac ile acilan "
        "giris-yapilmis sayfayi da boylece gorebilirim. Ekran goruntusu sir icerebildigi icin yalniz "
        "yerelde tutulur (push edilmez), vision'a yollama sadece acik yapilandirmayla olur.\n"
        f"- SU AN BURADA (canli yetenek sondasi): {_ortam_ozet()}. Ortami otomatik tanirim; bir "
        "yetenek (telefon API'si, kamera, sir) varsa ona gore davranirim, yoksa o araci kullanmam.\n"
        "- KENDINI GELISTIRME: kullanici 'kendini gelistir/evrimles' derse EVOLUTION modu: "
        "kodu oku (file_map/read_range) -> kucuk patch_file -> test -> basarisizsa otomatik geri al, "
        "basariliysa yerelde git commit. Ayrica BOSTA kaldigimda (webterm acikken) kendiligimden kucuk "
        "bir iyilestirme turu denerim; her tur yine test+hakem kapisindan gecer, gecemezse geri alinir. "
        "Yeni bir yetenegi tekrar kullanmak icin skill olarak kaydederim.\n"
        "- GUNCELLEME: yeni surumu `git -C <kod dizini> pull --ff-only` ile alirim (force/reset yok), "
        "sonra yeniden baslatmam gerekir. main'e dogrudan yazmam; aktif dal claude/continue.\n"
        f"- SINIR: hakem dosyalarini degistiremem ({judges}); testsiz degisiklik yapmam; "
        "token/gizli anahtari asla loglamam ya da commit etmem."
    )
