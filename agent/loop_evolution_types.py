# -*- coding: utf-8 -*-
"""agent/loop_evolution.py'den ayrilan SAF fonksiyonlar (self'e bagli degil).

agent.loop_evolution hepsini re-export eder (agent.loop_evolution.X calismaya
devam eder). method_types.py ile ayni ilke: tip/saf-fonksiyon katmani ayri,
davranis birebir."""

_WEB_TRIGGERS = ("ekle", "gelistir", "iyilestir", "ozellik", "feature")


def wants_web_search(user_message) -> bool:
    """Evrim isteği yeterince uzun ve geliştirme/özellik içeriyorsa web araması yap."""
    m = user_message or ""
    return len(m) > 15 and any(w in m.lower() for w in _WEB_TRIGGERS)


def compute_evo_max(msg_len: int, base: int, max_steps: int, cap: int = 0) -> int:
    """Evrim tur sayısı: görev uzunluğuna göre dinamik, nesil tavanı (cap) varsa onu aşmaz."""
    n = max(base, min(max_steps, base + msg_len // 10))
    if cap:
        n = min(n, int(cap))
    return n


def build_evo_prompt(user_message, context, mem_ctx, git_ctx, graph_ctx, web_ctx, exp_ctx) -> str:
    """Evrim modunun taban istemi (saf fonksiyon; tests/golden/evo_prompt.txt ile kilitli)."""
    _git_ctx, _graph_ctx, _web_ctx, _exp_ctx = git_ctx, graph_ctx, web_ctx, exp_ctx
    _nl = chr(10)  # py3.11: f-string ifadesinde ters eğik çizgi yasak
    _web_blk = ('## INTERNET ARAMASI' + _nl + _web_ctx + _nl + _nl) if _web_ctx else ''
    _exp_blk = (_exp_ctx + _nl + _nl) if _exp_ctx else ''
    return (
        f"Kullanici istegi: {user_message}\n\n"
        f"## SENIN KOD TABANIN\n{context}\n\n"
        f"## GECMIS DEGISIKLIKLERIN\n{mem_ctx}\n\n"
        f"{_git_ctx}\n\n"
        f"{_graph_ctx}\n\n"
        f"{_web_blk}"
        f"{_exp_blk}"
        f"## ARAÇLAR\n"
        f"- Once KOD GRAFI bolumundeki dugum/komsulari hedef al; rastgele dosya okuma.\n"
        f"- Dosya okumak icin: <self_read>agent/foo.py</self_read>\n"
        f"- Dosyanin belirli bir bolumunu okumak icin (ONERILEN, buyuk dosyalar):\n"
        f"  <read_range>{{\"path\": \"agent/x.py\", \"start\": 140, \"end\": 180}}</read_range>\n"
        f"- Dosya degistirmek icin (ONERILEN, her boyutta calisir):\n"
        f"  <self_edit>{{\"path\": \"agent/foo.py\", \"old\": \"eski satirlar (aynen)\", \"new\": \"yeni satirlar\", \"reason\": \"sebep\"}}</self_edit>\n"
        f"- Kucuk dosyalarda tam icerik de kullanilabilir:\n"
        f"  <self_edit>{{\"path\": \"agent/foo.py\", \"content\": \"TAM YENI ICERIK\"}}</self_edit>\n\n"
        f"ONEMLI: Buyuk dosyalarda (500+ satir) SADECE old/new modunu kullan. content modu buyuk dosyalarda CALISMAZ.\n\n"
        f"## KRITIK: GERCEK DEGER YAZ\n"
        f"- <self_edit> icine GERCEK degerler yaz. Sablon/placeholder DEGIL.\n"
        f"- YANLIS: {{\"path\": \"...\", \"old\": \"...\"}}  (literal ...)\n"
        f"- DOGRU: {{\"path\": \"agent/foo.py\", \"old\": \"eski satir\", \"new\": \"yeni satir\"}}\n"
        f"- Cift suslu {{{{...}}}} KULLANMA. Tek suslu {{...}} kullan.\n\n"
        f"## CALISMA STRATEJISI (3 FAZ)\n"
        f"### FAZ 1: KESIF\n"
        f"- Hedef dosyayi <self_read> (harita) ve <read_range> (detay) ile incele.\n"
        f"- Kac okuma gerektigine SEN karar ver. Acele etme, tam anla.\n"
        f"- Okuma bitince dogrudan FAZ 2'ye gec.\n\n"
        f"### FAZ 2: KARAR + UYGULAMA\n"
        f"- Anladiktan sonra <self_edit> ile degisikligi yaz.\n"
        f"- Format: {{\"path\":\"...\",\"old\":\"eski satirlar (aynen)\",\"new\":\"yeni satirlar\"}}\n"
        f"- Buyuk degisikliklerde content modu da kullanilabilir.\n\n"
        f"### FAZ 3: DOGRULAMA (otomatik)\n"
        f"- Patch uygulandiktan sonra sistem python sentaksini kontrol eder.\n"
        f"- Hata varsa ROLLBACK yapilir ve sana hata mesaji gelir.\n"
        f"- Bu durumda FAZ 2'ye don, hatayi duzelt, tekrar <self_edit> yaz.\n"
        f"- Basarili olunca gorev biter.\n\n"
        f"## KENDINI GELISTIRME GOREVI\n"
        f"1. GIT RAPORU'nu incele: TODO/FIXME, test eksikleri, sik degisen dosyalar ne anlatiyor?\n"
        f"1b. INTERNET ARAMASI varsa: benzer projelerden/kutuphanelerden fikir al.\n"
        f"2. 3 somut oneri uret: 'agent/X.py dosyasina Y ekle' (kucuk, guvenli, test edilebilir).\n"
        f"3. En kritik ve guvenli olani sec ve FAZ 1-2-3 ile uygula.\n"
        f"4. Oncelik: guvenlik > bug > test > feature > refactor.\n"
        f"5. SADECE okumakla kalma. En az 1 <self_edit> yaz.\n\n"
        f"## KESIN KURALLAR\n"
        f"1. Kullanici DEGISIKLIK istediyse, DONE yazmadan ONCE mutlaka <self_edit>...</self_edit> kullan.\n"
        f"2. <self_edit> icindeki content, dosyanin TAM yeni halidir.\n"
        f"3. Dosyayi once <self_read> ile oku, sonra degistir.\n"
        f"4. SADECE analiz/oneri istendiyse DONE yazabilirsin.\n"
        f"5. Degisiklik istendiyse ve <self_edit> yazmadiysan gorev BASARISIZ sayilir.\n\n"
        f"Simdi istegi yerine getir."
    )


def _read_or_list(path: str, reader) -> str:
    """SELF_READ: yol bir DİZİNse 'Is a directory' çökmesi yerine içeriğini listele
    (self_tools hakem dosyası; düzeltme burada), değilse reader(path) ile oku."""
    try:
        from config import CONFIG
        p = CONFIG.base_dir / path
        if p.is_dir():
            names = sorted(x.name + ("/" if x.is_dir() else "") for x in p.iterdir() if not x.name.startswith("."))
            return f"{path} bir DİZİN ({len(names)} öğe): " + ", ".join(names[:60])
    except Exception:
        pass
    return reader(path, max_lines=500)
