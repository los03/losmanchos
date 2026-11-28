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

PERIOD = 30          # sn: boşta kontrol sıklığı
DEF_IDLE = 1200      # 20 dk
DEF_MAXHR = 1        # saatte en çok 1 oto-evrim turu

_PROMPT = """Sen bu deponun (Losmanchos, Termux'ta otonom LLM ajanı) kendini geliştiren tarafısın.
Şu an boştasın ve testler yeşil. KÜÇÜK, net, TEK bir iyileştirme işi öner (sen yapacaksın).

Kurallar:
- Tek dosya/az satır; büyük refactor + yeni özellik aynı anda OLMAZ.
- Hakem dosyalarına dokunma: guard.py, selfheal.py, agent/handoff.py, self_test.py, test_runner.py, evolution_gate.py, self_tools.py.
- Test eklenebilir/güncellenebilir olmalı. Sır/belge-sadece iş önerme.
- İyi adaylar: testsiz bir modüle test, 150+ satır metodu küçük yardımcılara bölme, ölü kod temizliği, küçük sağlamlık/kenar-durum düzeltmesi.

Depo durumu: {ctx}

SADECE tek satır görev cümlesi yaz (başka açıklama yok). Önerecek anlamlı bir şey yoksa sadece: YOK"""


def _enabled():
    return os.environ.get("LOS_IDLE_EVOLVE", "1") != "0"


def _idle_secs():
    try:
        return max(300, int(os.environ.get("LOS_IDLE_SECS", DEF_IDLE)))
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
    return " | ".join(parts) or "bilinmiyor"


def propose(client=None):
    """LLM'e boşta bir küçük iyileştirme fikri sordur. Dönen: tek satır görev metni ya da None."""
    try:
        from agent.client import make_client
        c = client or make_client()
        out = "".join(c.complete(_PROMPT.format(ctx=_context()), task_type="chat"))
        line = next((l.strip() for l in (out or "").splitlines() if l.strip()), "")
        if not line or line.strip().lower().rstrip(".") in ("yok", "none", "-", "hayır"):
            return None
        return line[:200]
    except Exception as e:  # noqa: BLE001
        log.info("öneri üretilemedi: %s", e)
        return None


def tick(runner=None, propose_fn=None):
    """Bir gated öz-geliştirme turu. Önce pano+discover; boşsa bir fikir öner, ekle, tekrar koş."""
    from agent import autopilot
    r = autopilot.run_once(runner=runner)
    if r.get("action") != "bos":
        return r
    idea = (propose_fn or propose)()
    if not idea:
        return {"action": "bos", "msg": "önerilecek iyileştirme yok"}
    autopilot.add_task("[oto-evrim] " + idea, who="idle-evolve", sync=True)
    return autopilot.run_once(runner=runner)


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
        while True:
            time.sleep(PERIOD)
            try:
                if is_busy():
                    last = time.time()
                    continue
                now = time.time()
                if not _should_run(now - last, stamps, now, idle_secs, maxhr):
                    continue
                w("🧬 boşta: bir iyileştirme deneniyor…\n")
                r = tick(runner=runner)
                stamps.append(time.time())
                last = time.time()                 # bir sonraki tur için yeniden boşta beklesin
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
