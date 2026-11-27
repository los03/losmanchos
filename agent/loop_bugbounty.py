# -*- coding: utf-8 -*-
"""AgentLoop parcasi: Bug bounty kisayolu, oz elestiri ve MethodRunner sarmalayicisi.

agent/loop.py'den ayrildi (evrim yamalari tek dev dosyada cakismasin diye).
Metotlar AgentLoop'a mixin olarak eklenir; self.* ayni nesnedir."""
import logging

from config import CONFIG
from agent import executor

log = logging.getLogger("los.loop")


BB_NO_TARGET_MSG = ("🎯 Hedef belirtilmedi. Lütfen taranacak adresi AÇIKÇA yaz "
                    "(örn: `testphp.vulnweb.com adresine pasif bug bounty yap`).\n"
                    "⚠ Yalnızca YETKİLİ hedefler: kendi sistemin, bilerek açık test siteleri "
                    "(testphp.vulnweb.com, demo.testfire.net) ya da kapsamındaki bir program.")

# test adı -> mesajda aranan anahtar kelimeler (sıra/küme sonucu değiştirmez)
BB_KEYWORDS = {
    "sqli": ["sql", "sqli", "injection"],
    "xss": ["xss", "script", "cross"],
    "headers": ["baslik", "başlık", "header", "csp", "hsts", "x-frame"],
    "dir": ["dizin", "directory", "listeleme", "listing", "robots"],
    "subdomains": ["subdomain", "alt alan", "altdomain"],
    "api": ["api", "swagger", "graphql", "openapi"],
    "tech": ["tech", "teknoloji", "fingerprint", "stack"],
    "git": [".git", "env dosyasi", ".env", "backup", "hassas dosya", "leak"],
    "cors": ["cors"],
    "redirect": ["redirect", "yonlendirme", "acik yonlendirme", "open redirect"],
    "idor": ["idor"],
    "ratelimit": ["rate limit", "ratelimit", "hiz limiti"],
    "ssrf": ["ssrf"],
    "jwt": ["jwt", "token", "alg none"],
}
BB_DEFAULT_WANT = frozenset({"sqli", "xss", "headers", "subdomains", "api", "tech",
                             "git", "cors", "redirect", "idor", "ratelimit", "ssrf", "jwt"})


def parse_bb_request(user_message):
    """Mesajdan (hedef_url, test_kümesi) çıkar. Hedef yoksa (None, set()).

    Önceki mesajdaki URL'yi ASLA otomatik almaz (yanlış/izinsiz hedefe kaymasın).
    Test belirtilmediyse tam kapsam (BB_DEFAULT_WANT).
    """
    import re as _re
    text = user_message or ""
    low = text.lower()
    m = _re.search(r'(https?://[^\s]+|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})', text)
    if not m:
        return None, set()
    target = m.group(1).rstrip(".,;)")
    if not target.startswith("http"):
        target = "http://" + target
    want = {name for name, kws in BB_KEYWORDS.items() if any(k in low for k in kws)}
    if not want:
        want = set(BB_DEFAULT_WANT)
    return target, want


