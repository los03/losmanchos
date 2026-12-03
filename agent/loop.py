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


_REPEAT_WORDS = ("aynisini", "aynısını", "tekrar yap", "tekrar calistir",
                 "tekrar çalıştır", "yeniden yap", "onceki gibi", "önceki gibi")


def is_repeat_request(user_message) -> bool:
    """Kullanıcı açıkça 'aynısını/tekrar yap' dediyse True (şablon SADECE o zaman)."""
    low = (user_message or "").lower()
    return any(w in low for w in _REPEAT_WORDS)


def extract_task_target(user_message) -> str:
    """Mesajdaki ilk URL/alan adı (şemasızsa http:// eklenir); yoksa ''."""
    import re as _re_task
    m = _re_task.search(r'(https?://[^\s]+|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', user_message or "")
    target = (m.group(1) if m else "").rstrip(".,;)")
    if target and not target.startswith("http"):
        target = "http://" + target
    return target


def cap_plan(plan, domain: str):
    """Plan adım sayısını domain'e göre sınırla (apk/web/android 4, diğer 2)."""
    limit = 4 if domain in ("apk", "web", "android") else 2
    return plan[:limit] if len(plan) > limit else plan


class AgentLoop(BugBountyMixin, EvolutionMixin, UIMixin):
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
            _sk = skillbook.index(getattr(self, "_original_message", "") or "")
            if _sk and '{skills}' not in SYSTEM_BASE:
                result += "\n\n" + _sk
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

        return (
            "[KIMLIK] Adin Losmanchos (kisaca Los). Termux'ta calisan OTONOM bir ajansin. "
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
                # Sohbette ic format sizmasin (gecmiste metodoloji JSON'u varsa taklit ediyordu)
                full_prompt = (self._identity_prefix()
                               + "[NOT] Normal, dogal Turkce konus. ASLA JSON, metodoloji, "
                                 "{\"domain\"...} veya kod blogu dondurme.\n\n" + full_prompt)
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
        prompt = (
            self._identity_prefix() +
            "Bu görevi yerine getirecek shell komut(lar)ını ver. KURALLAR:\n"
            "- İçerik/metin/parametre LİTERALDİR; anlamlı bir kelime olsa bile onu "
            "görev/araştırma konusu sanma, aynen kullan.\n"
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

    def _legacy_setup(self, user_message: str, report):
        """_legacy_task_loop hazırlığı: önceki çıktı, analiz, hızlı kontroller, plan.
        Döner: (state, project, task_target)."""
        state = TaskState(request=user_message)
        # Onceki gorevden kalan son cikti varsa yukle
        try:
            ctx_out = self.context.data.get("last_output", "") or ""
            if ctx_out:
                state.last_output = ctx_out[:2000]
                state.last_command = self.context.data.get("last_command", "")
                self.on_info(f"📎 Onceki komut hatirlandi: {state.last_command[:60]}")
        except Exception:
            pass
        self.on_info("🧠 Analiz ediliyor...")
        file_path = extract_file_path(user_message)
        _task_target = extract_task_target(user_message)
        
        project = None
        if file_path and Path(file_path).exists():
            self.on_info(f"📁 Proje oluşturuluyor: {Path(file_path).name}")
            project = create_project(Path(file_path).stem)
            dest = import_file(project, file_path)
            if dest:
                self.on_info(f"📋 Kopyalandı: {dest}")
                file_path = str(dest)
            self._current_project = project
        
        analysis = analyze(self.client, user_message, file_path=file_path)
        analysis_msg = format_analysis(analysis)
        if analysis_msg:
            self.on_info(analysis_msg)

        quick_results = run_checks(analysis) if analysis else []
        if quick_results:
            self.on_info("⚡ Hızlı kontroller:")
            for q in quick_results:
                if "not found" in q.get('output', '') or "command not found" in q.get('output', ''):
                    self.on_info(f"  ❌ Araç eksik: {q.get('command')}")
                else:
                    self.on_info(f"  ✅ {q.get('command')[:60]}")
                    if q.get('output'):
                        self.on_info(f"     → {q.get('output')[:100]}")

        report.analysis_goal = analysis.goal if analysis else ""
        report.quick_checks = quick_results
        state.quick_checks = quick_results
        if project:
            report.project_name = project["name"]

        self.on_info("📋 Plan çıkarılıyor...")
        # Sablon SADECE kullanici acikca "aynisini/tekrar yap" derse kullanilir.
        # Aksi halde LLM her seferinde sifirdan dusunsun (evrim modu gibi).
        tpl = self.templates.find_match(user_message) if is_repeat_request(user_message) else None
        if tpl:
            self.on_info(f"📋 Şablon (tekrar istegi): {tpl.get('name', '?')}")
            state.plan = self.templates.apply(tpl)
        else:
            state.plan = planner.generate_plan(self.client, user_message)

        if state.plan:
            # Domain'e gore plan adim sayisini sinirla
            state.plan = cap_plan(state.plan, analysis.domain if analysis else "genel")
            try:
                from ui import render
                render.plan(state.plan, current=0)
            except Exception:
                self.on_info("Plan:")
                for i, s in enumerate(state.plan, 1):
                    self.on_info(f"  {i}. {s}")
            self.session.save(current_task=user_message, plan=state.plan, current_step=0)
            self.timeline.add("plan", f"{len(state.plan)} adım")
        else:
            self.on_info("(plan yok, doğrudan başlıyorum)")
            state.plan = [f"Görevi çöz: {user_message}"]

        # TASK sirasinda history karistirmasin: sadece bu gorev konusulsun
        try:
            self.context.data["_task_mode"] = True
        except Exception:
            pass
        return state, project, _task_target

    def _legacy_task_loop(self, user_message: str, report) -> str:
        """Eski TASK akışı: expertise+MethodRunner yetmezse çalışan durum-makinesi
        araç döngüsü. (run()/_run_task bölme #5 — method motoru primer yoldur.)"""
        state, project, _task_target = self._legacy_setup(user_message, report)
        prompt = self._initial_prompt(state, project=project)
        empty_count = 0
        success = False

        # ═══ Dinamik adim limiti ═══
        _task_max = min(CONFIG.max_steps, CONFIG.task_base_steps)
        _stall = 0
        _last_sig = None
        _progress_made = False

        step = 0
        while step < _task_max:
            step += 1
            if self.stop_requested:
                self.on_info("⏹ Durduruldu")
                break

            state.current_step = step
            report.steps = step
            self.session.save(current_step=step)
            self.on_info(f"\n▸ Adım {step}/{_task_max}")

            try:
                raw = self._ask(prompt, task_type="command")
            except DeepSeekError as e:
                self.on_info(f"⚠ API: {e}")
                break

            # ═══ Ilerleme/durgunluk kontrolu ═══
            _sig = (raw or "")[:120]
            if _sig == _last_sig:
                _stall += 1
                if _stall >= CONFIG.stall_limit:
                    self.on_info(f"  🛑 {_stall} adim ilerleme yok, durduruluyor")
                    break
            else:
                _last_sig = _sig
                _stall = 0
                # Ilerleme var -> limit uzat (tavana kadar)
                if _progress_made and _task_max < CONFIG.max_steps:
                    _task_max = min(CONFIG.max_steps, _task_max + CONFIG.progress_extension)

            state.tokens_used += (len(raw) + len(prompt)) // 3
            report.tokens = state.tokens_used

            if not raw.strip():
                empty_count += 1
                self.on_info(f"  (boş yanıt {empty_count}/2)")
                if empty_count >= 2:
                    self.on_info("⚠ LLM boş yanıt, durdurdum")
                    break
                prompt = "Önceki yanıt boştu. Komut veya DONE yaz."
                continue
            empty_count = 0

            if state.tokens_used > CONFIG.token_budget:
                self.on_info("⚠ Token bütçesi aşıldı")
                break

            parsed = parser.classify(raw)
            self.on_info(f"  → {parsed.kind.value}")

            # === ARAÇ ÇAĞRI İŞLEME (yeni) ===
            try:
                _tool_call = parse_tool_call(raw)
            except Exception:
                _tool_call = None
            if _tool_call:
                prompt = self._lt_inline_tool(_tool_call)
                continue

            if parsed.kind == Kind.DONE:
                _act, _val = self._lt_done(state, report, user_message, _task_target)
                if _act == "return":
                    success = True
                    return _val
                prompt = _val
                continue

            if parsed.kind == Kind.CHAT:
                _act, _val = self._lt_chat(parsed, state, report, user_message)
                if _act == "return":
                    success = True
                    return _val
                prompt = _val
                continue

            if parsed.kind == Kind.MEMORY:
                self.memory.add_fact(parsed.content)
                self.on_info(f"🧠 Belleğe kaydedildi")
                prompt = self._continue_prompt(state, "Belleğe kaydedildi. Devam et.")
                continue

            if parsed.kind == Kind.TOOL:
                prompt = self._lt_tool(parsed, state)
                continue

            if parsed.kind == Kind.COMMAND:
                _act, _val = self._lt_command(parsed, state, report)
                if _act == "break":
                    break
                prompt = _val
                continue

            prompt = self._continue_prompt(state, "Devam et veya DONE yaz.")

        self.memory.add_episode(user_message, "incomplete")
        if not success:
            self.session.clear()
        report.finish()
        report.result = f"Tamamlanamadı ({state.current_step} adım)"
        self._distill_end(failed=not success)
        return "⚠ " + report.render()

    def _lt_inline_tool(self, _tool_call):
        """Legacy döngü: satır içi TOOL: çağrısını çalıştır; sonraki prompt'u döndürür."""
        _tname = _tool_call.get('name')
        _tkw = _tool_call.get('kwargs') or {}
        self.on_info(f"  🔧 Araç: {_tname}({list(_tkw.keys())})")
        try:
            _tool_result = execute_tool(_tname, _tkw)
        except Exception as _te:
            _tool_result = f"HATA: {_te}"
        self.on_output(str(_tool_result)[:800], True)
        try:
            self.context.data['last_tool'] = _tname
            self.context.data['last_tool_result'] = str(_tool_result)[:2000]
            self.context.save()
        except Exception:
            pass
        prompt = (
            f"Az önce şu aracı çalıştırdın:\nTOOL: {_tname}({_tkw})\n\n"
            f"Araç sonucu:\n{str(_tool_result)[:2000]}\n\n"
            f"Devam et. Başka araç gerekmiyorsa DONE yaz ve yaptıklarını kısaca özetle."
        )
        return prompt

    def _lt_done(self, state, report, user_message, _task_target):
        """Legacy döngü: DONE dalı. ("continue", prompt) | ("return", sonuç)."""
        try:
            self.context.data['last_assistant_msg'] = (state.last_output or '')[:2000]
            self.context.save()
        except Exception:
            pass
        if state.current_step < len(state.plan):
            next_step = state.plan[state.current_step] if state.current_step < len(state.plan) else "İşlemi tamamla"
            self.on_info(f"  ⚙️ Kod devreye giriyor: '{next_step}'")
            prompt = (
                f"Plan:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) + "\n\n"
                f"Şu anki adım: '{next_step}'. "
                f"Senden sadece bu adımı tamamlayacak KODU yazmanı istiyorum. "
                f"Kodu ```python ... ``` veya ```bash ... ``` içinde yaz, çalıştırma. "
                f"'Yapamam' deme, sadece kodu üret ve DONE yaz."
            )
            return ("continue", prompt)

        self.memory.add_episode(user_message, "success")
        self.session.clear()
        self.templates.save_template(user_message, state.plan)
        self.replay.save(user_message, state.plan, report.commands)
        self.stats.inc("tasks")
        self.stats.inc("completed")
        self.timeline.add("done", user_message[:80])
        self.bus.emit("task_done", message=user_message, report=report)
        report.finish()

        # Kapanis mesaji: genel (HTML degil, ilk 3 basarili quick_check)
        sonuc = "Tamamlandı."
        parts = []
        if report.quick_checks:
            for qc in report.quick_checks:
                if not qc.get('ok'):
                    continue
                out = (qc.get('output') or '').strip()
                if not out:
                    continue
                low = out.lower()
                if "<html" in low or "<!doctype" in low:
                    continue
                first = out.split("\n")[0].strip()[:100]
                if not first:
                    continue
                # JSON ciktilarini atla (anlamsiz)
                if first.startswith("{") or first.startswith("["):
                    continue
                parts.append(first)
        if parts:
            sonuc = " | ".join(parts[:3])
        elif state.last_ok and state.last_output:
            first = state.last_output.strip().split("\n")[0].strip()[:200]
            if first:
                sonuc = first

        # === YAPILANLARI ÖZETLE (yeni) ===
        try:
            _summary_prompt = (
                f"Kullanıcının isteği: {user_message}\n\n"
                f"Bu görevde {state.current_step} adım çalıştın. "
                f"Son komut: {state.last_command[:200] if state.last_command else '-'}\n"
                f"Son çıktı (kısaltılmış): {state.last_output[:500] if state.last_output else '-'}\n\n"
                f"Kullanıcıya 'şunu şunu yaptım' diye kısa, net, dürüst bir özet yaz. "
                f"Başarısız veya atlanan adım varsa açıkça belirt. En fazla 5 madde."
            )
            _sum_raw = self._ask(_summary_prompt, task_type="chat")
            if _sum_raw and _sum_raw.strip():
                sonuc = _sum_raw.strip()
        except Exception:
            pass
        # Özet: uzun metni düzgün sar (kesilmesin)
        try:
            from ui.render import report_box
            report_box(sonuc, title="📋 GÖREV ÖZETİ", bg="on grey11")
        except Exception:
            self.on_info(f"📌 {sonuc}")

        # Iterasyonlu oz elestiri (genel gorev: max 2 tur)
        try:
            _loop_log = self._iterative_improve(
                task_summary=sonuc,
                findings=(state.last_output or "")[:500],
                task_type="genel gorev",
                max_iter=5,
                target=_task_target,
            )
            if _loop_log:
                try:
                    from ui.render import report_box
                    report_box(_loop_log, title="🪞 ÖZ ELEŞTİRİ DÖNGÜSÜ", bg="on #0d1f0d")
                except Exception:
                    self.on_info(_loop_log)
        except Exception:
            pass

        self._distill_good()
        self._distill_end(failed=False)
        return ("return", sonuc)

    def _lt_chat(self, parsed, state, report, user_message):
        """Legacy döngü: CHAT dalı (halüsinasyon koruması, plan kapısı). ("continue", prompt) | ("return", rapor)."""
        # ═══ HALLUCINATION GUARD ═══
        # LLM "yaptım/değiştirdim/güncelledim" diyor ama tool çağrısı yok mu?
        _claim_words = ("düzenledim", "değiştirdim", "güncelledim",
                        "uyguladım", "yazdım", "ekledim", "kaydettim",
                        "düzelttim", "patchledim", "tamamladım",
                        "kurdum", "kurdum", "kuruldu", "yükledim",
                        "yüklendi", "güncellendi", "değişti",
                        "düzeltildi", "uygulandı", "yazıldı",
                        "eklendi", "kaydedildi")
        _content_lc = (parsed.content or "").lower()
        _has_claim = any(w in _content_lc for w in _claim_words)
        # Son 3 adımda gerçek bir edit/command tool çağrısı var mı?
        try:
            _recent_tools = getattr(state, "_recent_tools", [])
        except NameError:
            _recent_tools = []
        _recent_edits = [t for t in _recent_tools[-3:]
                         if t in ("self_edit", "self_edit_file", "write_file",
                                  "run_command", "apply_patch", "exec")]
        if _has_claim and not _recent_edits:
            self.on_info("  ⚠ LLM 'yaptım' dedi ama son adımlarda tool çağrısı yok — halüsinasyon olabilir")
            try:
                log.warning(f"Halüsinasyon tespit: {_content_lc[:200]}")
            except Exception:
                pass
            # Bir kez yeniden dene: gerçekten uygula veya açıkça 'yapmadım' de
            if not getattr(state, "_halluc_retry", False):
                state._halluc_retry = True
                self.on_info("  ↻ Gerçek uygulama için tekrar deneniyor...")
                prompt = (
                    "Önceki yanıtında bir değişiklik yaptığını iddia ettin "
                    "ama <self_edit>/<self_edit_file>/<run_command> çağrısı yoktu. "
                    "Ya GERÇEKTEN uygula (uygun tool çağrısını yap), "
                    "ya da açıkça 'yapmadım, sadece analiz ettim' diye belirt. "
                    "Yalan söyleme."
                )
                return ("continue", prompt)

        try:
            self.context.data['last_assistant_msg'] = (parsed.content or '')[:2000]
            self.context.save()
        except Exception:
            pass
        # LLM "yapamam" veya "calistiramam" derse zorla komut urettir
        cant_words = ["yapamam", "yerine getiremem", "yasal", "izin", "yetkilendirme",
                      "sorumluluk", "calistiramam", "goremiyorum", "erisemiyorum",
                      "yeteneğim yok", "yetkinligim yok", "komut calistirma"]
        if any(x in parsed.content.lower() for x in cant_words):
            self.on_info("  ⚠ LLM 'yapamam' dedi, kod devreye giriyor...")
            if state.current_step < len(state.plan):
                next_step = state.plan[state.current_step] if state.current_step < len(state.plan) else "İşlemi tamamla"
                prompt = (
                    f"Plan:\n" + "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) + "\n\n"
                    f"Şu anki adım: '{next_step}'. "
                    f"SADECE kod yaz (```python ... ``` veya ```bash ... ```). "
                    f"'Yapamam' deme. Kodu yaz ve DONE de."
                )
                return ("continue", prompt)

        # ── YENİ: Plan bitmemişse CHAT'i kabul etme ──
        if state.current_step <= len(state.plan):
            next_step = state.plan[state.current_step] if state.current_step < len(state.plan) else "Islemi tamamla"
            self.on_info(f"  \u26a0 LLM sohbet etti ama plan bitmedi ({state.current_step}/{len(state.plan)}). Komut isteniyor: '{next_step[:50]}'")
            prompt = self._continue_prompt(
                state,
                f"PLAN BITMEDI! Siraki adim: '{next_step}'. "
                f"SADECE ```bash ... ``` blogu yaz. Sohbet/aciklama YASAK. "
                f"Su ana kadar yapilanlari kullan, ayni isi tekrar yapma."
            )
            return ("continue", prompt)

        # Plan tamamlandi, gercekten bitir
        self.memory.add_episode(user_message, "success")
        self.session.clear()
        self.templates.save_template(user_message, state.plan)
        self.replay.save(user_message, state.plan, report.commands)
        self.stats.inc("tasks")
        self.stats.inc("completed")
        self.timeline.add("done", user_message[:80])
        self.bus.emit("task_done", message=user_message, report=report)
        self._distill_good()
        report.finish()
        cleaned = _final_clean(parsed.content)[:500]
        report.result = cleaned
        self.on_info(f"\n{cleaned}\n")
        self._distill_end(failed=False)
        return ("return", report.render())

    def _lt_tool(self, parsed, state):
        """Legacy döngü: TOOL dalı; sonraki prompt'u döndürür."""
        try:
            tool = parse_tool_call(parsed.content)
            if not tool:
                raise ValueError("Araç formatı çözülemedi")
            # Registry'den ara (liste ezber yok)
            from tools.registry import get_registry
            _reg = get_registry()
            _tool_name = tool['name']
            # ═══ recent_tools: araç çağrısını kaydet ═══
            if not hasattr(state, "_recent_tools"):
                state._recent_tools = []
            state._recent_tools.append(_tool_name)
            if len(state._recent_tools) > 20:
                state._recent_tools = state._recent_tools[-20:]
            _available = [t['name'] for t in _reg.list_tools()]
            if _tool_name not in _available:
                raise ValueError(
                    f"Bilinmeyen araç: {_tool_name}. "
                    f"Mevcut: {', '.join(_available[:10])}"
                )
            kwargs = tool.get('kwargs', {}) or {}
            self.on_info(f"🛠 Araç: {_tool_name}({list(kwargs.keys())})")
            _result = _reg.call(_tool_name, **kwargs)
            self.on_info(f"Sonuç: {str(_result)[:200]}")
            prompt = self._continue_prompt(
                state,
                f"Araç '{_tool_name}' sonucu:\n{str(_result)[:1500]}\n\nDevam et veya DONE."
            )
        except Exception as e:
            self.on_info(f"⚠ Araç çalıştırılamadı: {str(e)[:100]}")
            prompt = self._continue_prompt(state, f"Araç hatası: {e}. Başka yol dene veya DONE.")
        return prompt

    def _lt_command(self, parsed, state, report):
        """Legacy döngü: COMMAND dalı. ("continue", prompt) | ("break", None)."""
        cmd = parsed.content
        # ═══ recent_tools: komut çağrısını kaydet ═══
        if not hasattr(state, "_recent_tools"):
            state._recent_tools = []
        state._recent_tools.append("run_command")
        if len(state._recent_tools) > 20:
            state._recent_tools = state._recent_tools[-20:]

        h = hash(cmd)
        state.command_hashes[h] = state.command_hashes.get(h, 0) + 1
        if state.command_hashes[h] >= 3:
            self.on_info("⚠ Aynı komut 3 kez → durduruldu")
            return ("break", None)
        if "apktool d" in cmd and " -f" not in cmd:
            cmd = re.sub(r'\bapktool d\s+', 'apktool d -f ', cmd)

        self.on_command(cmd)
        self.timeline.add("cmd", cmd[:100])
        self.stats.record_command(cmd)
        self.bus.emit("command_start", command=cmd)

        result = executor.run(cmd)
        result_output = result.output or ""
        report.commands.append(cmd)
        report.backups += len(result.backups)
        state.last_command = cmd
        state.last_output = result_output or ""
        state.last_ok = result.ok
        state.last_exit_code = result.exit_code
        state.last_new_files = list(getattr(result, "new_files", []) or [])

        self.context.set_command(cmd, result_output, result.ok)
        self.trace.add(cmd, result_output, result.ok)
        self.bus.emit("command_end", command=cmd, ok=result.ok, output=result_output[:500])

        if result.skipped:
            self.on_info(f"⏭ Atlandı: {result.skipped}")
            prompt = self._continue_prompt(
                state, f"Komut atlandı: {result.skipped}. Alternatif dene veya DONE.")
            return ("continue", prompt)

        out_disp = result.truncated(30)
        if out_disp:
            # Cikti varsa basarili say (chafa/viu exit code yaniltici olabilir)
            _eff_ok = result.ok or (len(out_disp.strip()) > 100)
            self.on_output(out_disp, _eff_ok)

        if result.ok:
            if "_agent_script.py" in cmd or "_tmp.py" in cmd or cmd.strip().startswith("python3"):
                prompt = self._continue_prompt(
                    state,
                    f"Python test scripti çalıştırıldı. Çıktı:\n{result_output[:1500]}\n\n"
                    f"Lütfen bu çıktıyı bir güvenlik araştırmacısı gibi yorumla. "
                    f"Zafiyet var mı yok mu belirt ve DONE yaz."
                )
            else:
                # Basarili komut: aciklama YOK. Plan bittiyse DONE, bitmediyse sonraki adim.
                if state.current_step >= len(state.plan):
                    prompt = self._continue_prompt(
                        state,
                        "Son komut basarili ve plan tamamlandi. SADECE `DONE` yaz. "
                        "Aciklama/echo/ozet YASAK."
                    )
                else:
                    next_step = state.plan[state.current_step]
                    prompt = self._continue_prompt(
                        state,
                        f"Son komut basarili. Simdi planin sonraki adimini yap: '{next_step}'. "
                        f"SADECE o adimin komutunu yaz. DONE yazma (plan bitmedi)."
                    )
        else:
            self.memory.add_error(result_output[:300], command=cmd)
            report.errors += 1

            if "ModuleNotFoundError" in result_output or "No module named" in result_output:
                m = re.search(r"No module named '?([\w.\-]+)'?", result_output)
                from agent import pipguard as _pg
                _act, _det = _pg.decide(m.group(1), getattr(executor, "cwd", None)) if m else ("skip", "")
                if m and _act == "install":
                    missing_mod = _det
                    self.on_info(f"📦 Eksik kütüphane: {missing_mod}. Kuruluyor...")
                    install_result = executor.run(_pg.install_cmd(missing_mod), timeout=120)
                    if install_result.ok:
                        self.on_info(f"✅ {missing_mod} kuruldu. Tekrar deneniyor...")
                        result = executor.run(cmd)
                        result_output = result.output or ""
                        if result.ok:
                            prompt = self._continue_prompt(state, f"Çıktı: {result_output[:1500]}")
                            return ("continue", prompt)

            known = self.memory.lookup_solution(result_output)
            if known:
                self.on_info(f"💡 Bilinen çözüm: {known[:100]}")

            try:
                suggestion = reflector.reflect_on_failure(self.client, cmd, result_output[:1500])
                if suggestion:
                    self.on_info(f"🤔 {suggestion[:150]}")
            except Exception:
                pass

            _err_low = (result_output or "").lower()
            _hint = ""
            if "permission denied" in _err_low:
                _hint = ("IPUCU: Permission denied -> yazma yolu yanlis. "
                         "Termux'ta /tmp YAZILAMAZ; $PREFIX/tmp, ~/.cache "
                         "veya ~ kullan.")
            elif "no mirror" in _err_low or "mirror" in _err_low:
                _hint = ("IPUCU: Mirror secilmemis -> kullaniciya "
                         "'termux-change-repo calistir' de, DONE yaz.")
            elif "command not found" in _err_low or "not found" in _err_low:
                _hint = ("IPUCU: Komut yok -> once 'pkg install <paket>' "
                         "dene, sonra tekrar calistir.")
            elif "no such file" in _err_low:
                _hint = ("IPUCU: Dosya/dizin yok -> once 'mkdir -p' ile "
                         "olustur veya dogru yolu kullan.")
            prompt = self._continue_prompt(
                state,
                f"Komut HATA verdi. TAM hata:\n{result_output[:1500]}\n\n"
                f"{_hint}\n"
                f"DUZELT: ayni isi yapacak TAM ve gecerli bir bash blogu yaz. "
                f"Basarili olursa DONE yaz."
            )
        return ("continue", prompt)

    def _initial_prompt(self, state: TaskState, project: dict = None) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        project_info = ""
        if project:
            project_info = f"\n\n## PROJE BİLGİSİ\n- Proje dizini: {project['path']}\n- Kaynak dosya: {project['source']}\n"
        # Calisma dizini (LLM mutlak yol kullansin)
        try:
            project_info += f"\n## CALISMA DIZINI (cwd): {CONFIG.work_dir}\n"
            project_info += f"## Ajanin kendi kodu: {CONFIG.base_dir}\n"
            try:
                from agent.context_pack import for_task
                _pack = for_task(state.request, budget_chars=1200)
                if _pack:
                    project_info += "\n" + _pack + "\n"
            except Exception:
                pass
            # Onceki asistan mesaji (secenek baglami icin)
            last_asst = self.context.data.get("last_assistant_msg", "")
            if last_asst:
                project_info += f"\n## ONCEKI ASISTAN MESAJI (baglam - secenek varsa)\n{last_asst[:1500]}\n"
        except Exception:
            pass
        return (
            f"Kullanıcı isteği: {state.request}\n\n"
            f"Plan:\n{plan_txt}{project_info}\n\n"
            f"GOREV: Istegi yerine getirecek SHELL KOMUTUNU tek ```bash blogu icinde yaz.\n"
            f"KURALLAR:\n"
            f"- SADECE ```bash ... ``` blogu yaz. Baska hicbir sey yazma.\n"
            f"- 'Öneri:', 'TASK', 'Ancak', 'Sorun', 'Düşünce', 'Yapılacak:' gibi ACIKLAMA/dusunce YASAK.\n"
            f"- Kullaniciya sorma, kendin karar ver.\n"
            f"- Once mevcut durumu kontrol et (test -f, command -v vb.), sonra degisikligi yap.\n"
            f"- Termux ayarlari icin DOGRU dosyayi sec:\n"
            f"  * Renkler (background, foreground, cursor, color0..15) -> ~/.termux/colors.properties (HEX: #000000, #8B0000)\n"
            f"  * fontsize, extra-keys, cursor-style, fullscreen -> ~/.termux/termux.properties\n"
            f"  * termux.properties'e ASLA background/foreground YAZMA; colors.properties'e ASLA fontsize YAZMA.\n"
            f"- Her komut blogunda SADECE O ANDAKI ADIMI yap. Plan birden fazla adimsa, ilk komutta sadece 1. adimi yap, DONE yazma.\n"
            f"- termux-reload-settings'i her degisiklikten sonra calistir.\n"
            f"- termux-notification / termux-battery-status / termux-camera-photo / termux-location / termux-toast / termux-vibrate gibi termux-* komutlari KULLANMADAN ONCE kontrol et:\n"
            f"  * `pm list packages | grep com.termux.api` -> cikti BOSSA 'Termux:API' uygulamasi YOK.\n"
            f"  * Bu durumda komutu DENEME. Kullaniciya KISA bir mesaj yaz (URL YAZMA):\n"
            f"    'Termux:API uygulamasi kurulu degil. F-Droid veya Play Store'dan Termux:API uygulamasini kurmalisin. pkg install termux-api sadece komutlari kurar, uygulamayi kurmaz.'\n"
            f"  * URL/link YAZMA; DeepSeek URL'leri otomatik cekmeye calisir ve cevap kirlenir.\n"
            f"  * Cikti VARSA termux-* komutunu normal kullan (5s icinde cevap gelir).\n"
            f"- ANSI escape (\\033[...) veya 'clear' ile kandirma YASAK.\n"
            f"- Is bittiyse (yapilacak bir sey yoksa) sadece DONE yaz.\n\n"
            f"## ARAC CAGIRMA (TOOL)\n"
            f"Mevcut araclari kullanmak icin:\n"
            f"```\n"
            f'TOOL: arac_adi({{"param": "deger"}})\n'
            f"```\n"
            f"Ornekler:\n"
            f'- GitHub arama: TOOL: github_search({{"query": "stock analysis python"}})\n'
            f'- README oku: TOOL: github_readme({{"repo": "ranaroussi/yfinance"}})\n'
            f'- Depoyu indir: TOOL: fetch_repo({{"repo": "ranaroussi/yfinance", "target_name": "yfinance"}})\n'
            f"\n"
            f"NOT: bash blogu YERINE TOOL kullan. Arac mevcutsa bash ile tekrar yazma."
        )

    def _continue_prompt(self, state: TaskState, feedback: str, project: dict = None) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        # Gecmis hatalar + cozumler
        _mem_block = ""
        try:
            _errs = self.memory.data.get("errors", [])[-3:]
            if _errs:
                _lines = ["\n## GECMIS HATALAR (tekrar etme)"]
                for e in _errs:
                    _err = (e.get("error", "") or "")[:120]
                    _sol = (e.get("solution", "") or "")[:120]
                    _cnt = e.get("occurrences", 1)
                    _lines.append(f"- [{_cnt}x] {_err}")
                    if _sol:
                        _lines.append(f"  COZUM: {_sol}")
                _mem_block = "\n".join(_lines) + "\n"
        except Exception:
            pass
        # Onceki asistan mesajini baglam olarak ekle
        _ctx_block = ""
        try:
            _last = self.context.data.get("last_assistant_msg", "")
            if _last:
                _ctx_block = f"\n## ONCEKI ASISTAN MESAJI (baglam)\n{_last[:1500]}\n"
        except Exception:
            pass

        # ── Ilk adim (henuz komut yok) -> kisa prompt ──
        if not state.last_command:
            return (
                f"Plan:\n{plan_txt}\n\n"
                f"Adim {state.current_step + 1}.\n"
                f"{feedback}\n\n"
                f"## cwd: {CONFIG.work_dir}\n\n"
                f"{_mem_block}"
                f"SADECE ```bash ... ``` blogu yaz. Mevcut araclari kullan."
            )
        # ── Plan bitti + basarili -> sadece DONE ──
        if state.last_ok and state.current_step >= len(state.plan):
            return "Plan tamamlandi ve son komut basarili. SADECE DONE yaz." + (_mem_block or "") + (_mem_block or "")

        # ── BASARISIZ komut sonrasi KISA prompt (LLM bogulmasin) ──
        if not state.last_ok and state.last_command:
            return (
                f"Plan:\n{plan_txt}\n\n"
                f"Adım {state.current_step + 1}.\n"
                f"{feedback}\n\n"
                f"## BASARISIZ KOMUT: {state.last_command[:200]}\n"
                f"## HATA: {(state.last_output or '')[:400]}\n\n"
                f"## cwd: {CONFIG.work_dir}\n\n"
                f"{_mem_block}"
                f"KURALLAR:\n"
                f"- SADECE ```bash ... ``` blogu yaz.\n"
                f"- Mevcut araclari kullan (qrcode, curl, python3, find, ls).\n"
                f"- Farkli bir yol dene.\n"
                f"- Is bittiyse DONE yaz."
            )

        # ── Onceki komut ciktisi + exit code + degisen dosyalar ──
        parts = []

        if state.last_command:
            parts.append(f"## SON KOMUT\n```bash\n{state.last_command[:500]}\n```")

        exit_code = getattr(state, "last_exit_code", 0)
        ok_str = "BASARILI" if state.last_ok else "HATA"
        parts.append(f"## SON KOMUT DURUMU: {ok_str} (exit_code={exit_code})")

        last_out = state.last_output or ""
        if last_out:
            # Kisalt: ilk 700 + son 700 (toplam max 1500 char)
            if len(last_out) > 1500:
                last_out = last_out[:700] + "\n... (kirpildi) ...\n" + last_out[-700:]
            parts.append(f"## SON KOMUT CIKTISI\n```\n{last_out}\n```")

        new_files = getattr(state, "last_new_files", []) or []
        if new_files:
            lines = ["## SON KOMUTTA OLUSAN/DEGISEN DOSYALAR"]
            for nf in new_files[:10]:
                path = nf.get("path", "?")
                size = nf.get("size", 0)
                ftype = nf.get("type", "?")[:80]
                lines.append(f"- {path} ({size} byte) — {ftype}")
            parts.append("\n".join(lines))

        # Hizli kontrol sonuclari (gercek veri)
        quick = getattr(state, "quick_checks", []) or []
        if quick:
            lines = ["## HIZLI KONTROL SONUCLARI (gercek veri - kullan)"]
            for qc in quick:
                if qc.get("ok") and qc.get("output"):
                    cmd = qc.get("command", "")[:60]
                    out = qc.get("output", "").strip()[:200]
                    lines.append(f"- {cmd} → {out}")
            if len(lines) > 1:
                parts.append("\n".join(lines))

        # Son komut basarisizsa alternatif oner
        if not state.last_ok and state.last_command:
            parts.append("## SON KOMUT BASARISIZ. Farkli bir yol dene (pip, python3, curl, wget, vb.).")
        # Calisma dizini bilgisi (LLM mutlak yol kullansin)
        try:
            parts.append(f"## CALISMA DIZINI (cwd): {CONFIG.work_dir}")
        except Exception:
            pass

        if _mem_block:
            parts.append(_mem_block)
        if _mem_block:
            parts.append(_mem_block)
        context_block = "\n\n".join(parts)

        return (
            f"Plan:\n{plan_txt}\n\n"
            f"Adım {state.current_step + 1}.\n"
            f"{feedback}\n\n"
            f"{context_block}\n\n"
            f"KURALLAR (MUTLAK):\n"
            f"- Cevabin SADECE ```bash ... ``` blogu veya tek kelime DONE olsun.\n"
            f"- 'Öneri:', 'Sorun', 'Ancak', 'Düşünce', aciklama cumlesi YASAK.\n"
            f"- Son komut ciktisi varsa onu KULLAN, sifirdan placeholder yazma.\n"
            f"- Termux ayari icin ~/.termux/ + termux-reload-settings; ANSI/clear YASAK.\n"
            f"- Is bittiyse sadece DONE yaz.\n"
            f"- SON KOMUT BASARILIYSA (exit 0, cikti var) DONE yaz. Ekstra dogrulama/ls/pwd/cat YAPMA.\n"
            f"- Kullanici 'dogrula' demedikce kontrol komutu yazma.\n"
            f"- Sadece son komut HATA verdiyse duzeltme komutu yaz."
        )
