"""AgentLoop mixin: _run_with_method (loop.py'den ayrıldı)."""
from config import CONFIG


class MethodMixin:
    def _run_with_method(self, user_message: str, target: str = "",
                         extra_context: str = "", recon: dict = None) -> str:
        """Genel muhakemeli gorev: expertise -> MethodRunner -> rapor.

        Bu metot bug bounty'ye OZEL degil. Her gorev icin calisir:
        kod duzeltme, veri analizi, guvenlik testi, arastirma...
        Alan bilgisi expert.py'den gelir (LLM her seferinde uretir).
        """
        from agent.expert import get_expertise
        from agent.method import MethodRunner

        self.on_info("🎓 Uzmanlik cikariliyor (LLM)...")
        _forced = None
        _low = (user_message or "").lower()
        if any(k in _low for k in ["bug bounty", "zafiyet", "sql", "xss", "pentest", "guvenlik", "security", "acik bul"]):
            _forced = "security"

        exp = get_expertise(user_message, self.client, force_domain=_forced)
        self.on_info(f"   Alan: {exp.get('domain')}, {len(exp.get('steps', []))} adim")
        try:
            from ui import render
            render.console.print("[green]✓ Metodoloji hazir[/]", highlight=False)
        except Exception:
            pass

        full_task = user_message
        full_task += f"\n\n[ORTAM] Çalışma dizini: {CONFIG.work_dir}. Dosyaları buraya yaz ve komutları burada çalıştır, göreli yol kullan. /tmp yazılamaz."
        if target:
            full_task = f"{user_message}\n\nHedef: {target}"
        if extra_context:
            full_task = f"{full_task}\n\nBaglam: {extra_context}"

        _mem_summary = ""
        try:
            _mem_summary = self.memory.summary() or ""
        except Exception:
            pass
        if _mem_summary:
            self.on_info(f"   🧠 Memory'den {len(_mem_summary)} karakter baglam yuklendi")

        runner = MethodRunner(
            client=self.client,
            expertise=exp,
            task=full_task,
            on_info=self.on_info,
            on_success=lambda s: self._green(s),
            on_error=lambda s: self.on_info(s),
            recon=recon,
            memory_summary=_mem_summary,
        )
        result = runner.run()

        try:
            for note in runner.memory_notes:
                if note and len(note) > 20:
                    self.memory.add_fact(f"[method] {note[:300]}")
            if runner.memory_notes:
                self.on_success(f"   🧠 {len(runner.memory_notes)} not bellege yazildi")
        except Exception:
            pass

        return result
