import logging
from pathlib import Path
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
from agent import safety
from tools.websearch import search, format_results
from agent.events import get_bus
from tools.traceback import get_trace
from agent.analyzer import analyze, format_analysis, extract_file_path
from agent.bugbounty import is_bugbounty_message, build_context, format_context as bb_format
from tools.project import create_project, import_file
from agent.quickcheck import run_checks, summarize_results, all_ok
from agent.plugins import load_plugins

log = logging.getLogger("los.loop")


SYSTEM_BASE = """Sen {name}'sın. {tone} tonda konuşan bir Termux ajanısın.

## ORTAM
- Android + Termux (root YOK)
- Çalışma dizini: {work_dir}

## BAĞLAM
{context}

## KURALLAR
- Kullanıcı sadece sohbet ediyorsa (selam, nasılsın, kimsin vb.), normal Türkçe cevap ver.
- Kullanıcı bir iş istiyorsa, SADECE ```bash bloğu içinde komut yaz.
- Görev bittiyse SADECE "DONE" yaz.
- "TOOL:" veya "web_search" gibi ifadeler KULLANMA. Sadece bash komutu yaz.
- Cevabın sonuna FINISHED, [END] gibi işaretler EKLEME.

{brain}
"""


_TAIL_RE = re.compile(
    r'\s*(?:FINISHED|\[END\]|<END>|DONE\b|\[DONE\]|\[BİTTİ\]).*$',
    re.IGNORECASE | re.DOTALL,
)

