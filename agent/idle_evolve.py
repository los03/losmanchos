"""Boşta otomatik öz-geliştirme.

Ajan BOŞTA iken (kullanıcı görevi yok) bir iyileştirme turu dener. GÜVENLİK:
yeni bir yol AÇMAZ — her tur mevcut `autopilot.run_once` üstünden gider; o da
hakem dosyası değişirse / test kapısı kırmızıysa / gerçek değişiklik yoksa işi
`_revert` eder. Çekirdek değer: pano görevi + `discover()` (yarım HANDOFF, kırık
test). Bonus: pano gerçekten boş ve testler yeşilse LLM'e KÜÇÜK, test edilebilir
bir iyileştirme fikri sordurup panoya ekler, yine gated çalıştırır.

Muhafazakâr: ≥20 dk boşta sonra, saatte ≤1 tur. Kapat: `LOS_IDLE_EVOLVE=0`.
Ayar: `LOS_IDLE_SECS` (boşta eşiği sn), `LOS_IDLE_MAXHR` (saatlik üst sınır).
"""
import logging
import os
import threading
import time

log = logging.getLogger("los.idle_evolve")

PERIOD = 15          # sn: boşta kontrol sıklığı
DEF_IDLE = 120       # kullanıcı etkinliğinden sonra ilk tetik için boşta eşiği (2 dk)
COOLDOWN = 25        # turlar arası kısa ara: açık olduğu sürece ~sürekli evrim
DEF_MAXHR = 6        # saatlik güvenlik tavanı (her tur zaten dakikalar sürer)

_PROMPT = """Sen bu deponun (Losmanchos, Termux'ta otonom LLM ajanı) kendini geliştiren tarafısın.
Şu an boştasın ve testler yeşil. KÜÇÜK, net, TEK bir iyileştirme işi öner (sen yapacaksın).

Kurallar:
- Tek dosya/az satır; büyük refactor + yeni özellik aynı anda OLMAZ.
- Hakem dosyalarına dokunma: guard.py, selfheal.py, agent/handoff.py, self_test.py, test_runner.py, evolution_gate.py, self_tools.py.
- Test eklenebilir/güncellenebilir olmalı. Sır/belge-sadece iş önerme.
- İyi adaylar: testsiz bir modüle test, 100+ satır fonksiyonu küçük yardımcılara bölme, ölü kod temizliği, küçük sağlamlık/kenar-durum düzeltmesi.
- Görev cümlesi KANIT'taki SOMUT bir dosya/fonksiyon adını içersin (genel "bir modüle test ekle" YASAK).
- "SON DENEMELER"de görünen fikri (özellikle geri alınanı) AYNEN tekrarlama; farklı dosya ya da farklı yaklaşım seç.

Depo durumu ve KANIT: {ctx}

SADECE tek satır görev cümlesi yaz (başka açıklama yok). Önerecek anlamlı bir şey yoksa sadece: YOK"""


def _enabled():
    return os.environ.get("LOS_IDLE_EVOLVE", "1") != "0"


def _idle_secs():
    try:
        return max(30, int(os.environ.get("LOS_IDLE_SECS", DEF_IDLE)))
    except ValueError:
        return DEF_IDLE


def _max_hour():
    try:
        return max(1, int(os.environ.get("LOS_IDLE_MAXHR", DEF_MAXHR)))
    except ValueError:
        return DEF_MAXHR


def _should_run(idle_for, stamps, now, idle_secs, maxhr):
    """Saf karar: yeterince boşta mı + saatlik kota dolmadı mı."""
    if idle_for < idle_secs:
        return False
    return len([s for s in stamps if now - s < 3600]) < maxhr


def _context():
    """LLM'e kısa bağlam (sır/içerik YOK): graf istatistiği + açık HANDOFF başlığı."""
    parts = []
    try:
        from config import CONFIG
        from pathlib import Path
        cm = Path(CONFIG.base_dir) / "CODEMAP.md"
        if cm.exists():
            parts.append(cm.read_text(encoding="utf-8").strip().splitlines()[0][:120])
    except Exception:
        pass
    try:                                # KANIT: ders defteri + testsiz modül + uzun fonksiyon (LLM'siz, ucuz)
        from agent import evolve_diag
        from config import CONFIG
        d = evolve_diag.diagnose(CONFIG.base_dir, ledger())
        if d:
            parts.append(d)
    except Exception:  # noqa: BLE001 — teşhis hatası evrimi düşürmez
        pass
    return " | ".join(parts) or "bilinmiyor"


# Son propose() LLM hatası/boş yanıt ise dolu (gerçek "fikir yok" ile karışmasın: kota/ağ hatası
# "iyileştirme yok" diye kaydedilip nesil/günlük kirlenmesin).
_last_error = None
ERR_BACKOFF = 900   # LLM hatasından sonra bu kadar sn yeni tur deneme