def format_scan_findings(scan):
    """Tarama bulgularını metne çevir. Döner: (result_output, ua_log)."""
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
    return result_output, ua_log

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

        # 1) Hedef + 2) istenen testler (saf mantık: parse_bb_request)
        target, want = parse_bb_request(user_message)
        if target is None:
            return BB_NO_TARGET_MSG

        self.on_info(f"🔍 Hedef: {target}")

        self.on_info(f"🔍 Testler: {', '.join(sorted(want))}")

        _recon = self._bb_recon(target)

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
            result_output, ua_log = format_scan_findings(scan)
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

        self._bb_report(target, scan)

        self._bb_reach_plan(target, result_output)
        if ua_log:
            self.on_info("🔍 UA: " + ua_log[:300])

        raw = self._bb_interpret(target, want, result_output)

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

    def _bb_recon(self, target):
        """Hibrit recon (crt.sh/wayback/nmap paralel) + LLM analiz. Döner: recon dict | None."""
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
            from ui.code_display import activity as _activity
            self.on_info(f"🔬 Recon basliyor: {_domain}")
            self.on_info(f"   Araclar: {[k for k,v in _tools.items() if v] or 'yok'}")
            # PARALEL recon: crt.sh/wayback/nmap eşzamanlı, her birine ayrı zaman aşımı
            # (biri takılırsa/resetlenirse diğerleri beklemez)
            try:
                from agent.bugbounty import parallel_recon
                with _activity("recon (crt.sh + wayback + nmap paralel)"):
                    _pr = parallel_recon(_domain, _tools, log=self.on_info)
                _recon["subdomains"].extend(_pr.get("subdomains", []))
                _recon["wayback"] = _pr.get("wayback", [])
                _recon["ports"] = _pr.get("ports", [])
            except Exception as _e:
                self.on_info(f"   recon hata: {_e}")
            # LLM analiz
            try:
                with _activity("LLM: recon verisi analiz ediliyor"):
                    _analysis = analyze_with_llm(_recon, self.client, log=self.on_info)
                self.on_info(f"   LLM: {_analysis.get('summary','-')[:120]}")
                if _analysis.get("interesting"):
                    self.on_info(f"   Ilginc: {_analysis['interesting'][:5]}")
                _recon["llm_analysis"] = _analysis
            except Exception as _e:
                self.on_info(f"   LLM analiz hata: {_e}")
        except Exception as _re_err:
            self.on_info(f"⚠ Recon atlandi: {type(_re_err).__name__}: {_re_err}")
        return _recon

    def _bb_report(self, target, scan):
        """Bulgu varsa LLM ile HackerOne raporu yaz (hata yutulur)."""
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

    def _bb_reach_plan(self, target, result_output):
        """Hedefe erişim sorunu varsa LLM'den plan iste (hata yutulur)."""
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

    def _bb_interpret(self, target, want, result_output):
        """Ham veriyi LLM ile yorumlat. Hata olursa ham sonuçla döner."""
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
        return raw

    def _self_critique(self, task_summary: str, findings: str = "", task_type: str = "genel") -> str:
        """Gorev sonrasi oz elestiri: kalite, kapsam, aksiyon, sonraki adimlar."""
        has_findings = bool(findings and findings.strip() and findings.strip() != "(bulgu yok)")
        grounding_rule = (
            "KATI KURAL: Sadece yukaridaki YAPILANLAR ve BULGULAR metninde YAZILI olan seye dayan. "
            "Genel guvenlik tavsiyesi, 'egitim/test hedefi olabilir', 'temiz sonuc guvenli demek degildir', "
            "'dar wordlist/kelime listesi olabilir' gibi EZBERLENMIS KALIP cumleler YAZMA. "
            "Boyle bir cumle yazmadan once kendine sor: bu bilgi yukaridaki metinde var mi? Yoksa yazma.\n"
        )
        if not has_findings:
            grounding_rule += (
                "BULGU YOK: Bu durumda spekulasyon yapma. Sadece 'Bulgu bulunamadi, X taranmis olabilir "
                "ama veri bunu dogrulamiyor' tarzinda NOTR bir cumle yaz, genel tavsiye EKLEME.\n"
            )
        prompt = (
            "Bir gorevi bitirdin. Simdi KENDINI DURUSTCE ELESTIR.\n\n"
            "GOREV TURU: " + task_type + "\n"
            "YAPILANLAR:\n" + (task_summary or "(ozet yok)")[:1500] + "\n\n"
            "BULGULAR:\n" + (findings or "(bulgu yok)")[:1000] + "\n\n"
            + grounding_rule + "\n"
            "Su 2 bolumu yanitla (Turkce, kisa):\n\n"
            "1. KALITE_KAPSAM (en fazla 2 cumle): Isi yeterince iyi yaptim mi? Neyi atladim? "
            "SADECE yukaridaki veriye dayanarak cevap ver.\n\n"
            "2. AKSIYONLAR: Simdi uygulanabilir, SOMUT, TEK SATIRLIK aksiyonlari listele. "
            "Her aksiyon YAPILANLAR/BULGULAR icindeki somut bir seye (parametre adi, yol, Finding) atif yapmali. "
            "Genel/soyut aksiyon yazma ('daha fazla test et' GECERSIZ). "
            "Her satir '- ' ile baslasin ve bir FIIL icersin (test et, dene, kontrol et, incele, calistir, dogrula). "
            "En fazla 3 madde. Ornek:\n"
            "- Ayni parametrede farkli XSS payload varyantlarini dene\n"
            "- Stored XSS icin yorum formunu test et\n"
            "- DOM XSS icin innerHTML sink'lerini incele\n\n"
            "Eger daha fazla aksiyon yoksa veya is yeterince iyiyse sadece 'AKSIYON YOK' yaz.\n"
            "DURUST ol, ovgu yazma."
        )
        try:
            raw = self._ask(prompt, task_type="chat")
            return raw.strip() if raw else ""
        except Exception as e:
            return "Oz elestiri alinamadi: " + str(e)

    def _iterative_improve(self, task_summary: str, findings: str, task_type: str = "genel",
                            max_iter: int = 10, target: str = "", extra_context: str = "") -> str:
        """LLM kararli iterasyon: her turda 'devam mi dur mu' LLM soyler. Akilli durma."""
        import re as _re
        seen = []
        log_lines = []
        current_findings = findings
        current_summary = task_summary
        consecutive_no_new = 0
        hard_cap = 10  # LLM ne derse desin bu kadar turdan fazla donmez

        for i in range(1, hard_cap + 1):
            self.on_info(f"🪞 Oz elestiri {i} (dinamik)...")
            crit = self._self_critique(current_summary, current_findings, task_type)
            if not crit:
                log_lines.append(f"Tur {i}: elestiri alinamadi -> durdu")
                break

            crit_low = crit.lower()
            # LLM "aksiyon yok" dedi mi?
            if "aksiyon yok" in crit_low or "aksiyon_yok" in crit_low or "eylem yok" in crit_low:
                log_lines.append(f"Tur {i}: 'aksiyon yok' -> durdu")
                break

            # Aksiyon cikar
            actions = []
            for line in crit.split("\n"):
                ln = line.strip()
                if not (ln.startswith("- ") or ln.startswith("* ") or
                        (len(ln) > 2 and ln[0].isdigit() and ln[1] in ".)")):
                    continue
                ln = ln.lstrip("-*–—0123456789. )(").strip().rstrip("*: ").strip()
                if 25 <= len(ln) <= 300:
                    actions.append(ln)

            # Fiil filtresi (gevsek)
            bad_starts = ("kalite", "kapsam", "aksiyon", "sonraki", "ozet", "özet",
                          "genel not", "not:", "bulgu", "tur ", "test sonucu")
            actions = [a for a in actions if not any(a.lower().startswith(b) for b in bad_starts)][:5]

            if not actions:
                log_lines.append(f"Tur {i}: somut aksiyon yok -> durdu")
                break

            # Ayni aksiyon tekrar kontrolu
            new_actions = []
            for a in actions:
                key = a[:50].lower()
                if key not in [x[:50].lower() for x in seen]:
                    new_actions.append(a)
                    seen.append(a)
            if not new_actions:
                consecutive_no_new += 1
                log_lines.append(f"Tur {i}: yeni aksiyon yok (ardisik {consecutive_no_new})")
                if consecutive_no_new >= 2:
                    log_lines.append(f"Tur {i}: 2 turdur yeni aksiyon yok -> durdu")
                    break
                continue
            consecutive_no_new = 0

            log_lines.append(f"Tur {i}: {len(new_actions)} aksiyon -> uygulaniyor")

            # Aksiyonlari uygula
            applied_summary = []
            for act in new_actions[:3]:
                self.on_info(f"   🔧 {act[:55]}...")
                try:
                    from agent.executor import _is_destructive
                    if _is_destructive(act):
                        applied_summary.append("(riskli, atlandi)")
                        continue
                except Exception:
                    pass

                ctx_lines = []
                if target:
                    ctx_lines.append("Hedef URL: " + target)
                if extra_context:
                    ctx_lines.append("Ek baglam: " + extra_context[:300])
                ctx_block = "\n".join(ctx_lines) + "\n\n" if ctx_lines else ""

                act_prompt = (
                    ctx_block
                    + "Su somut guvenlik testi aksiyonunu UYGULA (yikici komut YASAK):\n"
                    + act + "\n\n"
                    f"Termux: /tmp YOK. Gecici dosya icin once 'mkdir -p {CONFIG.work_dir}' "
                    "ve oraya yaz.\n"
                    "Sadece su formatta cevap ver:\n"
                    "```bash\n<komut>\n```\n"
                    "Komut yoksa 'KOMUT_YOK: <kisa neden>' yaz."
                )
                try:
                    raw = self._ask(act_prompt, task_type="command")
                    m = _re.search(r"```(?:bash|sh)?\s*\n(.*?)```", raw or "", _re.DOTALL)
                    if m:
                        cmd = m.group(1).strip()
                        if cmd and not _is_destructive(cmd):
                            from agent.errfix import run_with_recovery
                            res, _trace = run_with_recovery(
                                act, cmd, executor.run,
                                lambda _p: self._ask(_p, task_type="command"),
                                _is_destructive, self.on_info, str(CONFIG.work_dir))
                            out = (res.output or "").strip()
                            if not out and not res.ok:
                                out = "(cikti yok, kod " + str(res.exit_code) + ")"
                            applied_summary.append(f"{act[:30]}: [{_trace}] {out[:150]}")
                            current_findings = (current_findings + "\n" + out)[:2000]
                        else:
                            applied_summary.append(f"{act[:30]}: riskli atlandi")
                    else:
                        km = _re.search(r"KOMUT_YOK:\s*(.+)", raw or "")
                        applied_summary.append(f"{act[:30]}: atlandi ({(km.group(1)[:60] if km else 'komut yok')})")
                except Exception as e:
                    applied_summary.append(f"{act[:30]}: hata {str(e)[:60]}")

            log_lines.append(f"Tur {i} sonuc: " + " | ".join(applied_summary)[:400])
            current_summary = current_summary + "\n" + " ".join(applied_summary)[:500]

            # --- LLM'e sor: devam mi dur mu? ---
            if i >= 1:  # en az 1 tur sonra sor
                decide_prompt = (
                    "Bir guvenlik testi iterasyonundasin.\n\n"
                    "OZET: " + current_summary[:800] + "\n\n"
                    "SON BULGULAR: " + (current_findings or "")[:600] + "\n\n"
                    "SU AN: " + str(i) + ". turdayiz (max " + str(hard_cap) + ").\n\n"
                    "KATI KURAL: 'tum kategoriler tamamlandi' veya buna benzer bir "
                    "tamamlanma iddiasi yazma, EGER o kategoriye ait somut bir sonuc "
                    "(Finding, HTTP yaniti, 'bulgu yok' notu) OZET veya SON BULGULAR "
                    "icinde GECMIYORSA. Metinde hic adi gecmeyen bir test kategorisini "
                    "'tamamlandi/yapildi' sayma - boyle bir kategori icin 'bu kategoriye "
                    "ait veri yok, henuz calistirilmamis olabilir' de, ve bunu DUR degil "
                    "DEVAM gerekcesi olarak kullan.\n\n"
                    "Karar ver: daha fazla iterasyon gerekli mi?\n"
                    "SADECE su iki formattan biriyle cevap ver:\n"
                    "DEVAM: <1-5 arasi sayi> <kisa neden>\n"
                    "veya\n"
                    "DUR: <kisa neden>\n\n"
                    "DUR diyorsan neden yeterli oldugunu yaz, VE yukaridaki OZET/SON "
                    "BULGULAR icinde bu nedeni destekleyen somut bir referans ver. "
                    "DEVAM diyorsan kac tur daha gerektigini yaz."
                )
                try:
                    decision = self._ask(decide_prompt, task_type="chat") or ""
                    decision_stripped = decision.strip()
                    self.on_info(f"   🤔 LLM karari: {decision_stripped[:100]}")
                    log_lines.append(f"Tur {i} LLM karari: {decision_stripped[:120]}")

                    # DUR karari
                    if decision_stripped.upper().startswith("DUR"):
                        log_lines.append(f"Tur {i}: LLM 'DUR' dedi -> durdu")
                        break

                    # DEVAM: <sayi>
                    m_cont = _re.search(r"DEVAM[:\s]+(\d+)", decision_stripped, _re.IGNORECASE)
                    if m_cont:
                        remaining = int(m_cont.group(1))
                        if remaining <= 0:
                            log_lines.append(f"Tur {i}: LLM 'DEVAM: 0' -> durdu")
                            break
                        if i >= remaining + i - 1:  # guvenlik: toplam hard_cap'i gecmesin
                            pass
                        # Kalan tur sayisini logla
                        log_lines.append(f"Tur {i}: LLM {remaining} tur daha dedi")
                except Exception as e:
                    log_lines.append(f"Tur {i}: LLM karar hatasi {e}")

            # Token butcesi
            try:
                if self.stats and self.stats.get("tokens", 0) > getattr(CONFIG, "token_budget", 100000) * 0.85:
                    log_lines.append(f"Tur {i}: token %85 -> durdu")
                    break
            except Exception:
                pass

            # Kullanici durdurma
            if getattr(self, "stop_requested", False):
                log_lines.append(f"Tur {i}: kullanici durdurdu")
                break

        return "\n".join(log_lines)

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

        # Tembel skill: göreve uyan skill varsa TAM içeriğini yükle (talep üzerine)
        try:
            from agent import skillbook
            for _sn in skillbook.match(user_message, k=1):
                _sc = skillbook.load(_sn)
                if _sc:
                    full_task += f"\n\n[SKILL: {_sn}]\n{_sc[:1500]}"
                    self.on_info(f"   📙 Skill yüklendi: {_sn}")
        except Exception:
            pass

        _mem_summary = ""
        try:
            # Hedefe/göreve İLGİLİ öğrenilmiş bilgiyi yükle (ezber değil, bağlamsal)
            _mem_query = (target or "") + " " + (user_message or "")
            _mem_summary = self.memory.summary(query=_mem_query.strip()) or ""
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
            learn_key=user_message,   # strateji/skill TEMİZ ham istekle kaydedilsin
        )
        result = runner.run()

        try:
            for note in runner.memory_notes:
                if note and len(note) > 20:
                    # Doğrulanmış BULGU -> yüksek güvenli ders; genel not -> düşük güven
                    if note.strip().upper().startswith("BULGU"):
                        self.memory.add_lesson(f"[bulgu] {note[:300]}")
                        try:
                            from agent.obsstore import get_store
                            get_store().record("bulgu", note[:200], note, target=target or "")
                        except Exception:
                            pass
                    else:
                        self.memory.add_fact(f"[method] {note[:300]}", confidence=0.3)
            if runner.memory_notes:
                self.on_success(f"   🧠 {len(runner.memory_notes)} not bellege yazildi")
        except Exception:
            pass

        return result
