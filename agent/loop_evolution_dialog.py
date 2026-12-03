# -*- coding: utf-8 -*-
"""AgentLoop parcasi: Evrim diyalogu — baglam toplama, self_read/self_edit/tool
adimlari, DONE kapisi ve ana `_run_evolution` dongusu (loop_evolution.py'den ayrildi).

Nesil/fitness motoru icin agent/loop_evolution_genetics.py'ye bak.
Metotlar AgentLoop'a mixin olarak eklenir; self.* ayni nesnedir."""
from config import CONFIG
from agent import parser
from agent.parser import Kind
from agent.loop_prompts import _final_clean
from agent.loop_evolution_types import (
    wants_web_search, compute_evo_max, build_evo_prompt, _read_or_list,
)


def parse_tool_call(*a, **k):
    """agent.loop_evolution.parse_tool_call'a gec baglanan yonlendirici (test patch'i
    icin; loop_legacy.py'deki execute_tool sarmalayicisiyla AYNI ilke: testler
    `agent.loop_evolution.parse_tool_call`'i modul duzeyinde patch'liyor)."""
    from agent import loop_evolution as _le
    return _le.parse_tool_call(*a, **k)


class DialogMixin:
    def _evo_gather(self, user_message: str):
        """Evrim bağlamı: self-model, kod belleği, git raporu, kod grafı, web, uzmanlık.
        Döner: (context, mem_ctx, git_ctx, graph_ctx, web_ctx, exp_ctx)."""
        from agent.self_model import get_self_model
        from agent.code_memory import get_code_memory
        from agent.git_analyzer import full_report
        context = get_self_model().prompt_context(budget_chars=3000)
        mem = get_code_memory()
        mem_ctx = mem.summary(5)

        # Git raporu (son commit'ler, TODO, test eksikleri)
        try:
            _git_ctx = full_report(CONFIG.base_dir)
            self.on_info(f"   📊 Git raporu: {len(_git_ctx)} karakter")
        except Exception as _ge:
            _git_ctx = f"(git raporu alinamadi: {_ge})"
            self.on_info(f"   ⚠ Git raporu alinamadi: {_ge}")

        # Kod grafı: ajan ilgili düğüm+komşuları görsün (tüm dosyaları okumasın)
        try:
            from agent import codegraph as _cg
            _graph_ctx = _cg.prompt_context(user_message, budget_chars=1600)
            self.on_info(f"   🕸 Kod grafı: {len(_graph_ctx)} karakter")
        except Exception as _cge:
            _graph_ctx = ""
            self.on_info(f"   ⚠ Kod grafı: {_cge}")

        # Internet aramasi (sadece ilk turda, kullanici istegi varsa)
        _web_ctx = ""
        if wants_web_search(user_message):
            try:
                from agent.web_search import full_search
                self.on_info("   🌐 Internet aranıyor...")
                _web_ctx = full_search(user_message[:80])[:2000]
                self.on_info(f"   🌐 Internet: {len(_web_ctx)} karakter")
            except Exception as _we:
                _web_ctx = ""
                self.on_info(f"   ⚠ Internet aramasi: {_we}")

        # LLM'den uzmanlik al (ezber yok, LLM her seferinde uretir)
        _exp_ctx = ""
        try:
            from agent.expert import get_expertise, format_expertise
            self.on_info("   🎓 LLM'den uzmanlik aliniyor...")
            _exp = get_expertise(user_message, self.client)
            _exp_ctx = format_expertise(_exp)
            self.on_info(f"   🎓 Alan: {_exp['domain']} ({len(_exp.get('methodology', []))} adim)")
            # KABUL KRİTERLERİ (önce kriter, sonra doğrula)
            try:
                from agent import acceptance as _acc
                _crit = _acc.baseline_criteria() + _acc.criteria_from_expertise(_exp)
                self.on_info("   📋 Kabul kriterleri:")
                for _c in _crit:
                    self.on_info(f"      • {_c}")
            except Exception:
                pass
        except Exception as _ee:
            self.on_info(f"   ⚠ Uzmanlik alinamadi: {_ee}")
        return context, mem_ctx, _git_ctx, _graph_ctx, _web_ctx, _exp_ctx

    def _evo_read_range(self, content: str, history: list) -> None:
        """READ_RANGE adımı: {path,start,end} JSON → dosya aralığını history'ye ekle."""
        import json as _j
        try:
            d = _j.loads(content)
            _p = d.get('path', '')
            _s = int(d.get('start', 1))
            _e = int(d.get('end', _s + 50))
            from agent.self_tools import read_range as _rr
            _content = _rr(_p, _s, _e)
            self.on_info(f"  📖 read_range: {_p} [{_s}:{_e}] ({len(_content)} bayt)")
            history.append(f"READ_RANGE {_p} [{_s}:{_e}]:\n```\n{_content[:3000]}\n```")
        except Exception as _re_err:
            self.on_info(f"  read_range hata: {_re_err}")
            history.append(f"read_range HATA: {_re_err}")

    def _evo_self_read(self, path: str, history: list, read_count: dict, base_prompt: str):
        """SELF_READ adımı. Döner: (base_prompt, durdurma_mesajı|None).
        Aynı dosya 3. kez istenirse durdurma mesajı döner; 2. okumada edit zorlanır."""
        from agent.self_tools import self_read_file
        if read_count.get(path, 0) >= 2:
            self.on_info(f"  ⚠ {path} 3+ kez okundu, evrim durduruluyor")
            return base_prompt, (f"⚠ {path} cok kez okundu, evrim tamamlanamadi. "
                                 f"Lutfen daha spesifik bir degisiklik isteyin.")
        self.on_info(f"  📖 Okunuyor: {path}")
        try:
            from ui.code_display import activity
            _a = activity(f"okuyorum: {path}")
            _a.start()
            content = _read_or_list(path, self_read_file)
            _a.stop()
        except Exception:
            content = _read_or_list(path, self_read_file)
        history.append(f"OKUNAN DOSYA: {path}\n```\n{content[:3000]}\n```")
        read_count[path] = read_count.get(path, 0) + 1
        if read_count[path] >= 2:
            history.append(
                f"UYARI: {path} zaten {read_count[path]} kez okundu. "
                f"Bu dosyayi ARTIK OKUMA. Simdi SADECE <self_edit> ile degisikligi yap."
            )
            base_prompt = (
                base_prompt + "\n\n## UYARI\n"
                + f"{path} zaten okundu. Harita yeterli olmali. "
                + f"Detay icin <read_range> kullan veya <self_edit> ile KARAR ver."
            )
        return base_prompt, None

    def _evo_tool(self, content: str, history: list) -> None:
        """TOOL adımı: kayıtlı aracı çağır, sonucu history'ye ekle (hata → HATA satırı)."""
        try:
            tool = parse_tool_call(content)
            if tool:
                from tools.registry import get_registry
                _reg = get_registry()
                _tool_name = tool['name']
                _available = [t['name'] for t in _reg.list_tools()]
                if _tool_name in _available:
                    _result = _reg.call(_tool_name, **(tool.get('kwargs') or {}))
                    history.append(f"ARAC: {_tool_name}\n{str(_result)[:2000]}")
                else:
                    history.append(f"HATA: Bilinmeyen araç: {_tool_name}. Mevcut: {_available[:10]}")
        except Exception as e:
            history.append(f"HATA: Araç çağrısı: {e}")

    # ── SELF_EDIT ──────────────────────────────────────────────────────────
    def _evo_edit_full_content(self, path: str, new_text: str) -> bool:
        """content modu: tam yeni içeriği satır farkına çevirip blok blok yama uygular."""
        import difflib
        t = CONFIG.base_dir / path
        if not t.exists():
            return False
        old_text = t.read_text(encoding='utf-8', errors='replace')
        # KESIK ICERIK: eski boyutun %20'sinden küçükse diff uygulama
        if len(new_text) < len(old_text) * 0.2:
            self.on_info(f'  icerik kesik ({len(new_text)}/{len(old_text)} bayt), patch uygulanmadi')
            return False
        old = old_text.splitlines(keepends=True)
        new = new_text.splitlines(keepends=True)
        sm = difflib.SequenceMatcher(None, old, new)
        changes = [(tag, i1, i2, j1, j2) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal']
        if not (0 < len(changes) <= 10):
            return False
        from agent.self_tools import patch_file as pf
        blocks = [(''.join(old[i1:i2]), ''.join(new[j1:j2])) for _t, i1, i2, j1, j2 in changes]
        if any(not ob or not nb for ob, nb in blocks):
            # Salt ekleme/silme old->new yamasına çevrilemez; sessizce "OK" deme
            self.on_info('  content modu: salt ekleme/silme var, uygulanamadi (old/new modunu kullan)')
            return False
        for ob, nb in blocks:
            try:
                pf(path, ob, nb)
            except Exception as pe:
                self.on_info(f'  patch hata: {pe}')
                try:  # yarım uygulanmış bloklar dosyada kalmasın
                    t.write_text(old_text, encoding='utf-8')
                except Exception as we:
                    self.on_info(f'  ⚠ geri alma basarisiz: {we}')
                return False
        self.on_info(f'  OK: self_edit -> patch: {path} ({len(changes)} blok)')
        try:
            from agent import codegraph as _cg
            self.on_info('  ' + _cg.impact_text(path).replace(chr(10), ' | ')[:220])
        except Exception:
            pass
        return True

    def _evo_apply_edit(self, content: str) -> tuple:
        """self_edit JSON'unu uygular. Döner: (ok, path, mode, old, new, content_len)."""
        import json
        ok, mode, p, old_s, new_s, c = False, "", "", "", "", ""
        try:
            d = json.loads(content)
            p = d.get('path', '')
            old_s = d.get('old', '') or ''
            new_s = d.get('new', '') or ''
            c = d.get('content', '') or ''
            if p and old_s and new_s:                    # MOD 1: diff (ONERILEN)
                mode = "diff"
                from agent.self_tools import patch_file as _pf
                _pf(p, old_s, new_s)
                self.on_info(f'  OK: patch (diff): {p}')
                ok = True
            elif p and c:                                # MOD 2: tam icerik
                ok = self._evo_edit_full_content(p, c)
        except Exception as e:
            self.on_info(f'  self_edit hata: {e}')
        return ok, p, mode, old_s, new_s, c

    @staticmethod
    def _evo_edit_reason(content: str) -> str:
        """self_edit JSON'undaki 'reason' (yoksa/bozuksa boş)."""
        import json
        try:
            return str(json.loads(content).get('reason', ''))[:200]
        except Exception:
            return ""

    def _evo_verify_patch(self, p: str, mode: str, new_s: str, content: str, history: list):
        """Yama sonrası: test + rollback + commit + nesil + kabul kapısı.
        Döner: str → evrimi bu metinle bitir; None → bu tur başarısız, sonraki tura geç."""
        from agent.test_runner import full_test, git_commit_file
        from agent.code_memory import get_code_memory

        _target = CONFIG.base_dir / p
        self.on_info(f'  🧪 Testler calisiyor: {p}')
        _test_ok, _test_msg = full_test(_target, CONFIG.base_dir)

        if not _test_ok:
            self.on_info(f'  ❌ TEST BASARISIZ: {_test_msg[:200]}')
            import subprocess as _sp
            _rb = _sp.run(
                ["git", "checkout", "--", p],
                cwd=str(CONFIG.base_dir),
                capture_output=True, text=True, timeout=10,
            )
            if _rb.returncode == 0:
                self.on_info(f'  ↩ Rollback OK: {p} eski haline dondu')
            else:
                self.on_info(f'  ⚠ Rollback basarisiz: {_rb.stderr[:150]}')
            try:
                get_code_memory().record_patch(
                    file=p, action=mode, reason="test failed",
                    diff=new_s[:500], tested_ok=False,
                )
            except Exception:
                pass
            history.append(
                f'### TEST HATASI: {p} patch uygulandi ama testler gecmedi. '
                f'Hata: {_test_msg[:300]}. Rollback yapildi. '
                f'Simdi hatayi duzelt ve tekrar <self_edit> yaz.'
            )
            return None

        self.on_info(f'  ✓ Testler OK: {_test_msg[:100]}')
        _cm_ok, _cm_msg = git_commit_file(_target, CONFIG.base_dir, f"evrim: {p} ({mode})")
        if _cm_ok:
            self.on_info(f'  ✓ Kalici: {_cm_msg}')
            # NESİL: fitness ölç, iyileşmeyse bir üst versiyona geç
            try:
                from agent import evolution_engine as _ee
                _fit = _ee.measure_fitness(CONFIG.base_dir)
                if _fit.get("tests_failed", 0) == 0:
                    _entry = _ee.accept_generation(_fit, note=f"{p} ({mode})")
                    self.on_success(
                        f'  🧬 NESİL {_entry["generation"]} → v{_entry["version"]} '
                        f'(fitness {_entry["fitness"]}, {_fit["tests_passed"]} test)')
            except Exception as _ee_e:
                self.on_info(f'  (nesil kaydı atlandı: {_ee_e})')
        else:
            self.on_info(f'  ⚠ Commit: {_cm_msg[:150]}')
        try:
            get_code_memory().record_patch(
                file=p, action=mode, reason=self._evo_edit_reason(content),
                diff=new_s[:500], tested_ok=True,
            )
        except Exception:
            pass
        history.append(f'SELF_EDIT OK: {p} (test+commit)')
        # KABUL KAPISI: tüm takımı doğrula (başka yeri bozmuş olabilir)
        try:
            from agent import acceptance as _acc
            _acc_ok, _acc_rep = _acc.verify(CONFIG.base_dir, self.on_info)
            if not _acc_ok:
                self.on_info(_acc_rep)
                return (f'⚠ Evrim: {p} commit edildi AMA kabul doğrulaması '
                        f'BAŞARISIZ — bir sonraki turda düzeltilmeli.\n{_acc_rep[:400]}')
            return f'✅ Evrim tamamlandi: {p} guncellendi, test edildi, commit edildi ve TÜM testler geçti.'
        except Exception:
            return f'Evrim tamamlandi: {p} guncellendi, test edildi ve commit edildi.'

    def _evo_self_edit(self, content: str, history: list):
        """SELF_EDIT adımı. Döner: str → evrimi bu metinle bitir; None → sonraki tura geç."""
        ok, p, mode, old_s, new_s, c = self._evo_apply_edit(content)
        self.on_info(f'  [DEBUG] mode={mode!r} p={p!r} old_len={len(old_s)} '
                     f'new_len={len(new_s)} c_len={len(c)} ok={ok}')
        if ok and p:
            try:
                return self._evo_verify_patch(p, mode, new_s, content, history)
            except Exception as te:
                self.on_info(f'  ⚠ Test/commit hatasi: {te}')
        if ok:
            history.append(f'SELF_EDIT->PATCH: {p}')
            return f'Evrim tamamlandi: {p} guncellendi (test atlandi)'
        self.on_info('  HATA: self_edit uygulanamadi.')
        history.append('HATA: self_edit uygulanamadi. Dogru format: {"path":"...","old":"...","new":"..."}')
        return None

    # ── DONE ───────────────────────────────────────────────────────────────
    def _evo_done(self, raw: str, user_message: str, step: int, evo_max: int,
                  read_count: dict, history: list):
        """DONE adımı. Döner: str → son mesaj; None → değişiklik zorlanır, sonraki tura geç."""
        change_words = [
            "ekle", "duzelt", "sil", "yaz", "degistir", "guncelle", "kaldir",
            # 2026-11-26 canli EVREN testinde bulundu: "...sec ve uygula" gibi
            # acik eylem fiilleri eksikti -> hic self_edit yapilmadan DONE kabul
            # ediliyordu. "iyilestir"/"gelistir" EKLENMEDI: "ne iyilestirebilirim"
            # gibi saf analiz sorularinda da gecer, yanlis pozitif yaratirdi.
            "uygula", "yap", "olustur", "refactor",
        ]
        wants_change = any(w in user_message.lower() for w in change_words)
        total_reads = sum(read_count.values()) if read_count else 0
        if wants_change and total_reads >= 3:
            self.on_info("  ⚠ 3+ okuma yapildi, DONE yasak. self_edit zorunlu.")
            history.append(
                "### HATA: En az 3 okuma yaptin. ARTIK DONE YAZAMAZSIN. "
                "Simdi <self_edit>{\"path\":\"...\",\"old\":\"eski satirlar\",\"new\":\"yeni satirlar\"} ile degisikligi yaz."
            )
            return None
        if wants_change and step < evo_max:
            self.on_info("  ⚠ Degisiklik istendi ama self_edit yapilmadi, tekrar...")
            history.append(
                "### HATA: Onceki cevabinda <self_edit> yoktu. "
                "Simdi <self_edit>{\"path\":\"...\",\"old\":\"eski satirlar\",\"new\":\"yeni satirlar\"} ile degisikligi yaz."
            )
            return None
        # Secenekleri/son mesaji context'e kaydet (sonraki "1", "2" secimleri icin)
        final_msg = _final_clean(raw) or "Analiz tamamlandi."
        try:
            self.context.data['last_assistant_msg'] = final_msg[:2000]
            self.context.save()
        except Exception:
            pass
        return final_msg

    def _evo_dispatch(self, parsed, raw, user_message, step, evo_max, read_count, history, base_prompt):
        """Tek evrim turunun yanitini isle. Donus: (base_prompt, sonuc|None); sonuc varsa dongu biter."""
        if parsed.kind == Kind.READ_RANGE:
            self._evo_read_range(parsed.content, history)
            return base_prompt, None
        if parsed.kind == Kind.SELF_READ:
            base_prompt, stop = self._evo_self_read(
                parsed.content.strip(), history, read_count, base_prompt)
            return base_prompt, (stop or None)
        if parsed.kind == Kind.TOOL:
            self._evo_tool(parsed.content, history)
            return base_prompt, None
        if parsed.kind == Kind.SELF_EDIT:
            return base_prompt, self._evo_self_edit(parsed.content, history)
        if parsed.kind == Kind.DONE:
            return base_prompt, self._evo_done(raw, user_message, step, evo_max, read_count, history)
        # COMMAND veya CHAT -> history'ye ekle, devam
        history.append(f"ONCEKI CEVAP ({parsed.kind.value}): {parsed.content[:500]}")
        return base_prompt, None

    def _run_evolution(self, user_message: str) -> str:
        """Kendi kodunu analiz et / duzenle."""
        from agent.self_model import get_self_model
        from agent.self_tools import self_read_file
        from agent.code_memory import get_code_memory
        from agent.git_analyzer import full_report

        self.on_info("🧬 Kendi kod tabanimi tariyorum...")
        try:
            files = get_self_model().scan()
            self.on_info(f"   {len(files)} Python dosyasi bulundu")
        except Exception as e:
            return f"❌ Kod taramasi basarisiz: {e}"

        context, mem_ctx, _git_ctx, _graph_ctx, _web_ctx, _exp_ctx = self._evo_gather(user_message)

        # Birikimli gecmis — her turda LLM'e gidecek
        history = []
        # Okuma sayaci (self_read dongusunu kir)
        _read_count = {}

        base_prompt = build_evo_prompt(user_message, context, mem_ctx, _git_ctx,
                                       _graph_ctx, _web_ctx, _exp_ctx)

        # Evrim adim sayisi: gorev uzunluguna gore dinamik (6-20)
        # Ise gore dinamik: kisa is 10 tur, uzun is 60 tur
        _evo_max = compute_evo_max(len(user_message), CONFIG.evolution_base_steps,
                                   CONFIG.max_steps, getattr(self, "_evo_step_cap", 0))
        _evo_stall = 0
        _evo_last = None
        for step in range(1, _evo_max + 1):
            self.on_info(f"\n▸ Evrim adimi {step}/{_evo_max}")

            # Her turda base_prompt + birikmis history
            if history:
                full_prompt = base_prompt + "\n\n## ONCEKI TURLAR\n" + "\n---\n".join(history)
            else:
                full_prompt = base_prompt

            try:
                raw = self._ask(full_prompt, task_type="chat")
            except Exception as e:
                return f"❌ LLM hatasi: {e}"
            # ═══ Evrim durgunluk kontrolu ═══
            _evo_sig = (raw or "")[:120]
            if _evo_sig == _evo_last:
                _evo_stall += 1
                if _evo_stall >= CONFIG.stall_limit:
                    self.on_info(f"  🛑 Evrim: {_evo_stall} adim ilerleme yok, durduruluyor")
                    break
            else:
                _evo_last = _evo_sig
                _evo_stall = 0

            if not raw.strip():
                return "⚠ LLM bos yanit dondu."

            parsed = parser.classify(raw)
            self.on_info(f"  → {parsed.kind.value}")


            base_prompt, _res = self._evo_dispatch(parsed, raw, user_message, step, _evo_max,
                                                   _read_count, history, base_prompt)
            if _res is not None:
                return _res


        return f"Evrim tamamlanamadi ({_evo_max} tur denendi)."