def _final_clean(text: str, user_msg: str = "") -> str:
    if not text:
        return text
    t = text.strip()
    
    # 1. FINISHED vb. etiketleri sil
    t = _TAIL_RE.sub('', t)
    
    # 2. Kullanıcının son mesajını cevabın sonundan temizle (ör: "olabilirim?Selam")
    if user_msg:
        u = user_msg.strip()
        if len(u.split()) <= 2: # Sadece kısa mesajlar için
            if t.lower().endswith(u.lower()):
                idx = t.lower().rfind(u.lower())
                if idx > 0 and t[idx-1] in "?.!":
                    t = t[:idx].strip()
                    
    # 3. Genel tek kelime sızıntısı (ör: "?Selam")
    m = re.search(r'([?.!])\s*([A-ZÇĞİÖŞÜ][a-zçğıöşü]+)$', t)
    if m:
        t = t[:m.start(1)+1]
        
    return t.strip()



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
        self._current_project = None

    def _system_prompt(self) -> str:
        return SYSTEM_BASE.format(
            name=CONFIG.personality_name,
            tone=CONFIG.personality_tone,
            work_dir=CONFIG.work_dir,
            context=self.context.summary(),
            brain=self.memory.summary(),
        )

    def _get_history(self) -> str:
        # API zaten geçmişi tutuyor, manuel çekmeye gerek yok (hata önleme)
        return ""

    def _ask(self, prompt: str, task_type: str = "chat") -> str:
        chunks = []
        buffer = ""
        try:
            for chunk in self.client.complete(prompt, system_prompt=self._system_prompt(), task_type=task_type):
                chunks.append(chunk)
                if task_type == "chat":
                    buffer += chunk
                    # Kelime kelime akıt (sadece boşluk veya noktalama görünce yazdır)
                    while " " in buffer or "\n" in buffer:
                        # İlk boşluğa kadar olan kısmı al
                        if " " in buffer:
                            word, buffer = buffer.split(" ", 1)
                            print(word + " ", end="", flush=True)
                        elif "\n" in buffer:
                            word, buffer = buffer.split("\n", 1)
                            print(word + "\n", end="", flush=True)
                    
                    # Noktalama işaretiyle bitiyorsa hemen yazdır
                    if buffer.endswith((".", "!", "?")):
                        print(buffer, end="", flush=True)
                        buffer = ""
                else:
                    self.on_token(chunk)
                    
            # Cevap bittiğinde buffer'da kalan son kelimeyi temizle
            if task_type == "chat" and buffer:
                # Eğer buffer'daki kelime kullanıcının mesajıyla aynıysa sil
                u = prompt.strip().lower()
                b = buffer.strip().lower()
                if b != u and not u.endswith(b):
                    print(buffer, end="", flush=True)
                print() # Alt satıra geç
            elif task_type == "chat":
                print()

            return "".join(chunks)
        except Exception as e:
            print(f"\n  ⚠ API Hatası: {e}")
            return ""

    def _ask_with_retry(self, prompt: str, retries: int = 2, task_type: str = "chat") -> str:
        for i in range(retries):
            raw = self._ask(prompt, task_type=task_type)
            if raw.strip():
                return raw
            self.on_info(f"  (boş yanıt, tekrar {i+1}/{retries})")
        return ""

    def run(self, user_message: str) -> str:
        self.stop_requested = False
        self._current_project = None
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
            self._ask(user_message, task_type="chat")
            return ""

        state = TaskState(request=user_message)

        # LLM tabanlı analiz (chat değilse)
        project = None
        if not is_chat:
            self.on_info("🧠 Analiz ediliyor...")
            file_path = extract_file_path(user_message)
            
            # Dosya varsa projeye kopyala
            if file_path and Path(file_path).exists():
                self.on_info(f"📁 Proje oluşturuluyor: {Path(file_path).name}")
                project = create_project(Path(file_path).stem)
                dest = import_file(project, file_path)
                if dest:
                    self.on_info(f"📋 Kopyalandı: {dest}")
                    # Analize kopyalanan yolu ver
                    file_path = str(dest)
                self._current_project = project
            
            analysis = analyze(self.client, user_message, file_path=file_path)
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
        if project:
            report.project_name = project["name"]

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

        prompt = self._initial_prompt(state, project=project)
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
                cleaned = _final_clean(parsed.content, user_message)[:500]
                report.result = cleaned
                self.on_info(f"\n{cleaned}\n")
                return report.render()

            if parsed.kind == Kind.MEMORY:
                self.memory.add_fact(parsed.content)
                self.on_info(f"🧠 Belleğe kaydedildi")
                prompt = self._continue_prompt(state, "Belleğe kaydedildi. Devam et.")
                continue

            if parsed.kind == Kind.TOOL:
                try:
                    tool = parse_tool_call(parsed.content)
                    if not tool:
                        raise ValueError("Araç formatı çözülemedi")
                        
                    if tool['name'] == 'web_search':
                        # Parametreleri güvenli çek
                        kwargs = tool.get('kwargs', {})
                        if isinstance(kwargs, str):
                            # LLM bazen string döndürür
                            import json
                            try:
                                kwargs = json.loads(kwargs)
                            except:
                                kwargs = {}
                                
                        q = kwargs.get('query', '') or kwargs.get('q', '')
                        if not q:
                            raise ValueError("Arama kelimesi bulunamadı")
                            
                        self.on_info(f"🌐 İnternette aranıyor: {q}")
                        res = search(q)
                        result = format_results(res)
                        self.on_info(f"Bulunan sonuç: {len(res)}")
                        prompt = self._continue_prompt(state, f"Arama sonucu:\n{result[:800]}\n\nDevam et veya DONE.")
                    else:
                        self.on_info(f"Tool: {tool['name']}")
                        result = execute_tool(tool['name'], kwargs)
                        self.on_info(result[:200])
                        prompt = self._continue_prompt(state, f"Tool sonucu: {result[:200]} - Devam et veya DONE.")
                except Exception as e:
                    self.on_info(f"⚠ Tool hatası: {e}")
                    prompt = self._continue_prompt(state, f"Araç çalıştırılamadı: {e}. Lütfen komut olarak yaz veya DONE de.")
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
                cmd = parsed.content
                if "apktool d" in cmd and " -f" not in cmd:
                    cmd = re.sub(r'\bapktool d\s+', 'apktool d -f ', cmd)

                # apktool d öncesi çıktıyı sil
                if "apktool d" in cmd:
                    import re as _re
                    m = _re.search(r'-o\s+(\S+)', cmd)
                    if m:
                        out_dir = m.group(1)
                        if out_dir.startswith("/"):
                            import shutil
                            shutil.rmtree(out_dir, ignore_errors=True)
                            self.on_info(f"🧹 Temizlendi: {out_dir}")
                result = executor.run(cmd)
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

                # apktool d arka planda → bitene kadar bekle
                if "apktool d" in cmd and "Arka planda" in result.output:
                    self.on_info("⏳ apktool d bitene kadar bekleniyor...")
                    import time
                    log_file = Path(CONFIG.work_dir) / "_apktool.log"
                    last_size = 0
                    waited = 0
                    while waited < 1800:  # max 30 dk
                        time.sleep(10)
                        waited += 10
                        if log_file.exists():
                            cur_size = log_file.stat().st_size
                            if cur_size == last_size and waited > 30:
                                break
                            last_size = cur_size
                        # Process bitti mi?
                        import subprocess
                        r = subprocess.run(["pgrep", "-f", "apktool"], capture_output=True)
                        if r.returncode != 0:
                            break
                    if log_file.exists():
                        result.output = log_file.read_text()[:3000]
                        result.exit_code = 0
                    self.on_info(f"✅ apktool d bitti ({waited}s)")

                    # Decompile çıktısını bul
                    from pathlib import Path as P
                    import re as _re
                    # -o parametresini çıkar
                    m = _re.search(r'-o\s+(\S+)', cmd)
                    if m:
                        out_dir = P(m.group(1))
                        if not out_dir.is_absolute():
                            out_dir = CONFIG.work_dir / out_dir
                        self.on_info(f"📁 Decompile çıktısı: {out_dir}")
                        if out_dir.exists():
                            items = list(out_dir.iterdir())[:5]
                            self.on_info("📋 İçerik: " + ", ".join(x.name for x in items))

                            # apktool.yml kontrol
                            if not (out_dir / "apktool.yml").exists():
                                self.on_info("⚠ apktool.yml yok, --no-res atlanıyor...")
                                retry = cmd.replace("--no-res", "").replace(" -f", "")
                                retry = re.sub(r'\bapktool d\s+', 'apktool d -f ', retry)
                                self.on_info(f"🔄 Tekrar: {retry[:80]}")
                                result2 = executor.run(retry)
                                if result2.ok:
                                    self.on_info("✅ apktool.yml ile tekrar başarılı")

                out_disp = result.truncated(30)
                if out_disp:
                    self.on_output(out_disp, result.ok)

                if result.ok:
                    # apktool d bittiyse özel mesaj
                    if "apktool d" in cmd and "bitti" in result.output:
                        self.on_info("✅ Decompile hazır, smali dosyalarını inceleyebilirsin")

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
                    self.memory.add_error(result.output[:300], command=cmd)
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

    def _initial_prompt(self, state: TaskState, project: dict = None) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        project_info = ""
        if project:
            project_info = (
                f"\n\n## PROJE BİLGİSİ\n"
                f"- Proje dizini: {project['path']}\n"
                f"- Kaynak dosya: {project['source']}\n"
                f"- Çalışma dizini: {project['path']}\n"
                f"\nTÜM KOMUTLARDA MUTLAK YOL KULLAN, `cwd` değiştirme!\n"
                f"Örnek: `apktool d {project['source']} -o {project['path']}/decompiled`\n"
            )
        return (
            f"Kullanıcı isteği: {state.request}\n\n"
            f"Plan:\n{plan_txt}{project_info}\n\n"
            f"İlk adımı uygula. Komut bloğu veya DONE yaz."
        )

    def _continue_prompt(self, state: TaskState, feedback: str, project: dict = None) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        project = project or self._current_project
        project_info = ""
        if project:
            decompiled = project['path'] / "decompiled"
            project_info = (
                "\n## PROJE\n"
                f"- Dizin: {project['path']}\n"
                f"- Kaynak: {project['source']}\n"
                f"- Decompile: {decompiled}\n"
                "\n## YOLLAR\n"
                f"- smali: {decompiled}/smali/\n"
                f"- smali_classes2: {decompiled}/smali_classes2/\n"
                f"- smali_classes3: {decompiled}/smali_classes3/\n"
                f"- Manifest: {decompiled}/AndroidManifest.xml\n"
                "\n## YASAK\n"
                "- cd, find /, find ., relatif yol YASAK\n"
                "\n## ÖRNEK\n"
                f"- ls -la {decompiled}/smali/\n"
                f"- grep -r 'arama' {decompiled}/smali/\n"
                f"- cat {decompiled}/AndroidManifest.xml\n"
            )
        return (
            f"Plan:\n{plan_txt}{project_info}\n\n"
            f"Adım {state.current_step + 1}.\n"
            f"{feedback}"
        )
