# -*- coding: utf-8 -*-
"""AgentLoop parcasi: Arayuz komutlari ve yardimcilar.

agent/loop.py'den ayrildi (evrim yamalari tek dev dosyada cakismasin diye).
Metotlar AgentLoop'a mixin olarak eklenir; self.* ayni nesnedir."""
import logging

from agent import executor, parser
from agent.parser import Kind
from agent.loop_prompts import _final_clean

log = logging.getLogger("los.loop")


class UIMixin:
    def _handle_ui_command(self, user_message: str) -> str:
        """Arayuz komutu: LLM UI_COMMAND dedi. LLM'e nasil yapilacagini sor."""
        msg = user_message.lower().strip()

        # ═══ /upgrade: preflight + selfupgrade (kullanici onayli) ═══
        if msg.startswith("/upgrade") or "kendini gelistir" in msg or "kendini iyilestir" in msg:
            try:
                from agent.preflight import run_preflight, format_preflight
                from agent.selfupgrade import auto_upgrade, format_auto_result

                self.on_info("🔍 Preflight calisiyor...")
                pres = run_preflight()
                self.on_info(f"   {len(pres.issues)} sorun bulundu")
                if pres.issues:
                    # Onizleme
                    self.on_info("\n" + format_preflight(pres)[:1500])
                    # Otomatik uygula (low/info/medium, high haric)
                    self.on_info("\n🤖 Otomatik yukseltme basliyor...")
                    res = auto_upgrade(self, max_suggestions=3, auto_medium=True)
                    out = format_auto_result(res)
                    self.on_info(out[:2000])
                    return out
                else:
                    return format_preflight(pres)
            except Exception as e:
                return f"❌ /upgrade hata: {e}"

        # ═══ /preflight: sadece kontrol, uygulama yok ═══
        if msg.startswith("/preflight") or "kontrol et" in msg and "kendini" in msg:
            try:
                from agent.preflight import run_preflight, format_preflight
                pres = run_preflight()
                return format_preflight(pres)
            except Exception as e:
                return f"❌ /preflight hata: {e}"

        # Bilinen: ekran/sohbet temizleme
        clear_words = ["temizle", "sil", "clear", "yeni bolum", "yeni bölüm", "sifirla", "sıfırla"]

        if any(w in msg for w in clear_words) and any(w in msg for w in ["sohbet", "ekran", "üst", "ust", "chat"]):
            # Bilinen temizleme davranisi
            try:
                from ui import render
                width = 40
                try:
                    width = min(render.console.width - 2, 40)
                except Exception:
                    pass
                line = "-" * width
                render.console.print()
                render.console.print("[dim]" + line + "[/]")
                render.console.print("[bold cyan] Yeni bolum - gecmis yukarida[/]")
                render.console.print("[dim]" + line + "[/]")
                render.console.print()
            except Exception:
                print("\n" + "-" * 40)
                print("Yeni bolum - gecmis yukarida")
                print("-" * 40 + "\n")
            return ""

        # Diger UI komutlari: LLM'e sor
        prompt = (
            f"Kullanici bir arayuz komutu verdi: \"{user_message}\"\n\n"
            f"Sen bir Termux ajanisin. Bu istegi yerine getirmek icin "
            f"calistirilabilir Python veya bash kodu yaz.\n"
            f"Ornek: arka plan rengi icin ANSI escape kodu (\\033[44m), "
            f"pencere basligi icin termux API, vs.\n"
            f"Eger gercekten yapilamiyorsa sebebini yaz ve alternatif oner.\n"
            f"Kodu tek bir ```python veya ```bash blogu icinde ver."
        )

        chunks = []
        try:
            for chunk in self.client.complete(
                prompt, system_prompt=self._system_prompt(), task_type="command"
            ):
                chunks.append(chunk)
            raw = "".join(chunks)
        except Exception as e:
            return f"❌ LLM hatasi: {e}"

        parsed = parser.classify(raw)
        if parsed.kind == Kind.COMMAND:
            self.on_command(parsed.content)
            result = executor.run(parsed.content)
            result_output = result.output or ""
            if result_output:
                self.on_output(result_output[:1000], result.ok)
            if not result.ok:
                return f"⚠ Komut basarisiz: {result_output[:200]}"
            return f"✅ UI komutu uygulandi."
        else:
            # LLM kod yerine aciklama yazdi
            return _final_clean(raw) or "UI komutu islendi."

    def _green(self, s: str):
        """Yesil basarili cikti."""
        try:
            from ui import render
            render.console.print(f"[green]{s}[/]", highlight=False)
        except Exception:
            self.on_info(s)
