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

        # --- OGRENME KATMANI (agent/learn.py): kapsam -> ders calis -> elestirmen kapisi -> gecmis dersler ---
        _learner, _learned = None, ""
        try:
            from agent.learn import Learner
            _learner = Learner(self.client, on_info=self.on_info)
            _ok, _msg = _learner.check_scope(user_message)
            if not _ok:
                self.on_info(_msg)
                return _msg
            try:
                from agent.toolsmith import Toolsmith
                _tools_ctx = Toolsmith(on_info=self.on_info).prepare(user_message, self.client)
            except Exception as _te:
                _tools_ctx = ""
                self.on_info(f"   (arac hazirligi atlandi: {_te})")
            _learned = "\n\n".join(x for x in (_tools_ctx, _learner.prepare(user_message)) if x)
        except Exception as _e:
            self.on_info(f"   (ogrenme katmani atlandi: {_e})")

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

        if _learned:
            _mem_summary = (_mem_summary + "\n\n" + _learned).strip()
            self.on_info(f"   📚 {len(_learned)} karakter ders/ilke baglama eklendi")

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

        try:  # damitma etiketi: asama sonucu belli (tum adimlar cozuldu -> good, hicbiri -> bad)
            from tools.distill import get_store
            _rs = [r for r in getattr(runner, "results", []) if r.observation.kind != "skipped"]
            _ok = sum(1 for r in _rs if r.resolved)
            if _rs and _ok == len(_rs):
                get_store().settle("good")
            elif _rs and _ok == 0:
                get_store().settle("bad")
        except Exception:
            pass

        try:
            if _learner is not None:
                _learner.learn_from(user_message, runner=runner, report=result)
        except Exception:
            pass

        try:
            for note in runner.memory_notes:
                if note and len(note) > 20:
                    self.memory.add_fact(f"[method] {note[:300]}")
            if runner.memory_notes:
                self.on_success(f"   🧠 {len(runner.memory_notes)} not bellege yazildi")
        except Exception:
            pass

        return result
