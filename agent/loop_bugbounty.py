"""AgentLoop mixin: _run_bugbounty_shortcut (loop.py'den ayrıldı)."""



class BugBountyMixin:
    def _run_bugbounty_shortcut(self, user_message: str) -> str:
        """Akilli bug bounty: hedef + test turlerini kullanici mesajindan cikarir."""
        # === TUM DEGISKENLERI BASTA TANIMLA (try/except guvenligi) ===
        result_output = ""
        ua_log = ""
        scan = None
        result_lines = []
        result = None

        # Baslangic degeri (try/except icin)
        result_output = ""
        scan = None
        import re as _re, os as _os, tempfile as _tmp
        low = (user_message or "").lower()

        # 1) Hedef URL
        m = _re.search(r'(https?://[^\s]+|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', user_message or "")
        target = (m.group(1) if m else "http://demo.testfire.net").rstrip(".,;)")
        if not target.startswith("http"):
            target = "http://" + target

        # 2) Istenen testler
        want = set()
        if any(k in low for k in ["sql", "sqli", "injection"]):
            want.add("sqli")
        if any(k in low for k in ["xss", "script", "cross"]):
            want.add("xss")
        if any(k in low for k in ["baslik", "başlık", "header", "csp", "hsts", "x-frame"]):
            want.add("headers")
        if any(k in low for k in ["dizin", "directory", "listeleme", "listing", "robots"]):
            want.add("dir")
        if any(k in low for k in ["subdomain", "alt alan", "altdomain"]):
            want.add("subdomains")
        if any(k in low for k in ["api", "swagger", "graphql", "openapi"]):
            want.add("api")
        if any(k in low for k in ["tech", "teknoloji", "fingerprint", "stack"]):
            want.add("tech")
        if any(k in low for k in [".git", "env dosyasi", ".env", "backup", "hassas dosya", "leak"]):
            want.add("git")
        if any(k in low for k in ["cors"]):
            want.add("cors")
        if any(k in low for k in ["redirect", "yonlendirme", "acik yonlendirme", "open redirect"]):
            want.add("redirect")
        if any(k in low for k in ["idor"]):
            want.add("idor")
        if any(k in low for k in ["rate limit", "ratelimit", "hiz limiti"]):
            want.add("ratelimit")
        if any(k in low for k in ["ssrf"]):
            want.add("ssrf")
        if any(k in low for k in ["jwt", "token", "alg none"]):
            want.add("jwt")
        if not want:
            want = {"sqli", "xss", "headers", "subdomains", "api", "tech",
                     "git", "cors", "redirect", "idor", "ratelimit", "ssrf", "jwt"}  # varsayilan: tam kapsam

        self.on_info(f"🔍 Hedef: {target}")

        self.on_info(f"🔍 Testler: {', '.join(sorted(want))}")

        # ═══ HIBRIT: RECON + LLM ANALIZ (tarama oncesi) ═══
        _recon = None
        try:
            from agent.bugbounty import (
                recon_crtsh, recon_wayback, recon_nmap,
                detect_tools, analyze_with_llm,
            )
            from urllib.parse import urlparse as _urlparse
            _u = _urlparse(target)
            _domain = _u.netloc.split(":")[0] or target.replace("http://","").replace("https://","").split("/")[0]
            _tools = detect_tools()
            _recon = {"target": target, "domain": _domain,
                      "subdomains": [], "wayback": [], "ports": []}
            self.on_info(f"🔬 Recon basliyor: {_domain}")
            self.on_info(f"   Araclar: {[k for k,v in _tools.items() if v] or 'yok'}")
            # crt.sh
            try:
                _subs = recon_crtsh(_domain, log=self.on_info)
                _recon["subdomains"].extend(_subs)
                self.on_info(f"   crt.sh: {len(_subs)} subdomain")
            except Exception as _e:
                self.on_info(f"   crt.sh hata: {_e}")
            # wayback
            try:
                _wb = recon_wayback(_domain, log=self.on_info)
                _recon["wayback"] = _wb
                self.on_info(f"   wayback: {len(_wb)} URL")
            except Exception as _e:
                self.on_info(f"   wayback hata: {_e}")
            # nmap (varsa)
            if _tools.get("nmap"):
                try:
                    _ports = recon_nmap(_domain, log=self.on_info)
                    _recon["ports"] = _ports
                    self.on_info(f"   nmap: {len(_ports)} port")
                except Exception as _e:
                    self.on_info(f"   nmap hata: {_e}")
            # LLM analiz
            try:
                _analysis = analyze_with_llm(_recon, self.client, log=self.on_info)
                self.on_info(f"   LLM: {_analysis.get('summary','-')[:120]}")
                if _analysis.get("interesting"):
                    self.on_info(f"   Ilginc: {_analysis['interesting'][:5]}")
                _recon["llm_analysis"] = _analysis
            except Exception as _e:
                self.on_info(f"   LLM analiz hata: {_e}")
        except Exception as _re_err:
            self.on_info(f"⚠ Recon atlandi: {type(_re_err).__name__}: {_re_err}")

        # ═══ YENI: muhakemeli motor (recon HAZIR, simdi cagir) ═══
        try:
            _extra = f"Istenen testler: {', '.join(sorted(want))}" if want else ""
            _method_result = self._run_with_method(
                user_message, target=target,
                extra_context=_extra,
                recon=_recon,
            )
            return _method_result
        except Exception as _me:
            import traceback; traceback.print_exc()
            self.on_info(f"⚠ Yeni motor hata verdi, eski yola donuluyor: {_me}")

        # 3) Python test scripti
        want_lit = repr(sorted(want))
        # === GENEL TARAYICI: agent/scanner.py ===
        try:
            from agent.scanner import Scanner, ParallelScanner
        except Exception as e:
            return "Tarayici yuklenemedi: " + str(e)

        try:
            self.on_info("🔍 Tarayici basliyor...")
            scanner = ParallelScanner(target, timeout=8, agent_loop=self, max_workers=10)
            self.on_info("🔍 Hedef kontrol ediliyor...")
            scan = scanner.run(kinds=want, show_progress=True, recon_context=_recon)
            self.on_info(f"🔍 Tarama bitti: {len(scan.findings)} bulgu")

            # Bulgulari string'e cevir (try ICINDE, except'ten ONCE)
            result_lines = []
            for f in scan.findings:
                state = "BULUNDU" if getattr(f, "ok", False) else "temiz"
                sev = f" [{getattr(f, 'severity', 'info')}]" if getattr(f, "ok", False) else ""
                result_lines.append(f"[{state}]{sev} {getattr(f, 'kind', '?')} -> {getattr(f, 'detail', '')}")
                ev = getattr(f, "evidence", "")
                if ev:
                    result_lines.append(f"   kanit: {str(ev)[:120]}")
            result_output = "\n".join(result_lines)
            ua_log = "\n".join(scan.ua_tested[-3:]) if getattr(scan, "ua_tested", None) else ""
        except Exception as _scan_err:
            import traceback
            self.on_info(f"⚠ Tarama hatasi: {type(_scan_err).__name__}: {_scan_err}")
            try:
                traceback.print_exc()
            except Exception:
                pass
            return f"Tarama yapilamadi: {_scan_err}"

        if not result_output:
            result_output = "(tarama sonucu alinamadi)"
        self.on_info("🔍 Test Ciktisi:")
        for _ln in result_output.splitlines():
            self.on_info(_ln.replace("\r", ""))

        # ═══ HIBRIT: LLM HackerOne raporu ═══
        _bug_report = ""
        try:
            from agent.bugbounty import write_bug_report
            _found = [f for f in scan.findings if getattr(f, "ok", False)]
            if _found:
                self.on_info("📝 HackerOne raporu yaziliyor...")
                _bug_report = write_bug_report(target, _found, self.client, log=self.on_info)
                if _bug_report:
                    self.on_info("─" * 50)
                    for _rl in _bug_report.splitlines()[:40]:
                        self.on_info(_rl)
                    self.on_info("─" * 50)
        except Exception as _rep_err:
            self.on_info(f"⚠ Rapor atlandi: {type(_rep_err).__name__}: {_rep_err}")

        # === ERISIM SORUNU: PLAN CIKAR ===
        try:
            has_reach_issue = "Hedef Erişimi" in result_output or "erisilemedi" in result_output.lower()
            if has_reach_issue:
                self.on_info("🧭 Erisim sorunu tespit edildi, plan cikariliyor...")
                plan_prompt = (
                    "Su guvenlik testi hedefi erisilemedi:\n"
                    + result_output[:1500] + "\n\n"
                    "Hedef: " + target + "\n\n"
                    "Gorev: DURUMU ANALIZ ET ve NE YAPILMASI GEREKTIGINI PLANLA.\n"
                    "Hedefi DEGISTIRME. Sadece mevcut hedefe nasil erisilecegini planla.\n\n"
                    "Format (Turkce, kisa):\n"
                    "1. DURUM: (1-2 cumle, ne oldu)\n"
                    "2. SEBEP: (muhtemel nedenler, madde madde)\n"
                    "3. PLAN: (yapilmasi gerekenler, sirali, her biri tek satir)\n"
                    "4. SORU: (kullaniciya sorulmasi gereken sey varsa)"
                )
                plan_raw = self._ask(plan_prompt, task_type="chat")
                if plan_raw:
                    try:
                        from ui.render import report_box
                        report_box(plan_raw.strip(), title="🧭 ERİŞİM PLANI", bg="on #1a1500")
                    except Exception:
                        self.on_info(plan_raw)
        except Exception as e:
            self.on_info(f"Plan hatasi: {e}")
        if ua_log:
            self.on_info("🔍 UA: " + ua_log[:300])

        # 4) LLM yorumu (Scanner sonucu result_output'ta zaten hazir)
        prompt = (
            f"Hedef: {target}\n"
            f"İstenen testler: {sorted(want)}\n\n"
            f"Test sonuçları (HAM VERİ):\n{result_output[:2000]}\n\n"
            f"Sen bir güvenlik araştırmacısısın. Bunları DÜRÜST ve NET yorumla.\n\n"
            f"KATI KURAL: Sadece yukarıdaki HAM VERİ'de yazılı olan şeye dayan (gerçek hata mesajları, "
            f"denenen yollar/parametreler, HTTP kodları, bağlantı durumları). 'Açık bulunamadı ancak tam "
            f"güvenlik anlamına gelmez', 'wordlist sınırlı olabilir', 'bu yüzeysel bir testtir' gibi "
            f"EZBERLENMİŞ KALIP cümleler YAZMA. Böyle bir cümle yazmadan önce kendine sor: bu bilgi HAM "
            f"VERİ'de var mı? Yoksa yazma.\n\n"
            f"- Her bulgu için: tür, etki, önem (CVSS tahmini), çözüm önerisi — HAM VERİ'deki gerçek "
            f"detaya (hata mesajı, yol, kod) atıfla.\n"
            f"- Bulunamayan/başarısız testler için: HAM VERİ'deki gerçek nedeni yaz (örn. 'Recv failure: "
            f"Connection reset by peer', 'wordlist aracı kurulu değil'), genel uyarı EKLEME.\n"
            f"- Sadece yapılan testleri yorumla, yapılmayanları uydurma.\n"
            f"- Kısa tut (en fazla 8-10 madde). Türkçe yaz."
        )

        chunks = []
        try:
            for chunk in self.client.complete(prompt, system_prompt=self._system_prompt(), task_type="chat"):
                chunks.append(chunk)
            raw = "".join(chunks)
        except Exception as e:
            raw = f"LLM Hatası: {e}\n\nHam sonuç:\n{result_output[:1500]}"

        try:
            from ui.render import report_box
            report_box(raw, title="🔍 GÜVENLİK TESTİ", bg="on #1a0a0a")
        except Exception:
            self.on_info(raw)

        # Iterasyonlu oz elestiri + uygulama (max 3 tur, akilli durma)
        try:
            _loop_log = self._iterative_improve(
                task_summary="Guvenlik testi: hedef=" + target + ", testler=" + str(sorted(want)),
                findings=result_output[:1500],
                task_type="guvenlik testi",
                max_iter=10,
                target=target,
                extra_context="Yapilan testler: " + str(sorted(want)),
            )
            if _loop_log:
                try:
                    from ui.render import report_box
                    report_box(_loop_log, title="🪞 ÖZ ELEŞTİRİ DÖNGÜSÜ", bg="on #0d1f0d")
                except Exception:
                    self.on_info(_loop_log)
        except Exception as e:
            self.on_info("Oz elestiri dongusu hatasi: " + str(e))

        return raw
