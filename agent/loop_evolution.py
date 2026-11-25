# -*- coding: utf-8 -*-
"""AgentLoop parcasi: Kendi kodunu gelistirme (evrim) dongusu.

agent/loop.py'den ayrildi (evrim yamalari tek dev dosyada cakismasin diye).
Metotlar AgentLoop'a mixin olarak eklenir; self.* ayni nesnedir."""
import logging

from config import CONFIG
from agent import parser
from agent.parser import Kind
from agent.tools import parse_tool_call
from agent.loop_prompts import _final_clean

log = logging.getLogger("los.loop")


_WEB_TRIGGERS = ("ekle", "gelistir", "iyilestir", "ozellik", "feature")


def wants_web_search(user_message) -> bool:
    """Evrim isteği yeterince uzun ve geliştirme/özellik içeriyorsa web araması yap."""
    m = user_message or ""
    return len(m) > 15 and any(w in m.lower() for w in _WEB_TRIGGERS)


def compute_evo_max(msg_len: int, base: int, max_steps: int, cap: int = 0) -> int:
    """Evrim tur sayısı: görev uzunluğuna göre dinamik, nesil tavanı (cap) varsa onu aşmaz."""
    n = max(base, min(max_steps, base + msg_len // 10))
    if cap:
        n = min(n, int(cap))
    return n


class EvolutionMixin:
    def _git_head(self) -> str:
        import subprocess
        try:
            return subprocess.run(["git", "rev-parse", "HEAD"], cwd=str(CONFIG.base_dir),
                                  capture_output=True, text=True, timeout=10).stdout.strip()
        except Exception:
            return ""

    def _git_reset_hard(self, ref: str):
        import subprocess
        if not ref:
            return
        try:
            subprocess.run(["git", "reset", "--hard", ref], cwd=str(CONFIG.base_dir),
                           capture_output=True, text=True, timeout=20)
        except Exception:
            pass

    def _lean_candidates(self) -> list:
        """Yalın evrim için güvenli hedef dosyalar: testi olan, hakem olmayan agent modülleri."""
        import os
        base = CONFIG.base_dir
        judge = set(getattr(CONFIG, "judge_files", ()))
        out = []
        for p in sorted((base / "agent").glob("*.py")):
            rel = f"agent/{p.name}"
            if rel in judge or p.name == "__init__.py":
                continue
            if (base / "tests" / f"test_{p.stem}.py").exists():   # testle korunan
                out.append(rel)
        return out

    def _evolve_once_lean(self, target_rel: str) -> tuple:
        """TEK LLM çağrısıyla mutasyon (LLM'i az kullan): dosyayı ver, bir iyileştirme iste,
        tam yeni halini al, uygula, test et. (değişti_mi, not). Çok adımlı değil → hızlı."""
        import re
        from agent.test_runner import full_test
        path = CONFIG.base_dir / target_rel
        if not path.exists():
            return False, f"{target_rel} yok"
        try:
            src = path.read_text(encoding="utf-8")
        except Exception as e:
            return False, f"okunamadı: {e}"
        if len(src) > 12000:
            return False, f"{target_rel} çok büyük (yalın evrim atlıyor)"
        prompt = (
            f"Aşağıdaki Python dosyasında SADECE BİR tane küçük, güvenli, test edilebilir "
            f"iyileştirme yap: eksik docstring, bir kenar-durumu koruması, ufak netlik. "
            f"Mevcut davranışı ve testleri BOZMA. İmzaları değiştirme.\n"
            f"CEVABIN: iyileştirme gerekliyse SADECE tek ```python ... ``` bloğunda dosyanın "
            f"TAM yeni hali; gerek yoksa tek kelime NONE. Açıklama yazma.\n\n"
            f"DOSYA {target_rel}:\n```python\n{src}\n```")
        try:
            raw = "".join(self.client.complete(prompt, task_type="chat"))
        except Exception as e:
            return False, f"LLM hatası: {e}"
        if "NONE" in (raw or "")[:20].upper() and "```" not in (raw or ""):
            return False, "LLM: iyileştirme yok"
        m = re.search(r"```(?:python)?\s*\n(.*?)```", raw or "", re.S)
        if not m:
            return False, "LLM blok döndürmedi"
        new = m.group(1).strip() + "\n"
        if len(new) < 0.6 * len(src):     # şüpheli kısalma -> reddet
            return False, "çıktı çok kısaldı, reddedildi"
        try:
            compile(new, target_rel, "exec")
        except SyntaxError as e:
            return False, f"sözdizimi hatası: {e}"
        head = self._git_head()
        path.write_text(new, encoding="utf-8")
        ok, msg = full_test(path, CONFIG.base_dir)
        if not ok:
            self._git_reset_hard(head) if head else path.write_text(src, encoding="utf-8")
            return False, f"test geçmedi, geri alındı: {msg[:100]}"
        return True, f"{target_rel} iyileştirildi (tek çağrı)"

    def _clean_evo_file(self):
        """Bu nesilde eklenen untracked _evo test dosyasını sil (git reset silmez)."""
        import os
        p = getattr(self, "_last_evo_file", None)
        if p and os.path.exists(p):
            try:
                os.remove(p)
            except Exception:
                pass
        self._last_evo_file = None

    def _evolve_add_test(self, module_rel: str) -> tuple:
        """FITNESS-ÖLÇÜLEBİLİR evrim (Bulgu 2): hedef modül için ANLAMLI bir pytest
        testi yaz (ayrı tests/test_<ad>_evo.py — el-yazması testlere DOKUNMAZ). Test
        tek başına GEÇERSE tut → tüm takımda tests_passed↑ → fitness↑. Reward-hacking'e
        karşı: 'assert True'/sabit assert reddedilir, gerçek modül import edilmeli,
        geçmeyen/anlamsız test SİLİNİR. Döner: (eklendi_mi, not)."""
        import re as _re, subprocess, sys
        from pathlib import Path
        src_path = CONFIG.base_dir / module_rel
        if not src_path.exists():
            return False, f"{module_rel} yok"
        stem = Path(module_rel).stem
        mod = module_rel[:-3].replace("/", ".") if module_rel.endswith(".py") else module_rel
        test_path = CONFIG.base_dir / "tests" / f"test_{stem}_evo.py"
        if test_path.exists():
            return False, f"{test_path.name} zaten var (bu modüle evo-test eklendi)"
        try:
            src = src_path.read_text(encoding="utf-8")[:6000]
        except Exception as e:
            return False, f"okunamadı: {e}"
        prompt = (
            f"'{mod}' modülü için TEK bir pytest test fonksiyonu yaz.\n"
            f"KURALLAR:\n"
            f"- Gerçek bir davranışı doğrula. 'assert True', sabit/anlamsız assert YASAK.\n"
            f"- `from {mod} import ...` ile GERÇEK modülü kullan.\n"
            f"- Ağ/kalıcı dosya yan etkisi yok (gerekirse pytest tmp_path fixture).\n"
            f"- Mevcut koda karşı GEÇMELİ (davranışı olduğu gibi doğrula).\n"
            f"- Cevabın SADECE tek ```python ... ``` bloğu olsun: import'lar + bir "
            f"def test_...(): ...\n\n"
            f"MODÜL KAYNAĞI:\n```python\n{src}\n```")
        try:
            raw = "".join(self.client.complete(prompt, task_type="chat"))
        except Exception as e:
            return False, f"LLM hatası: {e}"
        m = _re.search(r"```(?:python)?\s*\n?(.*?)```", raw or "", _re.DOTALL)
        if not m:
            return False, "LLM blok döndürmedi"
        code = m.group(1).strip() + "\n"
        # Anlamlılık ön-süzgeci (reward-hacking'e karşı)
        if "def test_" not in code or "assert" not in code or f"import" not in code:
            return False, "geçerli test gövdesi yok"
        if _re.search(r"assert\s+True\b", code) or not _re.search(r"\bassert\s+\S", code):
            return False, "anlamsız test (assert True / boş)"
        try:
            compile(code, str(test_path), "exec")
        except SyntaxError as e:
            return False, f"syntax: {e}"
        # Yaz + TEK BAŞINA çalıştır (geçmezse sil)
        self._last_evo_file = str(test_path)
        try:
            test_path.write_text(code, encoding="utf-8")
        except Exception as e:
            self._last_evo_file = None
            return False, f"yazılamadı: {e}"
        try:
            r = subprocess.run([sys.executable, "-m", "pytest", str(test_path), "-q"],
                               cwd=str(CONFIG.base_dir), capture_output=True, text=True, timeout=120)
        except Exception as e:
            self._clean_evo_file()
            return False, f"pytest çalışmadı: {e}"
        if r.returncode != 0:
            self._clean_evo_file()
            return False, "yeni test geçmedi (silindi)"
        return True, f"{test_path.name} eklendi (anlamlı test, tests_passed↑)"

    def revert_to_good(self) -> str:
        """Bilinen-iyi sürüme (los-good etiketi) GÜVENLE dön — evrim geri işe yaramadıysa.
        Çalışma ağacını los-good'a sıfırlar (sonraki commit'ler gider). Etiket yoksa uyarır."""
        import subprocess
        base = str(CONFIG.base_dir)
        r = subprocess.run(["git", "rev-parse", "-q", "--verify", "refs/tags/los-good^{commit}"],
                           cwd=base, capture_output=True, text=True)
        if r.returncode != 0:
            return "⚠ 'los-good' etiketi yok — dönülecek bilinen-iyi sürüm kaydı yok."
        subprocess.run(["git", "reset", "--hard", "los-good"], cwd=base,
                       capture_output=True, text=True, timeout=20)
        cur = subprocess.run(["git", "log", "--oneline", "-1"], cwd=base,
                             capture_output=True, text=True).stdout.strip()
        return f"↩ Bilinen-iyi sürüme dönüldü (los-good): {cur}"

    def _hgt_queue_path(self):
        """Yatay gen kuyruğu: state/hgt_queue.txt — satır başına yerel depo yolu veya owner/name."""
        return CONFIG.state_dir / "hgt_queue.txt"

    def _horizontal_gene_once(self) -> dict:
        """Evrim döngüsüne yatay gen (feature_transplant) bağla.

        Kuyruk boşsa no-op. Yerel dizin varsa doğrudan transplant_from_repo;
        'owner/name' ise klonlayıp dener. Başarıda soyağacına nesil yazar (CLI /edin ile aynı).
        Asla istisna fırlatmaz; {ok, reason?, module?} döner.
        """
        import shutil
        import subprocess
        import tempfile
        from pathlib import Path
        from agent.feature_transplant import transplant_from_repo
        from agent import evolution_engine as _ee

        qpath = self._hgt_queue_path()
        if not qpath.exists():
            return {"ok": False, "reason": "kuyruk yok"}
        try:
            lines = [ln.strip() for ln in qpath.read_text(encoding="utf-8").splitlines()
                     if ln.strip() and not ln.strip().startswith("#")]
        except Exception as e:
            return {"ok": False, "reason": f"kuyruk okunamadı: {e}"}
        if not lines:
            return {"ok": False, "reason": "kuyruk boş"}

        src = lines[0]
        rest = lines[1:]
        # kuyruktan tüket (başarısız da olsa başı al — takılı kalmasın)
        try:
            qpath.write_text("\n".join(rest) + ("\n" if rest else ""), encoding="utf-8")
        except Exception:
            pass

        tmp = None
        repo_dir = Path(src)
        repo_url = src
        if not repo_dir.is_dir():
            # owner/name formu — shallow clone
            if "/" not in src or src.startswith("/") or ".." in src:
                return {"ok": False, "reason": f"geçersiz kaynak: {src[:80]}"}
            try:
                tmp = Path(tempfile.mkdtemp(prefix="los_hgt_"))
                r = subprocess.run(
                    ["git", "clone", "--depth=1", f"https://github.com/{src}.git", str(tmp)],
                    capture_output=True, text=True, timeout=120,
                )
                if r.returncode != 0:
                    shutil.rmtree(tmp, ignore_errors=True)
                    return {"ok": False, "reason": f"klon başarısız: {(r.stderr or '')[:120]}"}
                repo_dir = tmp
                repo_url = f"https://github.com/{src}"
            except Exception as e:
                if tmp:
                    shutil.rmtree(tmp, ignore_errors=True)
                return {"ok": False, "reason": f"klon hata: {e}"}

        def _llm(prompt: str) -> str:
            try:
                return "".join(self.client.complete(prompt, task_type="chat"))
            except Exception as e:
                return f"# LLM hata: {e}"

        try:
            res = transplant_from_repo(repo_dir, _llm, CONFIG.base_dir, repo_url=repo_url,
                                       log=lambda s: self.on_info(f"  HGT: {s}"))
        except Exception as e:
            res = {"ok": False, "reason": str(e)}
        finally:
            if tmp:
                shutil.rmtree(tmp, ignore_errors=True)

        if res.get("ok"):
            self.on_success(f"  🧬 yatay gen: {res.get('module')} ({res.get('name')})")
            try:
                fit = _ee.measure_fitness(CONFIG.base_dir)
                if fit.get("tests_failed", 0) == 0:
                    _e = _ee.accept_generation(fit, note=f"hgt: {res.get('module')}")
                    self.on_success(f"  🧬 NESİL {_e['generation']} → v{_e['version']} (yatay gen)")
            except Exception:
                pass
        else:
            self.on_info(f"  · HGT atlandı: {res.get('reason', '?')[:100]}")
        return res

    def evolve_generations(self, n: int = 3, max_n: int = 10, stall_stop: int = 2,
                           time_budget_sec: int = 600, steps_per_gen: int = 5, lean: bool = True) -> str:
        """OTONOM NESİL DÖNGÜSÜ (organizma evrimi) — zaman-bütçeli, kesintiye dayanıklı:
        Her nesil: fitness ölç → mutasyon (self-edit) → test+fitness → iyileşirse tut
        (versiyon↑), test kırılırsa GÜVENLE geri al, durgunsa dur. Her nesil ANINDA
        günlüğe yazılır (ilerleme kaybolmaz). `time_budget_sec` aşılınca durur; istendiği
        an güvenle kesilebilir. Her nesil `_run_evolution` test kapısından geçer.

        Yavaşlık LLM gidiş-gelişlerinin doğasında — bu yüzden 'hızlı' değil 'güvenli,
        bütçeli, arka planda bırakılabilir' olarak tasarlandı."""
        import time as _t
        from agent import evolution_engine as _ee
        from agent import diary as _diary
        n = max(1, min(int(n), max_n))
        _prompt = ("Kendi kodunda SOMUT, KÜÇÜK ve test edilebilir bir iyileştirme yap: "
                   "eksik bir test ekle, küçük bir hata/kenar durumu düzelt, ya da bir "
                   "fonksiyona değer katan ufak bir iyileştirme. Tek dosya, mevcut testleri BOZMA.")
        # Nesil başına adım sayısını geçici düşür (her nesil daha az LLM çağrısı = hızlı)
        _orig_steps = getattr(CONFIG, "evolution_base_steps", 15)
        self._evo_step_cap = max(2, int(steps_per_gen))   # gerçek adım tavanı (prompt şişirmesin)
        try:
            CONFIG.evolution_base_steps = max(2, int(steps_per_gen))
        except Exception:
            pass
        rows, stall = [], 0
        t0 = _t.time()
        start = _ee.measure_fitness(CONFIG.base_dir)
        # pytest yoksa fitness anlamsız (0 test) — bozuk ölçümle evrim yapma, net dur.
        if not start.get("pytest_ok", True):
            return ("⚠ Evrim yapılamadı: pytest kurulu değil (fitness ölçülemiyor). "
                    "Kur: pip install -r requirements.txt  (ya da pip install pytest)")
        self.on_info(f"🧬 Evrim başlıyor — {n} nesil hedefi, {time_budget_sec}s bütçe "
                     f"(başlangıç fitness {start['score']}, {start['tests_passed']} test)")
        try:
          for gen in range(1, n + 1):
            if getattr(self, "stop_requested", False):
                self.on_info("  ⏹ durduruldu"); break
            if _t.time() - t0 > time_budget_sec:
                self.on_info(f"  ⏱ zaman bütçesi ({time_budget_sec}s) doldu — duruyorum"); break
            base = _ee.measure_fitness(CONFIG.base_dir)
            head = self._git_head()
            self.on_info(f"\n🧬 Nesil {gen}/{n} (fitness {base['score']}, {base['tests_passed']} test)")
            _applied = False
            self._last_evo_file = None   # bu nesilde eklenen _evo test dosyası (untracked)
            try:
                if lean:
                    _cands = self._lean_candidates()
                    if _cands:
                        _target = _cands[(gen - 1) % len(_cands)]   # her nesil sırayla bir dosya
                        # ÖNCE fitness-ÖLÇÜLEBİLİR yol: anlamlı test ekle (tests_passed↑).
                        _ch, _note = self._evolve_add_test(_target)
                        if not _ch:   # test eklenemezse kaynak tweak'e düş (nötr olabilir)
                            _ch, _note = self._evolve_once_lean(_target)
                        _applied = _ch
                        self.on_info(f"  {'✓' if _ch else '·'} {_note}")
                    else:
                        self.on_info("  (yalın hedef yok)")
                else:
                    self._run_evolution(_prompt)
            except Exception as _e:
                self.on_info(f"  nesil hata: {_e}")
            after = _ee.measure_fitness(CONFIG.base_dir)
            # GÜVENLİK: test kırıldıysa bu nesli geri al (los-good mantığı)
            if after.get("tests_failed", 0) > 0 and head:
                self.on_error("  ⛔ test kırıldı — nesil geri alınıyor")
                self._clean_evo_file()      # untracked _evo testini de sil (git reset silmez)
                self._git_reset_hard(head)
                after = base
            improved = after["score"] > base["score"]
            rows.append((gen, base["score"], after["score"], improved))
            # İlerlemeyi ANINDA günlüğe yaz (kesilirse kaybolmasın)
            try:
                _diary.append_entry(f"Evrim nesil {gen}: fitness {base['score']}→{after['score']}"
                                    f" ({'iyileşti' if improved else 'değişmedi'})")
            except Exception:
                pass
            if improved:
                self.on_success(f"  ✓ iyileşme: {base['score']} → {after['score']}")
                stall = 0
                # Yalın mod da nesil kaydetsin (soyağacı/versiyon↑) — eskiden sadece çok-adımlı yol yazıyordu
                if lean and after.get("tests_failed", 0) == 0:
                    try:
                        _e = _ee.accept_generation(after, note="yalın mutasyon")
                        self.on_success(f"  🧬 NESİL {_e['generation']} → v{_e['version']}")
                    except Exception:
                        pass
            else:
                self.on_info(f"  · iyileşme yok ({after['score']})")
                # NÖTR MUTASYON GERİ ALMA: test geçse bile fitness artmadıysa değişikliği
                # TUTMA (çalışma ağacı kirlenmesin, "yalnızca iyileşmeyi tut" sözleşmesi).
                if lean and _applied:
                    self._clean_evo_file()           # untracked _evo testini sil
                    if head:
                        self._git_reset_hard(head)   # kaynak tweak'i geri al
                    self.on_info("  ↩ nötr mutasyon geri alındı (ağaç temiz)")
                stall += 1
            if stall >= 1 and stall < stall_stop:
                # Durgunluk başladığında bir kez yatay gen dene (kuyruk varsa)
                try:
                    hgt = self._horizontal_gene_once()
                    if hgt.get("ok"):
                        stall = 0  # başarılı HGT = yeni gen, stall sıfırla
                        after = _ee.measure_fitness(CONFIG.base_dir)
                        rows.append((gen, base["score"], after["score"], True))
                except Exception as _hgt_e:
                    self.on_info(f"  · HGT hata: {_hgt_e}")
            if stall >= stall_stop:
                self.on_info(f"  🛑 {stall_stop} nesil iyileşme yok — yakınsadı, duruyorum")
                break
        finally:
            CONFIG.evolution_base_steps = _orig_steps   # ayarı geri yükle
            self._evo_step_cap = 0
        final = _ee.measure_fitness(CONFIG.base_dir)
        gained = final["score"] - start["score"]
        return (f"🧬 Evrim bitti: {len(rows)} nesil denendi, fitness {start['score']} → "
                f"{final['score']} ({'+' if gained >= 0 else ''}{gained}). {_ee.summary()}")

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

        _nl = chr(10)  # py3.11: f-string ifadesinde ters eğik çizgi yasak
        _web_blk = ('## INTERNET ARAMASI' + _nl + _web_ctx + _nl + _nl) if _web_ctx else ''
        _exp_blk = (_exp_ctx + _nl + _nl) if _exp_ctx else ''
        base_prompt = (
            f"Kullanici istegi: {user_message}\n\n"
            f"## SENIN KOD TABANIN\n{context}\n\n"
            f"## GECMIS DEGISIKLIKLERIN\n{mem_ctx}\n\n"
            f"{_git_ctx}\n\n"
            f"{_graph_ctx}\n\n"
            f"{_web_blk}"
            f"{_exp_blk}"
            f"## ARAÇLAR\n"
            f"- Once KOD GRAFI bolumundeki dugum/komsulari hedef al; rastgele dosya okuma.\n"
            f"- Dosya okumak icin: <self_read>agent/foo.py</self_read>\n"
            f"- Dosyanin belirli bir bolumunu okumak icin (ONERILEN, buyuk dosyalar):\n"
            f"  <read_range>{{\"path\": \"agent/x.py\", \"start\": 140, \"end\": 180}}</read_range>\n"
            f"- Dosya degistirmek icin (ONERILEN, her boyutta calisir):\n"
            f"  <self_edit>{{\"path\": \"agent/foo.py\", \"old\": \"eski satirlar (aynen)\", \"new\": \"yeni satirlar\", \"reason\": \"sebep\"}}</self_edit>\n"
            f"- Kucuk dosyalarda tam icerik de kullanilabilir:\n"
            f"  <self_edit>{{\"path\": \"agent/foo.py\", \"content\": \"TAM YENI ICERIK\"}}</self_edit>\n\n"
            f"ONEMLI: Buyuk dosyalarda (500+ satir) SADECE old/new modunu kullan. content modu buyuk dosyalarda CALISMAZ.\n\n"
            f"## KRITIK: GERCEK DEGER YAZ\n"
            f"- <self_edit> icine GERCEK degerler yaz. Sablon/placeholder DEGIL.\n"
            f"- YANLIS: {{\"path\": \"...\", \"old\": \"...\"}}  (literal ...)\n"
            f"- DOGRU: {{\"path\": \"agent/foo.py\", \"old\": \"eski satir\", \"new\": \"yeni satir\"}}\n"
            f"- Cift suslu {{{{...}}}} KULLANMA. Tek suslu {{...}} kullan.\n\n"
            f"## CALISMA STRATEJISI (3 FAZ)\n"
            f"### FAZ 1: KESIF\n"
            f"- Hedef dosyayi <self_read> (harita) ve <read_range> (detay) ile incele.\n"
            f"- Kac okuma gerektigine SEN karar ver. Acele etme, tam anla.\n"
            f"- Okuma bitince dogrudan FAZ 2'ye gec.\n\n"
            f"### FAZ 2: KARAR + UYGULAMA\n"
            f"- Anladiktan sonra <self_edit> ile degisikligi yaz.\n"
            f"- Format: {{\"path\":\"...\",\"old\":\"eski satirlar (aynen)\",\"new\":\"yeni satirlar\"}}\n"
            f"- Buyuk degisikliklerde content modu da kullanilabilir.\n\n"
            f"### FAZ 3: DOGRULAMA (otomatik)\n"
            f"- Patch uygulandiktan sonra sistem python sentaksini kontrol eder.\n"
            f"- Hata varsa ROLLBACK yapilir ve sana hata mesaji gelir.\n"
            f"- Bu durumda FAZ 2'ye don, hatayi duzelt, tekrar <self_edit> yaz.\n"
            f"- Basarili olunca gorev biter.\n\n"
            f"## KENDINI GELISTIRME GOREVI\n"
            f"1. GIT RAPORU'nu incele: TODO/FIXME, test eksikleri, sik degisen dosyalar ne anlatiyor?\n"
            f"1b. INTERNET ARAMASI varsa: benzer projelerden/kutuphanelerden fikir al.\n"
            f"2. 3 somut oneri uret: 'agent/X.py dosyasina Y ekle' (kucuk, guvenli, test edilebilir).\n"
            f"3. En kritik ve guvenli olani sec ve FAZ 1-2-3 ile uygula.\n"
            f"4. Oncelik: guvenlik > bug > test > feature > refactor.\n"
            f"5. SADECE okumakla kalma. En az 1 <self_edit> yaz.\n\n"
            f"## KESIN KURALLAR\n"
            f"1. Kullanici DEGISIKLIK istediyse, DONE yazmadan ONCE mutlaka <self_edit>...</self_edit> kullan.\n"
            f"2. <self_edit> icindeki content, dosyanin TAM yeni halidir.\n"
            f"3. Dosyayi once <self_read> ile oku, sonra degistir.\n"
            f"4. SADECE analiz/oneri istendiyse DONE yazabilirsin.\n"
            f"5. Degisiklik istendiyse ve <self_edit> yazmadiysan gorev BASARISIZ sayilir.\n\n"
            f"Simdi istegi yerine getir."
        )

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


            if parsed.kind == Kind.READ_RANGE:
                import json as _j
                try:
                    d = _j.loads(parsed.content)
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
                continue

            if parsed.kind == Kind.SELF_READ:
                path = parsed.content.strip()
                # 3+ okumada durdur
                if _read_count.get(path, 0) >= 2:
                    self.on_info(f"  ⚠ {path} 3+ kez okundu, evrim durduruluyor")
                    return f"⚠ {path} cok kez okundu, evrim tamamlanamadi. Lutfen daha spesifik bir degisiklik isteyin."
                self.on_info(f"  📖 Okunuyor: {path}")
                try:
                    from ui.code_display import activity
                    _a = activity(f"okuyorum: {path}")
                    _a.start()
                    content = self_read_file(path, max_lines=500)
                    _a.stop()
                except Exception:
                    content = self_read_file(path, max_lines=500)
                history.append(f"OKUNAN DOSYA: {path}\n```\n{content[:3000]}\n```")
                # Dongu kirici: ayni dosya 2+ kez okunduysa edit zorla
                _read_count[path] = _read_count.get(path, 0) + 1
                if _read_count[path] >= 2:
                    # 2. okumadan sonra: prompt'u guncelle (self_read yasak)
                    history.append(
                        f"UYARI: {path} zaten {_read_count[path]} kez okundu. "
                        f"Bu dosyayi ARTIK OKUMA. Simdi SADECE <self_edit> ile degisikligi yap."
                    )
                    # Bir sonraki turda LLM'e "self_read yasak" de
                    base_prompt = (
                        base_prompt + "\n\n## UYARI\n"
                        + f"{path} zaten okundu. Harita yeterli olmali. "
                        + f"Detay icin <read_range> kullan veya <self_edit> ile KARAR ver."
                    )
                continue

            if parsed.kind == Kind.TOOL:
                try:
                    tool = parse_tool_call(parsed.content)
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
                    continue
                except Exception as e:
                    history.append(f"HATA: Araç çağrısı: {e}")
                    continue

            if parsed.kind == Kind.SELF_EDIT:
                # ═══ recent_tools: self_edit kaydet (sadece state varsa) ═══
                try:
                    if not hasattr(state, "_recent_tools"):
                        state._recent_tools = []
                    state._recent_tools.append("self_edit")
                    if len(state._recent_tools) > 20:
                        state._recent_tools = state._recent_tools[-20:]
                except NameError:
                    pass  # evrim modunda state yok, sorun degil
                # self_edit: old/new (diff) veya content (tam) modu
                import json, difflib
                _ok = False
                _mode = ""
                _old_s = ""
                _new_s = ""
                _c = ""
                try:
                    d = json.loads(parsed.content)
                    _p = d.get('path', '')
                    _old_s = d.get('old', '') or ''
                    _new_s = d.get('new', '') or ''
                    _c = d.get('content', '') or ''

                    # ═ MOD 1: diff (old + new) — ONERILEN ═
                    if _p and _old_s and _new_s:
                        _mode = "diff"
                        from agent.self_tools import patch_file as _pf
                        _pf(_p, _old_s, _new_s)
                        self.on_info(f'  OK: patch (diff): {_p}')
                        _ok = True

                    # ═ MOD 2: tam icerik ═
                    elif _p and _c:
                        from pathlib import Path
                        t = CONFIG.base_dir / _p
                        if t.exists():
                            _old_text = t.read_text(encoding='utf-8', errors='replace')
                            # KESIK ICERIK: %70'ten kucukse diff uygulama
                            if len(_c) < len(_old_text) * 0.2:
                                self.on_info(f'  icerik kesik ({len(_c)}/{len(_old_text)} bayt), patch uygulanmadi')
                            else:
                                _old = _old_text.splitlines(keepends=True)
                                _new = _c.splitlines(keepends=True)
                                sm = difflib.SequenceMatcher(None, _old, _new)
                                changes = [(tag, i1, i2, j1, j2) for tag, i1, i2, j1, j2 in sm.get_opcodes() if tag != 'equal']
                                if 0 < len(changes) <= 10:
                                    _all_ok = True
                                    for tag, i1, i2, j1, j2 in changes:
                                        ob = ''.join(_old[i1:i2])
                                        nb = ''.join(_new[j1:j2])
                                        if ob and nb:
                                            try:
                                                from agent.self_tools import patch_file as pf
                                                pf(_p, ob, nb)
                                            except Exception as _pe:
                                                self.on_info(f'  patch hata: {_pe}')
                                                _all_ok = False
                                                break
                                    if _all_ok:
                                        self.on_info(f'  OK: self_edit -> patch: {_p} ({len(changes)} blok)')
                                        try:
                                            from agent import codegraph as _cg
                                            self.on_info('  ' + _cg.impact_text(_p).replace(chr(10), ' | ')[:220])
                                        except Exception:
                                            pass
                                        _ok = True
                except Exception as _e:
                    self.on_info(f'  self_edit hata: {_e}')
                try:
                    import json as _j
                    _dbg = _j.loads(parsed.content) if parsed.content.strip().startswith('{') else {}
                    self.on_info(f'  [DEBUG] mode={_mode!r} p={_p!r} old_len={len(_old_s)} new_len={len(_new_s)} c_len={len(_c)} ok={_ok}')
                except Exception as _de:
                    self.on_info(f'  [DEBUG] parse hata: {_de} | raw={parsed.content[:200]!r}')
                # ═══ PATCH SONRASI: TEST + ROLLBACK + COMMIT ═══
                if _ok and _p:
                    try:
                        from agent.test_runner import full_test, git_commit_file
                        from agent.code_memory import get_code_memory

                        _target = CONFIG.base_dir / _p
                        self.on_info(f'  🧪 Testler calisiyor: {_p}')
                        _test_ok, _test_msg = full_test(_target, CONFIG.base_dir)

                        if not _test_ok:
                            self.on_info(f'  ❌ TEST BASARISIZ: {_test_msg[:200]}')
                            import subprocess as _sp
                            _rb = _sp.run(
                                ["git", "checkout", "--", _p],
                                cwd=str(CONFIG.base_dir),
                                capture_output=True, text=True, timeout=10,
                            )
                            if _rb.returncode == 0:
                                self.on_info(f'  ↩ Rollback OK: {_p} eski haline dondu')
                            else:
                                self.on_info(f'  ⚠ Rollback basarisiz: {_rb.stderr[:150]}')
                            try:
                                get_code_memory().record_patch(
                                    file=_p, action=_mode, reason="test failed",
                                    diff=_new_s[:500], tested_ok=False,
                                )
                            except Exception:
                                pass
                            history.append(
                                f'### TEST HATASI: {_p} patch uygulandi ama testler gecmedi. '
                                f'Hata: {_test_msg[:300]}. Rollback yapildi. '
                                f'Simdi hatayi duzelt ve tekrar <self_edit> yaz.'
                            )
                            _ok = False
                            continue
                        else:
                            self.on_info(f'  ✓ Testler OK: {_test_msg[:100]}')
                            _cm_ok, _cm_msg = git_commit_file(
                                _target, CONFIG.base_dir,
                                f"evrim: {_p} ({_mode})"
                            )
                            if _cm_ok:
                                self.on_info(f'  ✓ Kalici: {_cm_msg}')
                                # NESİL: fitness ölç, iyileşmeyse bir üst versiyona geç
                                try:
                                    from agent import evolution_engine as _ee
                                    _fit = _ee.measure_fitness(CONFIG.base_dir)
                                    if _fit.get("tests_failed", 0) == 0:
                                        _entry = _ee.accept_generation(_fit, note=f"{_p} ({_mode})")
                                        self.on_success(
                                            f'  🧬 NESİL {_entry["generation"]} → v{_entry["version"]} '
                                            f'(fitness {_entry["fitness"]}, {_fit["tests_passed"]} test)')
                                except Exception as _ee_e:
                                    self.on_info(f'  (nesil kaydı atlandı: {_ee_e})')
                            else:
                                self.on_info(f'  ⚠ Commit: {_cm_msg[:150]}')
                            try:
                                get_code_memory().record_patch(
                                    file=_p, action=_mode,
                                    reason=str(_dbg.get('reason', ''))[:200] if '_dbg' in dir() else "",
                                    diff=_new_s[:500], tested_ok=True,
                                )
                            except Exception:
                                pass
                            history.append(f'SELF_EDIT OK: {_p} (test+commit)')
                            # KABUL KAPISI: tüm takımı doğrula (başka yeri bozmuş olabilir)
                            try:
                                from agent import acceptance as _acc
                                _acc_ok, _acc_rep = _acc.verify(CONFIG.base_dir, self.on_info)
                                if not _acc_ok:
                                    self.on_info(_acc_rep)
                                    return (f'⚠ Evrim: {_p} commit edildi AMA kabul doğrulaması '
                                            f'BAŞARISIZ — bir sonraki turda düzeltilmeli.\n{_acc_rep[:400]}')
                                return f'✅ Evrim tamamlandi: {_p} guncellendi, test edildi, commit edildi ve TÜM testler geçti.'
                            except Exception:
                                return f'Evrim tamamlandi: {_p} guncellendi, test edildi ve commit edildi.'
                    except Exception as _te:
                        self.on_info(f'  ⚠ Test/commit hatasi: {_te}')

                if _ok:
                    history.append(f'SELF_EDIT->PATCH: {_p}')
                    return f'Evrim tamamlandi: {_p} guncellendi (test atlandi)'
                else:
                    self.on_info('  HATA: self_edit uygulanamadi.')
                    history.append('HATA: self_edit uygulanamadi. Dogru format: {"path":"...","old":"...","new":"..."}')
                    continue

            if parsed.kind == Kind.DONE:
                change_words = ["ekle", "duzelt", "sil", "yaz", "degistir", "guncelle", "kaldir"]
                wants_change = any(w in user_message.lower() for w in change_words)
                _total_reads = sum(_read_count.values()) if _read_count else 0
                if wants_change and _total_reads >= 3:
                    self.on_info("  ⚠ 3+ okuma yapildi, DONE yasak. self_edit zorunlu.")
                    history.append(
                        "### HATA: En az 3 okuma yaptin. ARTIK DONE YAZAMAZSIN. "
                        "Simdi <self_edit>{\"path\":\"...\",\"old\":\"eski satirlar\",\"new\":\"yeni satirlar\"} ile degisikligi yaz."
                    )
                    continue
                if wants_change and step < _evo_max:
                    self.on_info("  ⚠ Degisiklik istendi ama self_edit yapilmadi, tekrar...")
                    history.append(
                        "### HATA: Onceki cevabinda <self_edit> yoktu. "
                        "Simdi <self_edit>{\"path\":\"...\",\"old\":\"eski satirlar\",\"new\":\"yeni satirlar\"} ile degisikligi yaz."
                    )
                    continue
                # Secenekleri/son mesaji context'e kaydet (sonraki "1", "2" secimleri icin)
                try:
                    final_msg = _final_clean(raw) or "Analiz tamamlandi."
                    self.context.data['last_assistant_msg'] = final_msg[:2000]
                    self.context.save()
                except Exception:
                    final_msg = _final_clean(raw) or "Analiz tamamlandi."
                return final_msg

            # COMMAND veya CHAT → history'ye ekle, devam
            history.append(f"ONCEKI CEVAP ({parsed.kind.value}): {parsed.content[:500]}")
            continue

        return f"Evrim tamamlanamadi ({_evo_max} tur denendi)."
