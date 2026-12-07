import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Callable
from pathlib import Path


def _stage(step, why="", preview=None, **kw):
    """Beyin sayfası mesaj-hikâyesi olayı (adım/neden; hata sessiz, akışı asla bozmaz)."""
    try:
        from tools.beyin_events import stage
        stage(step, why, preview=preview, **kw)
    except Exception:  # noqa: BLE001
        pass

from config import CONFIG
from agent.client import DeepSeekClient, DeepSeekError
from agent import executor, parser, memory as mem_mod, planner, reflector
from agent import heartbeat
from agent.parser import Kind
from agent.report import TaskReport
from agent.session import get_session
from agent.context import get_context
from agent.templates import get_templates
from agent.timeline import get_timeline
from agent.replay import get_replay
from tools.stats import get_stats
from agent.tools import parse_tool_call, execute_tool
from agent.events import get_bus
from tools.trace import get_trace
from agent.analyzer import analyze, format_analysis, extract_file_path
from tools.project import create_project, import_file
from agent.quickcheck import run_checks, summarize_results
from agent import safety
from ui.code_display import activity, reading, writing, code_block, thinking

log = logging.getLogger("los.loop")

from agent.loop_prompts import SYSTEM_BASE, SYSTEM_LEAN, _TAIL_RE, _final_clean, TaskState  # noqa: F401 (geri uyum)
from agent.loop_bugbounty import BugBountyMixin
from agent.loop_evolution import EvolutionMixin
from agent.loop_ui import UIMixin
from agent.loop_legacy import (LegacyMixin, is_repeat_request, extract_task_target,  # noqa: F401 (geri uyum)
                               cap_plan, _REPEAT_WORDS)


