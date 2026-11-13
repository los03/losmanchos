import logging
import re
from dataclasses import dataclass, field
from typing import List, Optional, Callable

from config import CONFIG
from agent.client import DeepSeekClient, DeepSeekError
from agent import executor, parser, memory as mem_mod, planner, reflector
from agent.parser import Kind
from agent.report import TaskReport
from agent.session import get_session
from agent.context import get_context
from agent.templates import get_templates
from agent.timeline import get_timeline
from agent.replay import get_replay
from agent.lang import detect_lang
from tools.stats import get_stats
from agent.tools import parse_tool_call, execute_tool
from agent.events import get_bus
from tools.traceback import get_trace
from agent.analyzer import analyze, format_analysis
from agent.quickcheck import run_checks, summarize_results, all_ok
from agent.plugins import load_plugins

log = logging.getLogger("los.loop")


SYSTEM_BASE = """Sen {name}'sın. {tone} tonda konuşan bir Termux ajanısın.

## ORTAM
- Android + Termux (root YOK)
- Çalışma dizini: {work_dir}

## BAĞLAM
{context}

## CEVAP FORMATI
- KOMUT: SADECE ```bash bloğu içinde komut
- SOHBET: Normal Türkçe (kod bloğu YOK)
- BELLEK: "MEMORY: <bilgi>"
- BİTTİ: SADECE "DONE"

## KURALLAR
- Kullanıcı selam/sohbet ediyorsa SADECE sohbet cevabı ver
- Kullanıcı iş istiyorsa ```bash bloğu içinde komut yaz
- Hata alırsan alternatif üret
- Tüm iş bitince DONE yaz
- Cevabın sonuna FINISHED/[END] EKLEME
- Dosya içine yazma isteği varsa `touch` DEĞİL `cat > dosya <<EOF ... EOF` kullan

{brain}
"""


_TAIL_RE = re.compile(
    r'\s*(?:FINISHED|\[END\]|<END>|DONE\b|\[DONE\]|\[BİTTİ\]).*$',
    re.IGNORECASE | re.DOTALL,
)


def _final_clean(text: str) -> str:
    if not text:
        return text
    return _TAIL_RE.sub('', text.strip()).strip()


@dataclass
class TaskState:
    request: str
    plan: List[str] = field(default_factory=list)
    current_step: int = 0
    tokens_used: int = 0
    command_hashes: dict = field(default_factory=dict)