def propose(client=None):
    """LLM'e boşta bir küçük iyileştirme fikri sordur. Dönen: tek satır görev metni ya da None.
    None + _last_error dolu = LLM hatası/boş yanıt; None + _last_error None = gerçekten fikir yok."""
    global _last_error
    _last_error = None
    try:
        from agent.client import make_client
        c = client or make_client()
        out = "".join(c.complete(_PROMPT.format(ctx=_context()), task_type="chat"))
        line = next((l.strip() for l in (out or "").splitlines() if l.strip()), "")
        if not line:
            _last_error = "boş yanıt"
            return None
        if line.strip().lower().rstrip(".") in ("yok", "none", "-", "hayır"):
            return None
        return line[:200]
    except Exception as e:  # noqa: BLE001
        _last_error = str(e)[:120] or e.__class__.__name__
        log.info("öneri üretilemedi: %s", e)
        return None


def _ledger_path():
    from config import CONFIG
    from pathlib import Path
    return Path(CONFIG.base_dir) / "state" / "evrim.jsonl"


def record(r, idea=None):
    """Bir evrim turunu state/evrim.jsonl'e yaz (nesil sayacı + sayfada izleme için). Sır YOK."""
    import json
    try:
        p = _ledger_path()
        p.parent.mkdir(parents=True, exist_ok=True)
        gen = generation() + (1 if r.get("action") == "done" else 0)
        row = {"ts": time.strftime("%FT%TZ", time.gmtime()), "action": r.get("action"),
               "msg": (r.get("msg") or "")[:160], "id": r.get("id"), "idea": (idea or "")[:160], "gen": gen}
        with p.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
    except Exception as e:  # noqa: BLE001
        log.info("evrim günlüğü yazılamadı: %s", e)


def ledger(limit=60):
    """Son evrim turları (eskiden yeniye). Dosya yoksa []."""
    import json
    try:
        lines = _ledger_path().read_text(encoding="utf-8").splitlines()[-limit:]
        return [json.loads(x) for x in lines if x.strip()]
    except OSError:
        return []
    except Exception:  # noqa: BLE001
        return []


def generation():
    """Başarılı (done) oto-evrim turu sayısı = nesil."""
    import json
    try:
        return sum(1 for x in _ledger_path().read_text(encoding="utf-8").splitlines()
                   if x.strip() and json.loads(x).get("action") == "done")
    except Exception:  # noqa: BLE001
        return 0


def tick(runner=None, propose_fn=None):
    """Bir gated öz-geliştirme turu. Önce pano+discover; boşsa bir fikir öner, ekle, tekrar koş."""
    from agent import autopilot
    idea = None
    r = autopilot.run_once(runner=runner)
    if r.get("action") == "bos":
        global _last_error
        _last_error = None
        idea = (propose_fn or propose)()
        if not idea and _last_error:
            r = {"action": "hata", "msg": "LLM yanıt vermedi: " + _last_error}
        elif not idea:
            r = {"action": "bos", "msg": "önerilecek iyileştirme yok"}
        else:
            autopilot.add_task("[oto-evrim] " + idea, who="idle-evolve", sync=True)
            r = autopilot.run_once(runner=runner)
    record(r, idea)
    return r


def start(is_busy, write=None, runner=None):
    """webterm'den çağrılır: boşta oto-evrim arka plan iş parçacığı. Dönen: thread ya da None."""
    w = write or (lambda s: None)
    if not _enabled():
        w("🧬 boşta oto-evrim KAPALI (LOS_IDLE_EVOLVE=0)\n")
        return None
    idle_secs, maxhr = _idle_secs(), _max_hour()

    def _loop():
        last = time.time()
        stamps = []
        pause_until = 0.0
        while True:
            time.sleep(PERIOD)
            try:
                if is_busy():
                    last = time.time()
                    continue
                now = time.time()
                if now < pause_until or not _should_run(now - last, stamps, now, idle_secs, maxhr):
                    continue
                try:
                    from agent import budget
                    if budget.exhausted():      # günlük token bütçesi doldu: LLM'e gitme
                        continue
                except Exception:
                    pass
                w("🧬 boşta: bir iyileştirme deneniyor…\n")
                r = tick(runner=runner)
                stamps.append(time.time())
                if r.get("action") == "hata":
                    pause_until = time.time() + ERR_BACKOFF
                last = time.time() - max(0, idle_secs - COOLDOWN)  # açıkken ~sürekli: sonraki tur COOLDOWN sonra
                w("🧬 oto-evrim: %s %s\n" % (r.get("action"), (r.get("msg") or "")[:120]))
                try:
                    from agent import livesync
                    (livesync.CONFIG.base_dir / "live" / "log.md").open("a", encoding="utf-8").write(
                        "- %s oto-evrim: %s %s\n" % (time.strftime("%FT%TZ", time.gmtime()),
                                                     r.get("action"), (r.get("msg") or "")[:100]))
                except Exception:
                    pass
            except Exception as e:  # noqa: BLE001
                log.info("idle tick hata: %s", e)

    t = threading.Thread(target=_loop, name="idle-evolve", daemon=True)
    t.start()
    w("🧬 boşta oto-evrim AÇIK (≥%d dk boşta · saatte ≤%d tur · her değişiklik test+hakem kapısından geçer; kapat: LOS_IDLE_EVOLVE=0)\n"
      % (idle_secs // 60, maxhr))
    return t