class AgentLoop(BugBountyMixin, EvolutionMixin, UIMixin, LegacyMixin):
    def __init__(self, client: DeepSeekClient, on_token: Callable[[str], None] = None,
                 on_info: Callable[[str], None] = None,
                 on_command: Callable[[str], None] = None,
                 on_output: Callable[[str, bool], None] = None):
        self.client = client
        self.memory = mem_mod.Memory()
        self.context = get_context()
        self.session = get_session()
        self.templates = get_templates()
        self.timeline = get_timeline()
        self.replay = get_replay()
        self.stats = get_stats()
        self.bus = get_bus()
        self.trace = get_trace()
        self.on_token = on_token or (lambda t: None)
        self.on_info = on_info or (lambda t: None)
        self.on_command = on_command or (lambda c: None)
        self.on_output = on_output or (lambda o, ok: None)
        # Yeşil/kırmızı varyantlar: ayrı geçilmezse info'ya düşer (ikon mesajda zaten var).
        # (loop_evolution/loop_bugbounty self.on_success/on_error çağırıyor — eksikti,
        # yalnız fitness GERÇEKTEN yükselince ulaşılan dalda AttributeError veriyordu.)
        self.on_success = self.on_info
        self.on_error = self.on_info
        self.stop_requested = False
        from agent.compaction import Compactor
        self.compactor = Compactor()
        self._current_project = None

    def _distill_begin(self):
        """Damitma: gorev basladi. Hata ajani bozmaz."""
        try:
            from tools.distill import get_store
            get_store().begin_task()
        except Exception:
            pass
        try:                                # token olcumu: gorev basi
            from tools.meter import get_meter
            get_meter().begin_task(getattr(self, "_original_message", "")
                                   or getattr(self, "_last_user_message", "") or "task")
        except Exception:
            pass
        try:
            from agent.context_pack import observe
            msg = getattr(self, "_original_message", "") or getattr(self, "_last_user_message", "") or ""
            observe("task_begin", (msg or "task")[:200])
        except Exception:
            pass

    def _distill_good(self):
        """Damitma: gorev basarili. Hata ajani bozmaz."""
        try:
            from tools.distill import get_store
            get_store().mark_good()
        except Exception:
            pass

    def _distill_close_if_open(self, failed: bool = False):
        """Görev hâlâ açıksa kapat (erken return / istisna yolları etiketsiz kalmasın)."""
        try:
            from tools.distill import get_store
            if getattr(get_store(), "task_id", None):
                self._distill_end(failed=failed)
        except Exception:
            pass

    def _distill_end(self, failed: bool = False):
        """Damitma: gorev bitti (good/bad/unknown etiketi yazilir). Hata ajani bozmaz."""
        try:
            from tools.distill import get_store
            get_store().end_task(failed=failed)
        except Exception:
            pass
        try:                                # token olcumu: gorev sonu -> state/meter.jsonl
            from tools.meter import get_meter
            get_meter().end_task()
        except Exception:
            pass
        try:
            from agent.context_pack import observe
            msg = getattr(self, "_original_message", "") or ""
            observe("task_end", ("FAIL " if failed else "OK ") + (msg or "task")[:180])
        except Exception:
            pass

    def _system_prompt(self, task_type: str = "full") -> str:
        lean = task_type == "chat"      # sohbet: yalin istem (kimlik oneki self_knowledge'i zaten tasir)
        try:
            from agent import budget as _bd
            lean = lean or _bd.lean_active()
        except Exception:
            pass
        result = SYSTEM_LEAN if lean else SYSTEM_BASE
        result = result.replace('{name}', CONFIG.personality_name)
        result = result.replace('{tone}', CONFIG.personality_tone)
        result = result.replace('{work_dir}', str(CONFIG.work_dir))
        result = result.replace('{base_dir}', str(CONFIG.base_dir))
        result = result.replace('{context}', self.context.summary())
        result = result.replace('{brain}', self.memory.summary())
        # Tembel skill index'i (sadece ad+açıklama; tam metin talep üzerine yüklenir)
        try:
            from agent import skillbook
            _msg = getattr(self, "_original_message", "") or ""
            _sk = skillbook.index(_msg)
            if _sk and '{skills}' not in SYSTEM_BASE:
                result += "\n\n" + _sk
            if not lean and _msg:                       # en ilgili 1 skill'in TAM gövdesini otomatik yükle (≤1200 krk)
                _top = skillbook.match(_msg, k=1)
                if _top:
                    _body = (skillbook.load(_top[0]) or "")[:1200]
                    if _body:
                        result += f"\n\n## AKTİF SKILL: {_top[0]}\n{_body}"
        except Exception:
            pass
        try:                                             # ≤2 ilgili MCP sunucusu (token protokolü); yalnız ad+açıklama+kurulu
            if not lean and _msg:
                from agent import mcp_hub
                _mc = mcp_hub.suggest(_msg)[:2]
                if _mc:
                    _lines = [f"- {m['name']}: {m['desc']}" + ("" if m['installed'] else " (kur: mcp_hub.ensure)") for m in _mc]
                    result += "\n\n## İLGİLİ MCP\n" + "\n".join(_lines)
        except Exception:
            pass
        try:
            if not lean:
                from agent.selfknow import self_knowledge
                result += "\n\n" + self_knowledge()
        except Exception:
            pass
        try:
            from agent import ext_loader
            _ext = ext_loader.list_ext()
            if _ext:
                result += "\n\n## EDİNİLEN ÖZELLİKLER (use_ext ile çağır)\n" + "\n".join(
                    f"- {m}: {', '.join(fs)}" for m, fs in _ext.items() if fs)
        except Exception:
            pass
        try:
            from agent import persona
            result += "\n\n" + persona.prompt_block(CONFIG.base_dir)   # ajanın karakteri (ad/soyad/kişilik)
        except Exception:
            pass
        return result

    def _identity_prefix(self) -> str:
        """Sohbet promptunun basina kimlik + yetenekler (DeepSeek system_prompt'u yok sayar).
        Kisa tutulur: her sohbet turunda gider, token israf etmesin."""
        def _sk_compact() -> str:      # her sohbet turunda gider: KISA oz-bilgi (tam blok gorev istemindedir)
            try:
                from agent.selfknow import self_knowledge
                return self_knowledge(compact=True)
            except Exception:
                return ""

        def _persona() -> str:         # ajanın insani kimliği (ad/soyad/kişilik); her sohbet turunda gider, kısa
            try:
                from agent import persona
                return persona.prompt_block(CONFIG.base_dir) + " "
            except Exception:
                return ""

        return (
            _persona() +
            "Sistem adın Losmanchos (kısaca Los); Termux'ta çalışan OTONOM bir ajansın. "
            "Mimari: DUSUNEN sensin, ELIN-AYAGIN Termux. Kullanici ne isterse Termux'ta sen yaparsin. "
            f"Ton: {CONFIG.personality_tone}. Kendini asla 'DeepSeek' diye tanitma. Turkce, kisa, net.\n"
            "[ILKE] Ezber yapma, PRENSIPLE dusun. Her isi o konunun uzmani gibi analiz et, kalip cumle kurma. "
            "Gecmiste ogrendigini (memory/strateji) kullan; ayni hedefe donunce eski bulgularini hatirla.\n"
            "[YAPABILDIKLERIN] Komut calistir, dosya olustur/duzenle, Termux ayari degistir "
            "(renk -> ~/.termux/colors.properties + termux-reload-settings). "
            "Bug bounty: pasif (crt.sh/wayback/nmap recon) + aktif (dizin, SQLi/XSS, header). "
            "Kendini gelistir (evrim): kendi kodunu okuyup duzelt, gerekeni ekle — sistemi BOZMADAN. "
            "Takilirsan/coktugunde bekci toparlar; internet koparsa beklersin.\n"
            "[SINIR] Sadece geri donusu olmayan komut (rm -rf /sdcard gibi) engelli; gerisini SERBESTCE yap. "
            "Gecici dosya icin /tmp DEGIL calisma dizinini kullan. "
            "Kod/gorevde once skill+kod grafi+gecmis gozlem baglamini kullan; tum dosyalari kor okuma.\n\n"
        ) + _sk_compact() + "\n\n"

    def _self_knowledge_safe(self) -> str:
        try:
            from agent.selfknow import self_knowledge
            return self_knowledge()
        except Exception:
            return ""

    def _get_history(self) -> str:
        """Son 10 mesajı API'den çek, prompt formatına çevir."""
        # DeepSeek dışı sağlayıcılar (openai-uyumlu vb.) geçmişi istemcide tutar.
        _ht = getattr(self.client, "history_text", None)
        if callable(_ht):
            try:
                return _ht()
            except Exception:
                return ""
        try:
            import httpx
            r = httpx.get(
                f"{CONFIG.api_base}/chat/history_messages",
                headers=self.client.headers,
                params={"chat_session_id": self.client.session_id},
                timeout=10,
            )
            if r.status_code != 200:
                return ""
            msgs = r.json().get("data", {}).get("biz_data", {}).get("chat_messages", []) or []
            recent = msgs[-10:]
            history = []
            for m in recent:
                role = "Kullanıcı" if m.get("role") == "user" else "Asistan"
                content = ""
                for frag in m.get("fragments", []):
                    content += frag.get("content", "")
                if content:
                    # JSON sizintisini filtrele (MethodRunner prompt'lari history'e girmesin)
                    _cs = content.strip()
                    if _cs.startswith("{") and ('"kind"' in _cs or '"finding"' in _cs):
                        continue
                    if "```" in content:
                        limit = 2000
                    else:
                        limit = 300
                    history.append(f"{role}: {content[:limit]}")
            return "\n".join(history)
        except Exception:
            return ""

    # Mesaj AZ ÖNCEKİ çıktıya atıf yapıyor mu? (grounding'i yalnız gerektiğinde ekle;
    # düz 'selam'a uçuş özeti dökme). Fiil/işaret/sonuç kelimeleri.
    _OUTPUT_REF = (
        "listele", "sırala", "sirala", "göster", "goster", "özetle", "ozetle",
        "sonuç", "sonuc", "ver ", "ver.", "detay", "pahalı", "pahali", "ucuz",
        "en iyi", "en düşük", "en dusuk", "fiyat", "liste", "tablo",
        "onları", "onlari", "bunları", "bunlari", "şunları", "sunlari",
        "hepsini", "tekrar göster", "ne buldun", "neredeydi", "kaydettin",
    )

    def _wants_recent_output(self, msg: str) -> bool:
        """Kullanıcı az önce üretilen sonuca mı atıf yapıyor? Çok kısa takip
        (≤3 kelime) bir fiille ('listele', 'göster onları') de sayılır."""
        low = (msg or "").strip().lower()
        if not low:
            return False
        if any(k in low for k in self._OUTPUT_REF):
            return True
        # çok kısa + tek fiil: 'listele', 'sun', 'ver' gibi takip
        words = low.split()
        return len(words) <= 3 and any(
            w.rstrip(".!?") in ("listele", "göster", "goster", "sun", "ver", "sırala", "sirala")
            for w in words)

    def _recent_output_files(self, max_age_s: int = 1800, limit: int = 3) -> list:
        """work_dir'de son max_age_s içinde üretilen küçük metin dosyaları (json/txt/
        csv/md/yaml, <64KB), en yeni önce. Grounding + halüsinasyon-kapısı ortak kaynağı."""
        try:
            import time as _t
            wd = Path(CONFIG.work_dir)
            if not wd.is_dir():
                return []
            now = _t.time()
            cands = []
            for p in wd.iterdir():
                try:
                    if not p.is_file() or p.name.startswith((".", "_")):
                        continue
                    if p.suffix.lower() not in (".json", ".txt", ".csv", ".md", ".yaml", ".yml"):
                        continue
                    st = p.stat()
                    if now - st.st_mtime > max_age_s or st.st_size > 64 * 1024:
                        continue
                    cands.append((st.st_mtime, p))
                except Exception:
                    continue
            cands.sort(reverse=True)   # en yeni önce
            return [p for _mt, p in cands[:limit]]
        except Exception:
            return []

    def _recent_outputs_ctx(self, max_age_s: int = 1800, limit: int = 3,
                            budget: int = 2000) -> str:
        """Ajanın AZ ÖNCE ÜRETTİĞİ çıktı dosyalarından (work_dir, son max_age_s) kısa
        bir bağlam derler. Amaç: 'sonucu listele/ver' gibi CHAT isteklerinde ajan
        çağıramayacağı bir komut yazıp susmasın; ÜRETTİĞİ veriyi DOĞRUDAN yanıtlasın.
        Yalnız küçük, metin-benzeri dosyalar (json/txt/csv/md); dev html/ikili atlanır."""
        try:
            files = self._recent_output_files(max_age_s, limit)
            if not files:
                return ""
            parts, used = [], 0
            for p in files:
                try:
                    txt = p.read_text(errors="replace").strip()
                except Exception:
                    continue
                if not txt:
                    continue
                room = budget - used
                if room <= 0:
                    break
                excerpt = txt[:room]
                parts.append(f"— {p.name}:\n{excerpt}")
                used += len(excerpt)
            return "\n\n".join(parts)
        except Exception:
            return ""

    def _ask(self, prompt: str, task_type: str = "chat") -> str:
        _stage("llm", "cevap için dil modeline soruluyor", task=str(task_type), chars=len(prompt or ""))
        chunks = []
        buffer = ""
        _spinner = activity(f"LLM: {task_type}")
        _spinner.start()
        _first_chunk = [True]
        try:
            for chunk in self.client.complete(prompt, system_prompt=self._system_prompt(task_type), task_type=task_type):
                heartbeat.pulse()
                if _first_chunk[0]:
                    _spinner.stop()
                    _first_chunk[0] = False
                chunks.append(chunk)
                if task_type == "chat" and False:
                    buffer += chunk
                    while " " in buffer or "\n" in buffer:
                        if " " in buffer:
                            word, buffer = buffer.split(" ", 1)
                            print(word + " ", end="", flush=True)
                        elif "\n" in buffer:
                            word, buffer = buffer.split("\n", 1)
                            print(word + "\n", end="", flush=True)
                    if buffer.endswith((".", "!", "?")):
                        print(buffer, end="", flush=True)
                        buffer = ""
                else:
                    self.on_token(chunk)
            if task_type == "chat" and buffer:
                u = prompt.strip().lower()
                b = buffer.strip().lower()
                if b != u and not u.endswith(b):
                    print(buffer, end="", flush=True)
                print()
            elif task_type == "chat":
                print()
            return "".join(chunks)
        except Exception as e:
            # hata yolunda da spinner durmalı: dönen spinner heartbeat'e nabız atar, sızarsa
            # hang bekçisi sonraki gerçek takılmayı göremez
            try:
                _spinner.stop()
            except Exception:
                pass
            from agent.client import QuotaExceeded
            from agent.method import _is_rate_limit_err
            if isinstance(e, QuotaExceeded) or _is_rate_limit_err(e):
                return self._ask_rate_limited(prompt, task_type)
            err_str = str(e).lower()
            if any(x in err_str for x in ["session", "oturum", "401", "403", "404", "limit", "quota", "exceeded"]):
                print(f"\n  ⚠ Oturum hatası: {e}. Yeni oturum açılıyor...")
                self.client.session_id = None
                self.client.create_session()
                try:
                    chunks = []
                    for chunk in self.client.complete(prompt, system_prompt=self._system_prompt(task_type), task_type=task_type):
                        chunks.append(chunk)
                        if task_type == "chat":
                            print(chunk, end="", flush=True)
                    if task_type == "chat":
                        print()
                    return "".join(chunks)
                except Exception as e2:
                    print(f"\n  ⚠ Yeni oturumda da hata: {e2}")
                    return ""
            else:
                import traceback, sys; traceback.print_exc(file=sys.stderr); print(f"\n  ⚠ API Hatası: {type(e).__name__}: {e!r}")
                return ""

    def _rate_sleep(self, seconds: float) -> None:
        """Hız limiti beklemesi (testte enjekte edilebilsin diye ayrı)."""
        import time
        time.sleep(seconds)

    def _ask_rate_limited(self, prompt: str, task_type: str, waits=(8, 16)) -> str:
        """LLM hız limiti: oturum SIFIRLAMADAN üstel bekleme + yeniden dene (traceback yok).
        Hâlâ limitteyse boş döner ve kullanıcıya ne yapacağını söyler."""
        from agent.client import QuotaExceeded
        from agent.method import _is_rate_limit_err
        for i, w in enumerate(waits, 1):
            self.on_info(f"⏳ LLM hız limiti — {w}s bekleniyor ({i}/{len(waits)})")
            self._rate_sleep(w)
            try:
                text = "".join(self.client.complete(prompt, system_prompt=self._system_prompt(task_type),
                                                    task_type=task_type))
                if task_type == "chat" and text:
                    print(text)
                return text
            except Exception as e2:
                if isinstance(e2, QuotaExceeded) or _is_rate_limit_err(e2):
                    continue
                print(f"\n  ⚠ API Hatası: {type(e2).__name__}: {e2}")
                return ""
        self.on_info("⏳ Hız limiti sürüyor — birkaç dakika bekleyip tekrar dene (art arda mesaj gönderme).")
        return ""

    def _ask_with_retry(self, prompt: str, retries: int = 2, task_type: str = "chat") -> str:
        for i in range(retries):
            raw = self._ask(prompt, task_type=task_type)
            if raw.strip():
                return raw
            self.on_info(f"  (boş yanıt, tekrar {i+1}/{retries})")
        return ""

    def _prepare_turn(self, user_message: str) -> str:
        """Tur önhazırlığı: context temizle + compaction + prompt mühendisi.
        (Erken-dönüşsüz, yan etkili; işlenmiş user_message'ı döndürür.)"""
        # Her yeni gorevde context'i temizle (eski cikti birikmesin)
        try:
            self.context.data["last_output"] = ""
            self.context.data["last_command"] = ""
            self.context.data["last_new_files"] = []
            self.context.data["last_error"] = ""
        except Exception:
            pass
        # Oturum özetleme: uzun konuşmada bağlamı sıkıştır (token + kirlilik)
        try:
            _hist = self._get_history()
            if self.compactor.should_compact(_hist):
                self.compactor.compact(self.client, self.memory, _hist, self.on_info)
        except Exception as _ce:
            self.on_info(f"(özetleme atlandı: {_ce})")
        # Prompt mühendisi: ham isteği düzgün forma sok, kullanıcıya bildir
        try:
            from agent import prompt_engineer
            _refined, _changed = prompt_engineer.refine(
                user_message, self.client, on_info=self.on_info,
                enabled=getattr(CONFIG, "prompt_refine", True),
            )
            if _changed and _refined:
                user_message = _refined
        except Exception as _pe:
            self.on_info(f"(prompt işleme atlandı: {_pe})")
        return user_message

    def run(self, user_message: str) -> str:
        self.stop_requested = False
        # Gunluk token butcesi doldu (LOS_DAILY_TOKENS): LLM cagirmadan dur. Hata ajani bozmaz.
        try:
            from agent import budget as _bd
            if _bd.exhausted():
                b = _bd.status()
                return (f"⛔ Gunluk token butcesi doldu ({b['used']}/{b['limit']}). "
                        "Yeni gorev baslatilmadi. Limiti arttir: /tasarruf <sayi> "
                        "ya da LOS_DAILY_TOKENS; butce gece 00:00 UTC'de sifirlanir.")
        except Exception:
            pass
        # Hızlı yol için ham/orijinal isteği sakla (prompt-engineer onu çok-satırlı
        # forma sokunca _try_oneshot guard'ları takılıyordu — orijinali kullan).
        self._original_message = (user_message or "").strip()
        user_message = self._prepare_turn(user_message)
        _stage("mesaj", "kullanıcıdan yeni mesaj geldi", preview=user_message, n=len(user_message))
        self.timeline.add("user", user_message)
        self.bus.emit("task_start", message=user_message)
        report = TaskReport(request=user_message)

        # ON TANIMLAR (NameError onlemi)
        analysis = None
        project = None

        # --- NIYET: özel niyetleri işle (None dönerse TASK'e düş) ---
        _disp = self._dispatch_intent(user_message)
        if _disp is not None:
            return _disp

        # --- ESKI KISA DEVRE (yedek, intent BUG_BOUNTY demediyse) ---
        return self._run_task(user_message, report)

    def _dispatch_intent(self, user_message: str):
        """Özel niyetleri (UI/RUN_COMMAND/BUG_BOUNTY/EVOLUTION/CHAT...) işle.
        Sonuç string'i döndürür; None = normal TASK akışına düş."""
        try:
            from agent.intent import classify_intent
            intent = classify_intent(user_message, client=self.client)
            self._last_intent = intent          # TASK gövdesi bunu okur
            _stage("niyet", "mesajın ne istediği LLM ile sınıflandırıldı", intent=str(intent))
            self.on_info(f"🎯 Niyet: {intent}")

            # UI komutlari: ekran temizle, cik, durdur
            if intent == "UI_COMMAND":
                return self._handle_ui_command(user_message)

            # Ozel: self-check komutu
            if "self-check" in user_message.lower() or "self check" in user_message.lower():
                from agent.preflight import run_preflight, format_preflight
                pres = run_preflight()
                return format_preflight(pres)

            # Ozel: self-upgrade (onayli)
            if "self-upgrade" in user_message.lower() or "self upgrade" in user_message.lower():
                from agent.selfupgrade import upgrade_all
                confirm = "uygula" in user_message.lower()
                return upgrade_all(self, confirm=confirm)

            # Duz shell komutu: LLM'e sokmadan DOGRUDAN calistir (token tasarrufu)
            if intent == "RUN_COMMAND":
                self.on_command(user_message)
                result = executor.run(user_message)
                out = result.output or ""
                self.on_output(out[:2000], result.ok)
                return ("✅ " if result.ok else "⚠ ") + (out[:500] or "(çıktı yok)")

            # Bug bounty: kisa devre
            if intent == "BUG_BOUNTY":
                return self._run_bugbounty_shortcut(user_message)

            # Evrim modu
            if intent == "EVOLUTION":
                import time as _te
                _t0 = _te.perf_counter()
                self.on_info("🧬 Evrim modu tespit edildi")
                _result = self._run_evolution(user_message)
                _dur = _te.perf_counter() - _t0
                self.on_info(f"⏱  Evrim suresi: {_dur:.1f}s")
                return _result

            # APPLY_PREVIOUS: agent'in SON urettigi komutu calistir
            if intent == "APPLY_PREVIOUS":
                self.on_info("📎 Onceki kodu uyguluyorum...")
                last_cmd = ""
                try:
                    last_cmd = self.context.data.get("last_block", "") or ""
                except Exception:
                    pass
                if not last_cmd:
                    try:
                        last_cmd = self.context.data.get("last_command", "") or ""
                    except Exception:
                        pass
                if not last_cmd or not last_cmd.strip():
                    return "⚠ Uygulanacak kod bulunamadi. Once bir gorev calistir."
                result = executor.run(last_cmd)
                result_output = result.output or ""
                if result_output:
                    self.on_output(result_output[:1000], result.ok)
                if not result.ok:
                    return f"⚠ Komut basarisiz: {result_output[:200]}"
                return "✅ Uygulandi."

            # CHAT ise burada bitir
            if intent == "CHAT":
                self.on_info("💬")
                history = self._get_history()
                full_prompt = user_message
                if history:
                    full_prompt = f"Onceki konusma gecmisi:\n{history}\n\nKullanici: {user_message}\nAsistan:"
                # AZ ÖNCE ÜRETİLEN ÇIKTI: 'sonucu ver/listele' deyince ajan komut yazip
                # susmasin; ürettiği dosyadaki veriyi DOĞRUDAN yanitlasin (grounding).
                # Alakaya bağlı: düz 'selam'a sonuç dökme.
                _out_ctx = self._recent_outputs_ctx() if self._wants_recent_output(user_message) else ""
                _out_block = ""
                if _out_ctx:
                    _out_block = ("[AZ ÖNCE ÜRETTİĞİN ÇIKTILAR] Aşağıda az önce oluşturduğun "
                                  "dosya(lar) var. Kullanıcı sonucu/listeyi istiyorsa BUNLARDAKİ "
                                  "veriyi DOĞRUDAN, okunur biçimde yaz; 'cat/dosyaya baktım' gibi "
                                  "KOMUT YAZMA, 'bakayım' deyip erteleme.\n" + _out_ctx + "\n\n")
                # Sohbette ic format sizmasin (gecmiste metodoloji JSON'u varsa taklit ediyordu)
                full_prompt = (self._identity_prefix()
                               + "[NOT] Normal, dogal Turkce konus. ASLA JSON, metodoloji, "
                                 "{\"domain\"...} veya kod blogu dondurme.\n\n" + _out_block + full_prompt)
                raw = self._ask(full_prompt, task_type="chat")
                if not raw or not raw.strip():
                    return "🤔 Bos yanit aldim."
                # Ham metodoloji/JSON sizdiysa (ilk { ve 'domain'/'steps') gosterme
                _rs = raw.strip()
                if _rs.startswith("{") and ('"domain"' in _rs or '"steps"' in _rs or "'domain'" in _rs):
                    return "Tam anlamadım, kısaca ne yapmamı istiyorsun? (örn. dosya oluştur, bir komut çalıştır, tarama yap)"
                # CHAT: kod blogu temizle
                import re as _re_chat
                raw = _re_chat.sub(r"[`]{3}[a-zA-Z]*\n?", "", raw)
                raw = _re_chat.sub(r"[`]{3}", "", raw)
                raw = raw.strip()
                _final = _final_clean(raw, user_message)
                # Renkli, sarmalanmis bas
                try:
                    from ui import thinking_display as _td
                    for _ln in _td._wrap(_final, prefix="  "):
                        print(_ln, flush=True)
                except Exception:
                    print(_final, flush=True)
                self._chat_printed = True   # main() ayni cevabi ikinci kez basmasin
                return _final

            # TASK ise asagi devam et
        except Exception as e:
            self.on_info(f"⚠ Niyet siniflandirmasi atlandi: {e}")
        return None

    def _try_learned_layer(self, user_message: str):
        """ÖĞRENME-KATMANI-ÖNCE: görev geçmişte çözülene çok benziyorsa LLM'e
        hiç gitmeden öğrenilen komutları DOĞRUDAN (güvenlik-kapılı) çalıştır.
        Sonuç string'i döndürür; emin değilse None (→ LLM yoluna düş)."""
        try:
            from agent.learned_router import find_learned_solution
            sol = find_learned_solution(user_message, min_score=0.7)
        except Exception:
            return None
        if not sol:
            return None
        _stage("yonlendirici", "benzer görev daha önce çözülmüş → LLM'e gitmeden öğrenilen komutlar", score=int(sol["score"] * 100))
        self.on_info(f"🧠 Öğrenilen katman (LLM'siz) — benzer geçmiş görev %{int(sol['score']*100)}: "
                     f"{sol['past_task'][:60]}")
        outs, ok_any = [], False
        for cmd in sol["commands"]:
            self.on_command(cmd)
            r = executor.run(cmd)
            o = (r.output or "")[:600]
            self.on_output(o, r.ok)
            outs.append(f"$ {cmd}\n{o}")
            from agent.learned_router import _output_looks_failed as _lf
            ok_any = ok_any or (r.ok and not _lf(o))
            if not r.ok and ("block" in (r.skipped or "") or "Yasak" in o):
                break
        if not ok_any:
            self.on_info("  · öğrenilen komutlar işe yaramadı → LLM yoluna geçiliyor")
            try:
                from agent import learned_router as _lr2; _lr2.record_outcome(sol["past_task"], ok=False)
            except Exception:
                pass
            return None
        try:
            from agent import learned_router as _lr; _lr.record(llm_free=True); _lr.record_outcome(sol["past_task"], ok=True)
        except Exception:
            pass
        return "🧠 Öğrenilen katmandan çözüldü (LLM kullanılmadı):\n\n" + "\n\n".join(outs)[:2000]

    def _try_oneshot(self, user_message: str):
        """BASİT/tek-adımlık iş için TEK LLM çağrısı: komut(lar)ı iste, çalıştır, doğrula.
        Başarırsa rapor döndürür (motora hiç gitmez); emin değilse/başarısızsa None
        (→ tam method motoruna düş). İçerik LİTERAL ele alınır (over-interpretation'ı keser).
        Güvenlik: her komut executor.run'dan (safety+classify_risk) geçer."""
        msg = (user_message or "").strip()
        if not msg or len(msg) > 250 or msg.endswith("?") or "\n" in msg:
            return None
        low = msg.lower()
        _verbs = ("oluştur", "olustur", "yaz", "çalıştır", "calistir", "kur", "sil",
                  "listele", "göster", "goster", "kopyala", "taşı", "tasi", "indir",
                  "ekle", "create", "write", "run", "list", "show", "make")
        if not any(v in low for v in _verbs):
            return None
        import re as _re
        self.on_info("⚡ Hızlı yol deneniyor (basit iş, tek çağrı)...")
        # AZ ÖNCE ÜRETİLEN ÇIKTI: 'listele/sırala/göster' gibi takip işleri SIFIRDAN
        # yeni görev sanılıp halüsinasyon yapmasın; var olan veriyi kullansın.
        # Alakaya bağlı: 'dosya oluştur X' gibi YENİ işe eski çıktı karışmasın.
        _out_ctx = self._recent_outputs_ctx() if self._wants_recent_output(user_message) else ""
        _out_block = ""
        if _out_ctx:
            _out_block = ("\n[AZ ÖNCE ÜRETTİĞİN ÇIKTILAR] Aşağıda az önce oluşturduğun dosya(lar) "
                          "var. Görev bunları listele/sırala/göster/özetle gibi bir TAKİP işiyse "
                          "YENİDEN veri çekme; bu dosyalardan oku ve istenen biçimde sun "
                          "(örn. `cat`, `sort`, `jq`).\n" + _out_ctx + "\n")
        prompt = (
            self._identity_prefix() +
            "Bu görevi yerine getirecek shell komut(lar)ını ver. KURALLAR:\n"
            "- İçerik/metin/parametre LİTERALDİR; anlamlı bir kelime olsa bile onu "
            "görev/araştırma konusu sanma, aynen kullan.\n"
            "- Görev az önce üretilen bir çıktıya atıfsa (listele/sırala/göster), "
            "SIFIRDAN veri çekme; aşağıdaki mevcut dosyalardan oku.\n" + _out_block +
            f"- Çalışma dizini: {CONFIG.work_dir} (göreli yol kullan, /tmp YOK).\n"
            f"- MCP isteniyorsa (ara/which YAPMA): cd {CONFIG.base_dir} && python -m tools.mcp_tools listele | oner <istek> | cagir <sunucu.arac> '<json>'\n"
            "- Cevabın SADECE tek ```bash ... ``` bloğu olsun; gerekirse birkaç komut.\n"
            "- Birkaç komutla YAPILAMAZSA sadece: YAPILAMAZ\n" +
            (f"- MCP işi: `cd {CONFIG.base_dir} && python -m tools.mcp_tools listele` | "
             "`... oner <istek>` | `... cagir <sunucu.arac> '<json>'` kullan; "
             "dosya/`which` ile mcp ARAMA.\n" if _re.search(r"\bmcp", low) else "") +
            "\nGÖREV: " + user_message
        )
        try:
            raw = self._ask(prompt, task_type="command")
        except Exception:
            return None
        if not raw or "YAPILAMAZ" in raw.upper()[:60]:
            self.on_info("  · hızlı yol: uygun değil → motora düşülüyor")
            return None
        # Bloğu esnek yakala: ```bash / ```sh / ```; satırbaşı opsiyonel.
        m = _re.search(r"```[a-zA-Z]*\s*\n?(.*?)```", raw, _re.DOTALL)
        block = m.group(1) if m else raw   # fence yoksa ham metni dene (tek komut olabilir)
        cmds = []
        for c in block.strip().splitlines():
            c = c.strip()
            # kabuk istem öneki ("$ ", "> ") ve dil etiketi/fence kalıntısı temizle
            c = _re.sub(r"^\s*(\$|>|#\s*!)\s+", "", c)
            if not c or c in ("```", "bash", "sh", "shell") or c.startswith("```"):
                continue
            if c.startswith("#") or c.upper() == "DONE":
                continue
            # prose satırı mı? (komut değil) -> hızlı yolu iptal et, motora bırak.
            # Kabuk işareti (operatör/yol/atama/tırnak) YOKSA ve cümle gibiyse prose say.
            has_shell = any(s in c for s in (">", "|", "&&", "/", "=", "'", '"', "$(", "`", " -"))
            looks_sentence = c.endswith((".", ":", "?")) or (len(c.split()) > 8)
            if looks_sentence and not has_shell:
                cmds = []
                break
            cmds.append(c)
        if not cmds or len(cmds) > 8:
            self.on_info("  · hızlı yol: net komut çıkmadı → motora düşülüyor")
            return None
        # HALÜSİNASYON KAPISI: kullanıcı az önceki sonucu istiyor (listele/sırala) ve
        # o çıktı dosyaları VARKEN, üretilen komutlar bu dosyaların HİÇBİRİNE değmiyorsa
        # LLM grounding'i yok saymış, alakasız komut uydurmuş demektir (gerçek kayıt:
        # 'uçuşları listele' -> `termux-battery-status | sort`, 200s hang). Çalıştırma, motora bırak.
        if self._wants_recent_output(user_message):
            _rof = self._recent_output_files()
            if _rof:
                _names = [p.name for p in _rof]
                _blob = " ".join(cmds)
                if not any(n in _blob for n in _names):
                    self.on_info("  · hızlı yol: komut üretilen çıktıya değmiyor "
                                 "(olası halüsinasyon) → motora düşülüyor")
                    return None
        outs, ran = [], []
        for cmd in cmds:
            r = executor.run(cmd)
            o = (r.output or "")[:600]
            self.on_command(cmd)
            self.on_output(o, r.ok)
            outs.append(f"$ {cmd}\n{o}")
            if r.skipped and ("block" in (r.skipped or "") or "yasak" in (r.skipped or "").lower()):
                return None   # güvenlik engeli -> motora bırak
            from agent.learned_router import _output_looks_failed as _lf
            if not r.ok or _lf(o):
                return None   # tek-atışta olmadı (çıkış kodu ya da çıktıdaki net hata) -> tam motora düş
            ran.append(cmd)
        # Öğren: bir dahaki sefere LLM'siz (learned_router replay'i yakalasın)
        try:
            from agent.strategy_memory import get_strategy
            get_strategy().record(user_message, ["tek-atış"], ran, success=True)
        except Exception:
            pass
        self.on_info("⚡ Tek-atış: 1 LLM çağrısıyla tamamlandı")
        self._distill_good()
        self._distill_end(failed=False)
        return "⚡ Tek-atış (1 LLM çağrısı) ile tamamlandı:\n\n" + "\n\n".join(outs)[:2000]

    def _run_task(self, user_message: str, report) -> str:
        """Damıtma sarmalayıcısı: begin -> gövde -> (hangi yoldan çıkarsa çıksın) etiketi kapat."""
        self._distill_begin()
        ok = False
        try:
            out = self._run_task_body(user_message, report)
            ok = True
            return out
        finally:
            self._distill_close_if_open(failed=not ok)

    def _run_task_body(self, user_message: str, report) -> str:
        """Normal TASK akışı (araç döngüsü). _dispatch_intent None dönünce çalışır."""
        intent = getattr(self, "_last_intent", "TASK")

        # ÖĞRENME-KATMANI-ÖNCE: bilinen bir işse LLM'e hiç gitme
        _learned = self._try_learned_layer(user_message)
        if _learned is not None:
            self._distill_good()
            self._distill_end(failed=False)
            return _learned
        # Öğrenilen katman çözemedi -> LLM yoluna gidiyoruz: metrik için say
        try:
            from agent import learned_router as _lr
            _lr.record(llm_free=False)
        except Exception:
            pass

        # --- ESKI KISA DEVRE (yedek, intent BUG_BOUNTY demediyse) ---
        if any(x in user_message.lower() for x in ["açık bul", "acik bul", "zafiyet testi", "sql injection testi", "xss testi", "güvenlik testi", "guvenlik testi", "bug bounty", "pentest"]):
            # begin_task acildi; kisa devre cikisinda etiketi kapat
            out = self._run_bugbounty_shortcut(user_message)
            self._distill_end(failed=False)
            return out

        # EVRIM MODU: intent.py zaten EVOLUTION/TASK ayrimini yapti.
        # Burada ikinci kez sormak GEREKSIZ ve ZARARLI (intent TASK dese bile evrim acilir).
        # Karar tek noktada: intent.py (classify_intent).
        _evolution_ran = False

        # --- SOHBET ---
        if intent != "TASK" and planner.is_chat_message(user_message, client=self.client):
            self.on_info("💬")
            history = self._get_history()
            full_prompt = user_message
            if history:
                full_prompt = f"Önceki konuşma geçmişi:\n{history}\n\nKullanıcı: {user_message}\nAsistan:"
            full_prompt = self._identity_prefix() + full_prompt
            raw = self._ask(full_prompt, task_type="chat")
            if not raw or not raw.strip():
                self._distill_end(failed=False)
                return "🤔 Boş yanıt aldım."
            self._distill_end(failed=False)
            _out = _final_clean(raw, user_message)
            _stage("cevap", "sohbet yanıtı hazır", preview=_out, out="metin", chars=len(_out or ""))
            return _out

        # --- GÖREV ---
        # Yeni gorev: evrim bayragini sifirla
        try:
            self.context.data["_task_evolved"] = False
        except Exception:
            pass

        # ═══ HIZLI YOL: basit/tek-adımlık iş -> 1 LLM çağrısı (yavaş motoru atla) ═══
        # Gerçek koşu bulgusu: "dosya oluştur içine X yaz" gibi düz işi motor 4 adıma
        # bölüp her adımda ayrı LLM çağrısı yapıyordu (yavaş + içeriği yanlış yorumluyordu).
        if intent == "TASK":
            # Hızlı yolu ORİJİNAL (ham) istekle dene — prompt-engineer refine'ı değil.
            _fast = self._try_oneshot(getattr(self, "_original_message", "") or user_message)
            if _fast is not None:
                return _fast

        # ═══ YENI: genel motoru dene (TASK icin) ═══
        # Basarisiz olursa eski akisa doner (fallback).
        if intent == "TASK":
            try:
                self.on_info("🧠 Genel motor deneniyor (expertise + MethodRunner)...")
                _res = self._run_with_method(user_message, target=None, recon=None)
                # Basarisizlik isareti: "⚠" ile basliyorsa veya bos ise eski akisa don
                _bad = (not _res) or (_res.lstrip().startswith("⚠"))
                if _bad:
                    self.on_info("⚠ Genel motor yetersiz, eski akisa donuluyor...")
                else:
                    # Etiket kalitesi: yalnız 'HÜKÜM: TAMAMLANDI' (doğrulanmış adımlar) good sayılır;
                    # KISMEN/hükümsüz çıktı 'unknown' kalır (kendi-beyanı eğitime girmesin).
                    if "HÜKÜM: TAMAMLANDI" in _res:
                        self._distill_good()
                    self._distill_end(failed=False)
                    return _res
            except Exception as _e:
                import traceback; traceback.print_exc()
                self.on_info(f"⚠ Genel motor hata: {_e} -> eski akisa donuluyor")

        # Method motoru yetmezse eski durum-makinesi döngüsü (legacy fallback)
        return self._legacy_task_loop(user_message, report)