class AgentLoop:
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
        self.stop_requested = False

    def _system_prompt(self) -> str:
        return SYSTEM_BASE.format(
            name=CONFIG.personality_name,
            tone=CONFIG.personality_tone,
            work_dir=CONFIG.work_dir,
            context=self.context.summary(),
            brain=self.memory.summary(),
        )

    def _ask(self, prompt: str, task_type: str = "chat") -> str:
        chunks = []
        for chunk in self.client.complete(
            prompt, system_prompt=self._system_prompt(), task_type=task_type
        ):
            chunks.append(chunk)
        raw = "".join(chunks)
        cleaned = _final_clean(raw)
        if cleaned:
            self.on_token(cleaned)
            print()
        return raw

    def _ask_with_retry(self, prompt: str, retries: int = 2, task_type: str = "chat") -> str:
        for i in range(retries):
            raw = self._ask(prompt, task_type=task_type)
            if raw.strip():
                return raw
            self.on_info(f"  (boş yanıt, tekrar {i+1}/{retries})")
        return ""

    def run(self, user_message: str) -> str:
        self.stop_requested = False
        self.stats.inc("messages")
        self.timeline.add("user", user_message)
        self.bus.emit("task_start", message=user_message)
        self.stats.inc("messages")
        self.timeline.add("user", user_message)
        self.bus.emit("task_start", message=user_message)
        self.stats.inc("messages")
        self.timeline.add("user", user_message)
        self.bus.emit("task_start", message=user_message)
        report = TaskReport(request=user_message)

        is_chat = planner.is_chat_message(user_message, client=self.client)

        if is_chat:
            self.on_info("💬")
            try:
                raw = self._ask_with_retry(user_message, task_type="chat")
            except DeepSeekError as e:
                if "rate" in str(e).lower() or "sık" in str(e).lower():
                    return "⏱ Rate limit — biraz bekle, tekrar sor."
                return f"❌ API hatası: {e}"
            if not raw.strip():
                return "🤔 Boş yanıt, tekrar sorar mısın?"
            parsed = parser.classify(raw)
            if parsed.kind == Kind.CHAT:
                return _final_clean(parsed.content)
            return _final_clean(raw)

        state = TaskState(request=user_message)

        # LLM tabanlı analiz (chat değilse)
        if not is_chat:
            self.on_info("🧠 Analiz ediliyor...")
            analysis = analyze(self.client, user_message)
            analysis_msg = format_analysis(analysis)
            if analysis_msg:
                self.on_info(analysis_msg)
        else:
            analysis = None

        # Hızlı kontroller
        quick_results = run_checks(analysis) if analysis else []
        if quick_results:
            self.on_info("⚡ Hızlı kontroller:")
            self.on_info(summarize_results(quick_results))

        # Rapor için sakla
        report.analysis_goal = analysis.goal if analysis else ""
        report.quick_checks = quick_results

        self.on_info("📋 Plan çıkarılıyor...")

        # Şablon eşleşmesi
        tpl = self.templates.find_match(user_message)
        if tpl:
            self.on_info(f"📋 Şablon: {tpl.get('name', '?')} (kullanım: {tpl.get('uses', 1)})")
            state.plan = self.templates.apply(tpl)
        else:
            state.plan = planner.generate_plan(self.client, user_message)

        if state.plan:
            try:
                from ui import render
                render.plan(state.plan, current=0)
            except Exception:
                self.on_info("Plan:")
                for i, s in enumerate(state.plan, 1):
                    self.on_info(f"  {i}. {s}")
            self.session.save(current_task=user_message, plan=state.plan, current_step=0)
            self.timeline.add("plan", f"{len(state.plan)} adım")
            self.timeline.add("plan", f"{len(state.plan)} adım")
            self.timeline.add("plan", f"{len(state.plan)} adım")
        else:
            self.on_info("(plan yok, doğrudan başlıyorum)")

        prompt = self._initial_prompt(state)
        empty_count = 0
        success = False

        for step in range(1, CONFIG.max_steps + 1):
            if self.stop_requested:
                self.on_info("⏹ Durduruldu")
                break

            state.current_step = step
            report.steps = step
            self.session.save(current_step=step)
            self.on_info(f"\n▸ Adım {step}/{CONFIG.max_steps}")

            try:
                raw = self._ask(prompt, task_type="command")
            except DeepSeekError as e:
                self.on_info(f"⚠ API: {e}")
                break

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

            if parsed.kind == Kind.DONE:
                self.memory.add_episode(user_message, "success")
                self.session.clear()
                self.templates.save_template(user_message, state.plan)
                self.replay.save(user_message, state.plan, report.commands)
                self.stats.inc("tasks"); self.stats.inc("completed")
                self.timeline.add("done", user_message[:80])
                self.bus.emit("task_done", message=user_message, report=report)
                success = True
                report.finish()
                report.result = "Tamamlandı"
                rendered = report.render()
                try:
                    from ui import render
                    render.report(rendered)
                except Exception:
                    pass
                return rendered

            if parsed.kind == Kind.CHAT:
                self.memory.add_episode(user_message, "success")
                self.session.clear()
                self.templates.save_template(user_message, state.plan)
                success = True
                report.finish()
                cleaned = _final_clean(parsed.content)[:500]
                report.result = cleaned
                self.on_info(f"\n{cleaned}\n")
                return report.render()

            if parsed.kind == Kind.MEMORY:
                self.memory.add_fact(parsed.content)
                self.on_info(f"🧠 Belleğe kaydedildi")
                prompt = self._continue_prompt(state, "Belleğe kaydedildi. Devam et.")
                continue

            if parsed.kind == Kind.TOOL:
                tool = parse_tool_call(parsed.content)
                if tool:
                    self.on_info(f"🔧 Tool: {tool['name']}")
                    result = execute_tool(tool['name'], tool['kwargs'])
                    self.on_info(result[:200])
                    self.timeline.add("ok", f"tool:{tool['name']}")
                    prompt = self._continue_prompt(state, f"Tool sonucu:\n{result[:200]}\n\nDevam et veya DONE.")
                else:
                    prompt = self._continue_prompt(state, "Tool formatı hatalı. Tekrar dene.")
                continue

            if parsed.kind == Kind.COMMAND:
                h = hash(parsed.content)
                state.command_hashes[h] = state.command_hashes.get(h, 0) + 1
                if state.command_hashes[h] >= 3:
                    self.on_info("⚠ Aynı komut 3 kez → durduruldu")
                    break

                try:
                    from ui import render
                    render.command(parsed.content)
                except Exception:
                    self.on_command(parsed.content)
                self.timeline.add("cmd", parsed.content[:100])
                self.bus.emit("command_start", command=parsed.content)
                self.stats.record_command(parsed.content)
                result = executor.run(parsed.content)
                report.commands.append(parsed.content)
                report.backups += len(result.backups)

                # Bağlam güncelle
                self.context.set_command(parsed.content, result.output, result.ok)
                self.trace.add(parsed.content, result.output, result.ok)
                self.bus.emit("command_end", command=parsed.content, ok=result.ok, output=result.output[:500])

                if result.skipped:
                    self.on_info(f"⏭ Atlandı: {result.skipped}")
                    prompt = self._continue_prompt(
                        state, f"Komut atlandı: {result.skipped}. Alternatif dene veya DONE.")
                    continue

                out_disp = result.truncated(30)
                if out_disp:
                    self.on_output(out_disp, result.ok)

                if result.ok:
                    if any(x in parsed.content for x in (
                        "mkdir", "cat >", "apktool", "zipalign",
                        "apksigner", "cp ", "mv ", "touch"
                    )):
                        try:
                            verification = reflector.self_critique(
                                self.client, parsed.content, result.output[:1500])
                            if verification:
                                self.on_info(f"🔍 Doğrulama: {verification[:100]}")
                                vresult = executor.run(verification)
                                if vresult.output:
                                    self.on_info(vresult.truncated(15))
                        except Exception:
                            pass

                    prompt = self._continue_prompt(
                        state,
                        f"Komut başarılı. Çıktı:\n{result.truncated(40)}\n\n"
                        "SADECE şunlardan birini yaz:\n"
                        "- Görev bittiyse: DONE\n"
                        "- Devam gerekiyorsa: ```bash bloğu\n"
                        "Sohbet/açıklama YASAK.")
                else:
                    self.memory.add_error(result.output[:300])
                    report.errors += 1

                    known = self.memory.lookup_solution(result.output)
                    if known:
                        self.on_info(f"💡 Bilinen çözüm: {known[:100]}")

                    try:
                        suggestion = reflector.reflect_on_failure(
                            self.client, parsed.content, result.output[:1500])
                        if suggestion:
                            self.on_info(f"🤔 {suggestion[:150]}")
                    except Exception:
                        pass

                    prompt = self._continue_prompt(
                        state, f"HATA:\n{result.truncated(40)}\n\nDüzelt veya DONE.")
                continue

            prompt = self._continue_prompt(state, "Devam et veya DONE yaz.")

        self.memory.add_episode(user_message, "incomplete")
        if not success:
            self.session.clear()
        report.finish()
        report.result = f"Tamamlanamadı ({state.current_step} adım)"
        return "⚠ " + report.render()

    def _initial_prompt(self, state: TaskState) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        return (
            f"Kullanıcı isteği: {state.request}\n\n"
            f"Plan:\n{plan_txt}\n\n"
            f"İlk adımı uygula. Komut bloğu veya DONE yaz."
        )

    def _continue_prompt(self, state: TaskState, feedback: str) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        return (
            f"Plan:\n{plan_txt}\n\n"
            f"Adım {state.current_step + 1}.\n"
            f"{feedback}"
        )
