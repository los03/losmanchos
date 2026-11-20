"""MethodRunner — uzmanlik metodolojisini adim adim uygulayan genel motor.

Alan bagimsiz. expert.py'den gelen 'steps' karar agacini uygular.
Her adimda:
  1. _execute  -> somut eylem (HTTP istegi / shell komutu / dosya islemi / ...)
  2. _observe  -> sonucu yapilandirilmis gozleme cevir
  3. _decide   -> LLM'e 'ne gordun, sonraki ne' sor
  4. _remember -> anlamli gozlemi memory'ye yaz

Takilinca (adim cozulemediyse) ask_user ile kullaniciya seçenekli soru sorar.
"""

import json
import re
from dataclasses import dataclass, field
from typing import Optional, Callable

try:
    import requests
    requests.packages.urllib3.disable_warnings()
    HAS_REQUESTS = True
except Exception:
    HAS_REQUESTS = False


# ═══════════════════════════════════════════════════════════════
# Veri yapilari
# ═══════════════════════════════════════════════════════════════

@dataclass
class Observation:
    """Bir adimin sonucu — UC TURDEN biri."""
    kind: str               # "success" | "error_response" | "no_response" | "skipped"
    detail: str = ""        # insan-okur ozet
    status: int = 0         # HTTP status (varsa)
    body_excerpt: str = ""  # yanit govdesinden ilk ~800 char (varsa)
    reason: str = ""        # no_response sebebi: timeout / reset / dns / ssl / unknown
    payload_sent: str = ""  # ne gonderildi (reproducibility)
    extra: dict = field(default_factory=dict)
    finding: dict = field(default_factory=dict)   # {var,severity,type,evidence}


@dataclass
class StepResult:
    step_idx: int
    action: str
    observation: Observation
    decision: str = ""       # LLM'in karari: "devam" | "tekrar" | "atla" | "dur" | serbest
    next_action: str = ""    # LLM'in onerdigi sonraki somut eylem
    resolved: bool = False   # bu adim basariyla tamamlandi mi


class MethodRunner:
    def __init__(self, client, expertise: dict, task: str,
                 on_info: Callable[[str], None] = None,
                 on_success: Callable[[str], None] = None,
                 on_error: Callable[[str], None] = None,
                 recon: dict = None,
                 memory_summary: str = ""):
        self.client = client
        self.exp = expertise or {}
        self.task = task
        self.recon = recon or {}
        self.memory_summary = (memory_summary or "").strip()
        self.steps = self.exp.get("steps", []) or []
        self.results: list[StepResult] = []
        self.memory_notes: list[str] = []
        self.on_info = on_info or (lambda s: None)
        self.on_success = on_success or (lambda s: None)
        self.on_error = on_error or (lambda s: None)
        self.stop_requested = False
        # Ayni (adim, eylem) icin tekrar deneme sayaci
        self._attempts: dict[str, int] = {}
        self.max_attempts_per_step = 3

    # ─── Planlama ────────────────────────────────────────────────
    def _target_line(self) -> str:
        """Gorev metninden hedef URL/domain/dosya cikar."""
        import re as _re
        t = self.task or ""
        m = _re.search(r"(https?://\S+|\b[\w.-]+\.[a-z]{2,}\b|/\S+)", t)
        return m.group(1).rstrip(".,;)") if m else ""

    def _recon_block(self) -> str:
        """Recon verisinden LLM'e faydali, filtreli URL listesi olustur.

        Ham wayback copunu atar; sadece gercek sayfa uzantilari ve query'li URL'ler kalir.
        """
        if not self.recon:
            return ""
        import re as _re
        lines = ["\n## RECON (hedef hakkinda gercek veri)"]

        subs = self.recon.get("subdomains") or []
        if subs:
            lines.append(f"Subdomain'ler ({len(subs)}): " + ", ".join(subs[:10]))

        ports = self.recon.get("ports") or []
        if ports:
            lines.append(f"Acik portlar: " + ", ".join(ports[:8]))

        wayback = self.recon.get("wayback") or []
        # Filtrele: gercek sayfa uzantilari + query'li, cop at
        # NOT: gevsek filtre — gercek URL'leri kacirmayalim
        candidates = []
        seen_paths = set()
        for u in wayback:
            if not u.startswith("http"):
                continue
            if len(u) > 300:
                continue
            # Path cikar
            try:
                path = _re.sub(r"https?://[^/]+", "", u)
            except Exception:
                continue
            # Cop eleme: sadece asiri bozuk URL'ler (cok fazla % veya bilinen cop kelimeler)
            if path.count("%") > 8:
                continue
            if any(bad in path.lower() for bad in ["autocomplete", "cross-site", "phishing",
                                                     "cacheable", "cookie:", "host:", "link"]):
                continue
            # Gercek sayfa uzantisi veya query'li URL
            has_ext = _re.search(r"\.(jsp|php|asp|aspx|do|action|cgi|html?)([^a-z]|$)", u, _re.I)
            has_query = "?" in u and "=" in u
            if not (has_ext or has_query):
                continue
            # Path bazli tekillestirme (ayni path'in tekrarini at)
            path_key = path.split("?")[0].lower()
            if path_key in seen_paths:
                continue
            seen_paths.add(path_key)
            candidates.append(u)

        if candidates:
            lines.append(f"Wayback'te bulunan GERCEK endpoint'ler ({len(candidates)} adet, filtreli):")
            lines.append("  (Bu URL'leri test ederken KULLAN. Uydurma path denemek yerine buradan sec.)")
            for u in candidates[:30]:
                lines.append(f"  - {u}")
            if len(candidates) > 30:
                lines.append(f"  ... ({len(candidates) - 30} tane daha)")

        if len(lines) == 1:
            return ""
        return "\n".join(lines) + "\n"

    def _initial_plan(self) -> dict:
        """expertise'ten gelen adimlari LLM'e gosterip somut ilk eylemi iste.

        HEDEF acikca verilir; soyut cumle ('belirlenen parametre') YASAK.
        """
        from .expert import format_expertise
        exp_txt = format_expertise(self.exp)
        target = self._target_line()
        target_block = f"\n## HEDEF (SOMUT)\n{target}\n" if target else ""
        recon_block = self._recon_block()
        _mem_block = ""
        if self.memory_summary:
            _mem_block = f"\n## ONCEKI BILDIKLERIN (memory)\n{self.memory_summary[:1500]}\n"
        first_step = self.steps[0] if self.steps else {}
        prompt = (
            f"GOREV: {self.task}\n"
            f"{target_block}"
            f"{recon_block}\n"
            f"{_mem_block}"
            f"{exp_txt}\n\n"
            f"SIMDI YAPILACAK: 1. adim -> {first_step.get('action', '-')}\n"
            f"  GOZLEM KRITERI: {first_step.get('observe', '-')}\n\n"
            "Bu 1. adimi HEDEFE somut olarak uygula.\n\n"
            "## KATI FORMAT KURALLARI\n"
            "- Cevabin SADECE tek bir JSON objesi olsun, baska METIN YOK.\n"
            "- 'action' alani SOYUT OLAMAZ. 'belirlenen parametre', 'hedef url', "
            "'giris formu' gibi ifadeler YASAK.\n"
            "- HTTP icin: URL TAM yaz, method yaz, payload/param TAM yaz.\n"
            "  ORNEK: {\"kind\":\"http\",\"action\":\"GET http://demo.testfire.net/search?query=1%27\","
            "\"payload_sent\":\"query=1%27\",\"why\":\"arama parametresi\"}\n"
            "- Shell icin: TAM komut yaz, tirnaklari DENGELI tut.\n"
            "  ORNEK: {\"kind\":\"shell\",\"action\":\"curl -s 'http://x/y?a=1'\","
            "\"payload_sent\":\"curl...\",\"why\":\"...\"}\n"
            "- Hedef erisilemez/dosya yok ise: {\"kind\":\"none\",\"why\":\"neden\"}\n"
            "- JSON disinda aciklama, markdown, kod blogu YAZMA."
        )
        raw = self._ask(prompt)
        return self._parse_action(raw)

    def _next_action(self, last_result: StepResult, step_idx: int) -> dict:
        """Onceki adimin gozlemine gore sonraki somut eylemi LLM'e sordur."""
        from .expert import format_expertise
        step = self.steps[step_idx] if step_idx < len(self.steps) else None
        if not step:
            return {"kind": "none", "why": "adim kalmadi"}

        # Birikimli gecmis (son 5 adim)
        hist_lines = []
        for r in self.results[-5:]:
            hist_lines.append(
                f"  [{r.step_idx}] {r.action[:80]} -> {r.observation.kind}"
                + (f" ({r.observation.reason})" if r.observation.reason else "")
                + (f" | status={r.observation.status}" if r.observation.status else "")
            )
        hist = "\n".join(hist_lines) or "  (henuz adim yok)"

        target = self._target_line()
        target_block = f"\n## HEDEF (SOMUT)\n{target}\n" if target else ""
        recon_block = self._recon_block()
        _mem_block = ""
        if self.memory_summary:
            _mem_block = f"\n## ONCEKI BILDIKLERIN (memory)\n{self.memory_summary[:1500]}\n"
        prompt = (
            f"GOREV: {self.task}\n"
            f"{target_block}"
            f"{recon_block}\n"
            f"{_mem_block}"
            f"SIMDIKI ADIM ({step_idx + 1}/{len(self.steps)}): {step['action']}\n"
            f"  GOZLEM KRITERI: {step.get('observe', '-')}\n"
            f"  BITTI KRITERI: {step.get('done_when', '-')}\n"
            f"  YANIT YOKSA: {step.get('on_no_response', '-')}\n\n"
            f"ONCEKI ADIMLAR:\n{hist}\n\n"
            f"SON GOZLEM:\n"
            f"  kind: {last_result.observation.kind}\n"
            f"  detay: {last_result.observation.detail[:300]}\n"
            + (f"  reason: {last_result.observation.reason}\n" if last_result.observation.reason else "")
            + (f"  status: {last_result.observation.status}\n" if last_result.observation.status else "")
            + (f"  payload: {last_result.observation.payload_sent[:150]}\n" if last_result.observation.payload_sent else "")
            + (("  ⚠ UYARI: Onceki komutta TIRNAK DENGESIZDI. Yeni komutu basitlestir; "
                "tirnak sayisini azalt, tek/cift tirnak tutarli kullan, gerekirse "
                "python3 -c '...' yerine curl tercih et.\n")
               if last_result.observation.extra.get("shell_quote_imbalance") else "")
            + self._format_observation_signals(last_result.observation)
            + f"\nKARAR: Bu gozleme gore sonraki SOMUT eylem ne?\n\n"
            "## KATI FORMAT KURALLARI\n"
            "- Cevabin SADECE tek JSON objesi, baska metin YOK.\n"
            "- 'action' SOYUT OLAMAZ ('belirlenen parametre', 'hedef url', 'giris formu' YASAK).\n"
            "- HTTP icin: TAM URL + method + payload. ORNEK:\n"
            '  {"kind":"http","action":"GET http://demo.testfire.net/search?query=1%27","payload_sent":"query=1%27","decision":"devam","why":"tirnak at"}\n'
            "- Shell icin: TAM komut, tirnaklar DENGELI. ORNEK:\n"
            '  {"kind":"shell","action":"curl -s http://x/y?a=1","payload_sent":"curl...","decision":"devam","why":"..."}\n'
            "- 'no_response' aldiysan AYNI istegi tekrarlama. Farkli UA/encoding/parametre dene, "
            "veya 'atla'/'dur' de.\n"
            "- Ayni eylem 3 kez basarisiz -> 'atla'.\n"
            "- Adim bittiyse: 'decision':'devam', action 'sonraki adima gec'.\n"
            "- Is bittiyse: 'decision':'dur'.\n"
            "- AYRICA 'finding' alani EKLE: bu adim bir BULGU (zafiyet/hata) gosteriyor mu?\n"
            '  {"finding": {"var": true/false, "severity": "info|low|medium|high|critical", '
            '"type": "TEK_TIP (cors_misconfig, xss_reflection, missing_hsts, sql_error, vs.)", '
            '"evidence": "yanittan 1-2 cumle somut kanit"}}\n'
            "  KURAL: 'type' MUTLAKA tek bir tip olsun. Birden fazla bulgu varsa "
            "EN ONEMLI olani yaz (severity'ye gore); digerleri sonraki adimlarda "
            "ayri raporlanir. 'a + b' veya 'a, b' gibi BIRLESTIRME YASAK.\n"
            "  Bulgu yoksa: {\"finding\": {\"var\": false}} yaz, baska alan gerekmez.\n"
            "- JSON disinda aciklama/markdown YAZMA."
        )
        # ═══ BULGU DEGERLENDIRMESI: ayni prompt'a eklenmis finding alani ═══
        # (LLM cevabinda "finding" objesi gelirse _parse_action ile alinir)
        raw = self._ask(prompt)
        return self._parse_action(raw)

    # ─── Yurutme ────────────────────────────────────────────────
    def _execute(self, action_spec: dict) -> Observation:
        """Somut eylemi uygula ve gozlem dondur."""
        kind = action_spec.get("kind", "none")
        action = (action_spec.get("action") or "").strip()
        payload = (action_spec.get("payload_sent") or action).strip()

        if kind == "none" or not action:
            return Observation(kind="skipped", detail=action_spec.get("why", "eylem yok"),
                               payload_sent=payload)

        if kind == "http":
            return self._exec_http(action, payload)
        if kind == "shell":
            return self._exec_shell(action, payload)
        if kind == "file":
            return self._exec_file(action, payload)
        return Observation(kind="skipped", detail=f"bilinmeyen kind: {kind}",
                           payload_sent=payload)

    def _exec_http(self, action: str, payload: str) -> Observation:
        if not HAS_REQUESTS:
            return Observation(kind="no_response", reason="requests yok",
                               detail="requests kutuphanesi kurulu degil", payload_sent=payload)
        # action icinden URL + method + params cikar
        url, method, params, data, headers = self._parse_http_action(action)
        if not url:
            return Observation(kind="skipped", detail="URL cikarilamadi",
                               payload_sent=payload)
        try:
            r = requests.request(
                method, url,
                params=params, data=data, headers=headers,
                timeout=10, verify=False, allow_redirects=True,
            )
            body = (r.text or "")
            kind = "success" if 200 <= r.status_code < 400 else "error_response"

            # Yansima tespiti: gonderilen payload (veya bir parcasi) response'ta var mi?
            reflected = False
            reflected_ctx = ""
            if payload:
                # Payload'in anlamli bir parcasi (en az 6 karakter) yansimis mi
                probe = payload.strip()[:60]
                if probe and len(probe) >= 6 and probe in body:
                    reflected = True
                    i = body.find(probe)
                    reflected_ctx = body[max(0, i - 80):i + len(probe) + 80]
                else:
                    # URL-decode edilmis haliyle de dene
                    try:
                        import urllib.parse as _up
                        decoded = _up.unquote(payload.strip()[:60])
                        if decoded != probe and len(decoded) >= 6 and decoded in body:
                            reflected = True
                            i = body.find(decoded)
                            reflected_ctx = body[max(0, i - 80):i + len(decoded) + 80]
                    except Exception:
                        pass

            # SQL hata imzalari (DB motorlarinin sabit hata mesajlari — hedefe ozgu degil)
            import re as _re_sig
            _sql_patterns = [
                r"SQL syntax", r"mysql_fetch", r"Warning:\s*mysql",
                r"ORA-\d{4,}", r"Microsoft OLE DB.*SQL Server",
                r"ODBC SQL Server Driver", r"PostgreSQL.*ERROR",
                r"unclosed quotation mark", r"quoted string not properly terminated",
                r"SQLSTATE\[", r"\bSQL error\b", r"syntax error at or near",
            ]
            sql_error = False
            sql_error_ctx = ""
            for pat in _sql_patterns:
                m = _re_sig.search(pat, body, _re_sig.IGNORECASE)
                if m:
                    sql_error = True
                    i = m.start()
                    sql_error_ctx = body[max(0, i - 80):i + 200]
                    break

            # Response boyutu baseline'a gore degisti mi? (onceki adimdan)
            size = len(body)

            return Observation(
                kind=kind,
                detail=f"{method} {url} -> {r.status_code} ({size} bayt)"
                       + (f" [reflected]" if reflected else "")
                       + (f" [sql_error]" if sql_error else ""),
                status=r.status_code,
                body_excerpt=body[:800],
                payload_sent=payload,
                extra={
                    "headers": dict(r.headers),
                    "reflected": reflected,
                    "reflected_ctx": reflected_ctx[:300],
                    "sql_error": sql_error,
                    "sql_error_ctx": sql_error_ctx[:400],
                    "body_size": size,
                },
            )
        except requests.exceptions.Timeout:
            return Observation(kind="no_response", reason="timeout",
                               detail=f"{method} {url} -> timeout (10s)", payload_sent=payload)
        except requests.exceptions.ConnectionError as e:
            reason = "reset"
            s = str(e).lower()
            if "name or service" in s or "dns" in s:
                reason = "dns"
            elif "ssl" in s or "certificate" in s:
                reason = "ssl"
            return Observation(kind="no_response", reason=reason,
                               detail=f"{method} {url} -> connection error: {str(e)[:200]}",
                               payload_sent=payload)
        except Exception as e:
            return Observation(kind="no_response", reason="unknown",
                               detail=f"{method} {url} -> {type(e).__name__}: {str(e)[:200]}",
                               payload_sent=payload)

    def _exec_shell(self, action: str, payload: str) -> Observation:
        import subprocess
        # curl kullaniyorsa -k (insecure) ekle — SSL cert sorunlari testte normal
        # Ama zaten -k varsa tekrar ekleme
        _a = action
        if "curl " in _a and " -k " not in _a and " --insecure " not in _a:
            # 'curl ' ile baslayan her yere -k ekle (birden fazla curl olabilir)
            _a = _a.replace("curl ", "curl -k ", 1)
            if _a != action:
                # payload_sent degismesin, sadece calistirilan komut degissin
                pass
        action = _a
        # Tirnak dengesi kontrolu — dengesizse CALISTIRMA, LLM'e geri bildir
        if action.count("'") % 2 != 0 or action.count('"') % 2 != 0:
            return Observation(
                kind="error_response",
                detail=f"Tirnak dengesiz (tek={action.count(chr(39))}, cift={action.count(chr(34))}): {action[:120]}",
                payload_sent=payload,
                extra={"shell_quote_imbalance": True},
            )
        try:
            r = subprocess.run(action, shell=True, capture_output=True,
                               text=True, timeout=60)
            out = (r.stdout or "") + (r.stderr or "")
            kind = "success" if r.returncode == 0 else "error_response"
            return Observation(kind=kind, detail=f"exit={r.returncode}: {out[:300]}",
                               body_excerpt=out[:800], payload_sent=payload,
                               extra={"exit_code": r.returncode})
        except subprocess.TimeoutExpired:
            return Observation(kind="no_response", reason="timeout",
                               detail="komut 60s'de bitmedi", payload_sent=payload)
        except Exception as e:
            return Observation(kind="no_response", reason="unknown",
                               detail=f"{type(e).__name__}: {str(e)[:200]}", payload_sent=payload)

    def _exec_file(self, action: str, payload: str) -> Observation:
        from pathlib import Path
        # action: "read /path" | "write /path content" | "exists /path"
        parts = action.split(None, 1)
        op = parts[0] if parts else ""
        arg = parts[1] if len(parts) > 1 else ""
        try:
            if op == "exists":
                p = Path(arg.strip())
                return Observation(kind="success" if p.exists() else "error_response",
                                   detail=f"{p} {'var' if p.exists() else 'yok'}",
                                   payload_sent=payload)
            if op == "read":
                p = Path(arg.strip())
                if not p.exists():
                    return Observation(kind="error_response", detail=f"{p} yok", payload_sent=payload)
                return Observation(kind="success", detail=f"{p} okundu",
                                   body_excerpt=p.read_text(errors="replace")[:800],
                                   payload_sent=payload)
            if op == "write":
                # "write /path\n<content>"
                lines = arg.split("\n", 1)
                p = Path(lines[0].strip())
                content = lines[1] if len(lines) > 1 else ""
                p.write_text(content)
                return Observation(kind="success", detail=f"{p} yazildi", payload_sent=payload)
            return Observation(kind="skipped", detail=f"bilinmeyen file op: {op}",
                               payload_sent=payload)
        except Exception as e:
            return Observation(kind="no_response", reason="unknown",
                               detail=f"file {op}: {str(e)[:200]}", payload_sent=payload)

    # ─── Ana dongu ──────────────────────────────────────────────
    def run(self) -> str:
        """Adimlari sirayla uygula, takilinca _final_check ile kullaniciya sor."""
        if not self.steps:
            self.on_error("Expertise'ten adim gelmedi, calistirilamiyor.")
            return "⚠ Metodoloji bos."

        self.on_info(f"🧭 {len(self.steps)} adimlik metodoloji uygulaniyor")

        for idx in range(len(self.steps)):
            if self.stop_requested:
                break
            step = self.steps[idx]
            self.on_info(f"\n▸ Adım {idx + 1}/{len(self.steps)}: {step['action'][:60]}")

            # Ilk eylem: idx==0 icin _initial_plan'dan gelen, sonraki icin _next_action
            if idx == 0:
                action_spec = self._initial_plan()
            else:
                last = self.results[-1] if self.results else StepResult(idx - 1, "?", Observation("skipped"))
                action_spec = self._next_action(last, idx)

            # Eylem dongusu (ayni adim icin tekrar deneme)
            attempt_key = f"{idx}:{action_spec.get('action', '')[:80]}"
            self._attempts[attempt_key] = self._attempts.get(attempt_key, 0) + 1
            if self._attempts[attempt_key] > self.max_attempts_per_step:
                self.on_info(f"  ⚠ {self.max_attempts_per_step} deneme asildi, adim atlaniyor")
                self.results.append(StepResult(
                    step_idx=idx, action=step["action"],
                    observation=Observation(kind="skipped", detail="max deneme"),
                    decision="atla", resolved=False,
                ))
                continue

            obs = self._execute(action_spec)

            # Yesil / kirmizi gosterim
            if obs.kind == "success":
                self.on_success(f"  ✓ {obs.detail[:100]}")
            elif obs.kind == "no_response":
                self.on_error(f"  ⚠ yanit yok ({obs.reason}): {obs.detail[:100]}")
            elif obs.kind == "error_response":
                self.on_error(f"  ✗ {obs.detail[:100]}")
            else:
                self.on_info(f"  · {obs.detail[:100]}")

            sr = StepResult(step_idx=idx, action=step["action"],
                            observation=obs, resolved=(obs.kind == "success"))
            self.results.append(sr)

            # Gozlem anlamliysa memory'ye not
            if obs.kind == "no_response" and obs.reason:
                self.memory_notes.append(
                    f"{self.task[:60]} | adim {idx+1} | yanit yok ({obs.reason}): {obs.detail[:120]}"
                )

            # LLM karar versin: devam mi, tekrar mi, atla mi, dur mu
            if idx < len(self.steps) - 1:
                decision = self._next_action(sr, idx + 1)
                sr.decision = decision.get("decision", "devam")
                sr.next_action = decision.get("action", "")
                _fnd = decision.get("finding") or {}
                if _fnd.get("var"):
                    sr.observation.finding = _fnd
                    self.on_info(
                        f"  🎯 BULGU [{_fnd.get('severity','?')}]: "
                        f"{_fnd.get('type','?')} — {_fnd.get('evidence','')[:80]}"
                    )
                    self.memory_notes.append(
                        f"BULGU[{_fnd.get('severity','?')}] {_fnd.get('type','?')}: "
                        f"{_fnd.get('evidence','')[:200]}"
                    )
                if sr.decision == "dur":
                    self.on_info("  🛑 LLM 'dur' dedi")
                    break
                if sr.decision == "atla":
                    self.on_info("  ⏭ LLM 'atla' dedi")
                    continue

        # Is bitti — cozulmemis adimlar icin TUM seçenekleri sirayla dene (otonom)
        unresolved = [r for r in self.results if not r.resolved and r.observation.kind != "skipped"]
        if unresolved:
            self.on_info(f"\n🤔 {len(unresolved)} adim cozulemedi — alternatifler otomatik denenecek")
            try:
                from .ask_user import propose_options
                spec = propose_options(
                    client=self.client,
                    context=f"Gorev: {self.task}\nCozulemeyen: {unresolved[0].observation.detail[:200]}",
                    unresolved=unresolved,
                    on_info=self.on_info,
                )
                self._try_all_options(spec, unresolved)
            except Exception as e:
                self.on_error(f"Alternatif uretilemedi: {e}")

        return self._format_report()

    def _apply_user_answer(self, answer: str, unresolved: list):
        """Kullanicinin cevabini uygula + memory'ye kaydet. (manuel mod icin)"""
        self.memory_notes.append(f"KULLANICI: {answer}")
        self.on_info(f"  ↩ Kullanici: {answer[:80]}")

    def _try_all_options(self, spec: dict, unresolved: list):
        """LLM'in onerdigi TUM seçenekleri sirayla dene. Basarili olani kaydet."""
        options = spec.get("options", []) or []
        question = spec.get("question", "")
        if question:
            self.on_info(f"  ❓ {question[:100]}")
        if not options:
            self.on_info("  (seçenek yok, atlaniyor)")
            return

        # Her seçeneği LLM'e somut eyleme çevirt ve sirayla uygula
        tried = []
        for opt in options[:5]:
            n = opt.get("n")
            label = (opt.get("label") or "").strip()
            hint = (opt.get("hint") or "").strip()
            if not label:
                continue

            self.on_info(f"\n  ▸ Deneniyor [{n}]: {label[:60]}")

            # Secenegi somut eyleme cevir
            act_prompt = (
                f"GOREV: {self.task}\n\n"
                f"TAKILINAN ADIM: {unresolved[0].action[:120] if unresolved else '?'}\n"
                f"SON GOZLEM: {unresolved[0].observation.detail[:200] if unresolved else '?'}\n"
                f"  (kind: {unresolved[0].observation.kind if unresolved else '?'}"
                + (f", reason: {unresolved[0].observation.reason}" if unresolved and unresolved[0].observation.reason else "")
                + ")\n\n"
                f"KULLANICI/LLM SECIMI: [{n}] {label}\n"
                f"ACIKLAMA: {hint}\n\n"
                "Bu seçimi bu hedefe UYGULAYACAK somut eylemi yaz. "
                "SADECE su JSON formatinda:\n"
                '{"action": "somut eylem (HTTP icin URL+method, shell icin komut)",\n'
                ' "kind": "http" | "shell" | "file" | "none",\n'
                ' "payload_sent": "gonderilecek tam payload/komut",\n'
                ' "why": "1 cumle"}\n\n'
                "Bu seçenek bu hedefe UYGULANAMAZSA: {\"kind\": \"none\", \"why\": \"neden\"} dondur."
            )
            raw = self._ask(act_prompt)
            act_spec = self._parse_action(raw)

            if act_spec.get("kind") == "none":
                self.on_info(f"     · atlandi: {act_spec.get('why', '-')[:80]}")
                tried.append({"n": n, "label": label, "result": "skipped",
                              "why": act_spec.get("why", "")})
                continue

            obs = self._execute(act_spec)
            if obs.kind == "success":
                self.on_success(f"     ✓ [{n}] basarili: {obs.detail[:100]}")
                tried.append({"n": n, "label": label, "result": "success",
                              "detail": obs.detail, "payload": obs.payload_sent})
                # Basarili seçeneği bulduk, diğerlerini denemeye gerek yok
                self.memory_notes.append(
                    f"COZUM: {self.task[:60]} | secenek [{n}] '{label[:60]}' -> {obs.detail[:100]}"
                )
                break
            elif obs.kind == "no_response":
                self.on_error(f"     ⚠ [{n}] yanit yok ({obs.reason}): {obs.detail[:80]}")
                tried.append({"n": n, "label": label, "result": "no_response",
                              "reason": obs.reason, "detail": obs.detail})
            else:
                self.on_error(f"     ✗ [{n}] basarisiz: {obs.detail[:80]}")
                tried.append({"n": n, "label": label, "result": "failed",
                              "detail": obs.detail})

        # Özet
        n_ok = sum(1 for t in tried if t["result"] == "success")
        n_tried = len(tried)
        if n_ok:
            self.on_success(f"  ✓ {n_ok}/{n_tried} seçenek basarili oldu")
        else:
            self.on_info(f"  · {n_tried} seçenek denendi, hiçbiri basarili olmadi")
            self.memory_notes.append(
                f"COZULEMEDI: {self.task[:60]} | {n_tried} alternatif denendi"
            )

    # ─── Yardimcilar ───────────────────────────────────────────
    def _ask(self, prompt: str) -> str:
        try:
            chunks = []
            for c in self.client.complete(prompt, task_type="chat"):
                chunks.append(c)
            return "".join(chunks)
        except Exception as e:
            self.on_error(f"LLM hatasi: {e}")
            return ""

    def _format_observation_signals(self, obs: Observation) -> str:
        """Gozlem sinyallerini LLM'in anlayacagi sekilde prompt'a ekle."""
        ex = obs.extra or {}
        lines = []

        # HTTP status yorumu (404 = path yanlis, 200 tek basina basari degil, vs.)
        st = obs.status or 0
        if st == 404:
            lines.append("  ## HTTP 404: BU PATH YOK")
            lines.append("     YORUM: Hedef calisiyor (404 sayfasi dondu), ama bu path mevcut degil.")
            lines.append("     COZUM: Path yanlis. RECON bolumundeki gercek URL'leri kullan "
                         "(orn. /search.jsp, /login.jsp, /admin/admin.jsp). "
                         "Ayni path'i tekrar denemek ANLAMSIZ.")
        elif st in (401, 403):
            lines.append(f"  ## HTTP {st}: YETKI/ERISIM ENGELLENDI")
            lines.append("     YORUM: Path var ama yetki yok veya WAF engelledi.")
            lines.append("     COZUM: Auth bilgisi gerekiyor olabilir, veya farkli method/header dene.")
        elif st == 500:
            lines.append("  ## HTTP 500: SUNUCU HATASI")
            lines.append("     YORUM: Sunucu ic hatasi — payload ise yaramis olabilir (error-based SQLi).")
            lines.append("     COZUM: Response body'de hata mesaji var mi bak, DB tipini ogren.")
        elif st and 200 <= st < 300:
            # 200 normal — ama basari degil
            if not ex.get("reflected") and not ex.get("sql_error"):
                lines.append(f"  ## HTTP {st}: NORMAL YANIT (ama basari DEGIL)")
                lines.append("     YORUM: 200 OK tek basina payload'in calistigini gostermez. "
                             "Response degismediyse payload ETKISIZ olabilir.")

        if ex.get("reflected"):
            lines.append("  ## YANSIMA: payload response'ta AYNEN goruldu")
            if ex.get("reflected_ctx"):
                lines.append(f"     baglam: ...{ex['reflected_ctx'][:200]}...")
            lines.append("     YORUM: payload HTML olarak yorumlanmis olabilir -> XSS potansiyeli. "
                         "SQLi icin bu tek basina YETMEZ (sadece yansima, hata yok).")
        if ex.get("sql_error"):
            lines.append("  ## SQL HATASI: response'ta DB hata mesaji var")
            if ex.get("sql_error_ctx"):
                lines.append(f"     mesaj: ...{ex['sql_error_ctx'][:300]}...")
            lines.append("     YORUM: error-based SQLi calismis olabilir. "
                         "Hata mesajindaki DB tipini (MySQL/MSSQL/PG) kullanarak sonraki payload'i sec.")
        if not ex.get("reflected") and not ex.get("sql_error"):
            lines.append("  ## SINYAL YOK: response normal gorunuyor (yansima yok, hata yok)")
            lines.append("     YORUM: Bu payload ise YARAMAMIS olabilir. "
                         "200 OK tek basina basari DEGILDIR. "
                         "Ayni istegi tekrarlama; FARKLI bir teknik dene "
                         "(boolean/time-based/encoding/parametre degistir) veya 'atla' de.")
        if obs.body_excerpt:
            lines.append(f"  ## RESPONSE (ilk 500 char):\n{obs.body_excerpt[:500]}")
        return "\n".join(lines) + "\n"

    def _parse_action(self, raw: str) -> dict:
        if not raw:
            return {"kind": "none", "why": "bos yanit"}
        try:
            return json.loads(raw)
        except Exception:
            pass
        m = re.search(r"```(?:json)?\s*\n(.*?)```", raw, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(1))
            except Exception:
                pass
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        if m:
            try:
                return json.loads(m.group(0))
            except Exception:
                pass
        return {"kind": "none", "why": f"parse edilemedi: {raw[:120]}"}

    def _parse_http_action(self, action: str) -> tuple:
        """Toleransli: 'GET http://x/y?a=1' | 'http://x/y' | cumle icinde URL."""
        method = "GET"
        url = ""
        headers = {}
        data = None
        params = None

        # 1) Method tespiti (bastaysa)
        mm = re.match(r"^\s*(GET|POST|PUT|PATCH|DELETE|HEAD)\s+", action, re.I)
        if mm:
            method = mm.group(1).upper()
            action = action[mm.end():]

        # 2) URL: tirnak icindeki veya bosluga kadar
        um = re.search(r"[\"']?(https?://[^\s\"'<>)\]]+)[\"']?", action)
        if um:
            url = um.group(1)
        else:
            # protokolsuz domain (x.com/y)
            um = re.search(r"[\"']?([\w.-]+\.[a-z]{2,}/[^\s\"'<>)\]]*)[\"']?", action, re.I)
            if um:
                url = "http://" + um.group(1)

        if url:
            url = url.rstrip(".,;:)]}>")

        # 3) Header'lari yakala: -H Key: Value
        for hm in re.finditer(r"-H\s+['\"]?([\w-]+):\s*([^'\"\n]+)['\"]?", action):
            headers[hm.group(1)] = hm.group(2).strip()

        # 4) POST body
        bm = re.search(r"\{[^{}]*\}", action)
        if bm and method in ("POST", "PUT", "PATCH"):
            data = bm.group(0)

        return url, method, params, data, headers

    def _format_report(self) -> str:
        lines = [f"## METODOLOJI RAPORU: {self.exp.get('domain', 'genel')}", ""]
        for r in self.results:
            mark = "✓" if r.resolved else ("⚠" if r.observation.kind == "no_response" else "✗")
            lines.append(f"{mark} [{r.step_idx + 1}] {r.action[:70]}")
            lines.append(f"   gozlem: {r.observation.kind}"
                         + (f" ({r.observation.reason})" if r.observation.reason else "")
                         + f" | {r.observation.detail[:150]}")
            if r.observation.payload_sent:
                lines.append(f"   payload: {r.observation.payload_sent[:120]}")
            if r.decision:
                lines.append(f"   karar: {r.decision}")
            lines.append("")
        # ═══ BULGULAR (severity'ye gore sirali, ayni tip TEK satir) ═══
        _sev_rank = {"critical": 0, "high": 1, "medium": 2, "low": 3, "info": 4}
        findings = [
            (r.step_idx, r.observation.finding, r)
            for r in self.results
            if r.observation.finding and r.observation.finding.get("var")
        ]
        # Ayni 'type' altinda grupla: en yuksek severity + en iyi kanit + tum adimlar
        # NOT: LLM bazen "a + b" veya "a, b" yaziyor; ayri bulgulara bol.
        import re as _re_type
        _expanded = []
        for step_idx, fnd, r in findings:
            _raw_type = (fnd.get("type") or "?").strip()
            _parts = [t.strip() for t in _re_type.split(r'\s*[+,/]\s*', _raw_type) if t.strip()]
            if not _parts:
                _parts = [_raw_type or "?"]
            for _t in _parts:
                _f2 = dict(fnd)
                _f2["type"] = _t
                _expanded.append((step_idx, _f2, r))
        findings = _expanded

        grouped: dict = {}
        for step_idx, fnd, r in findings:
            typ = (fnd.get("type") or "?").strip().lower()
            sev = (fnd.get("severity") or "info").strip().lower()
            rank = _sev_rank.get(sev, 5)
            ev = (fnd.get("evidence") or "").strip()
            payload = (r.observation.payload_sent or "").strip()
            if typ not in grouped:
                grouped[typ] = {
                    "type": typ,
                    "severity": sev,
                    "rank": rank,
                    "evidence": ev,
                    "payload": payload,
                    "steps": [step_idx + 1],
                }
            else:
                g = grouped[typ]
                # daha yuksek severity kazanir
                if rank < g["rank"]:
                    g["severity"] = sev
                    g["rank"] = rank
                # daha uzun kanit kazanir
                if len(ev) > len(g["evidence"]):
                    g["evidence"] = ev
                if not g["payload"] and payload:
                    g["payload"] = payload
                g["steps"].append(step_idx + 1)

        deduped = sorted(grouped.values(), key=lambda g: g["rank"])
        if deduped:
            lines.append(f"\n## BULGULAR ({len(deduped)} benzersiz tip, {len(findings)} toplam)")
            for g in deduped:
                sev = g["severity"].upper()
                typ = g["type"]
                steps_s = ", ".join(f"adim {s}" for s in sorted(set(g["steps"])))
                lines.append(f"  [{sev}] {typ}  ({steps_s})")
                if g["evidence"]:
                    lines.append(f"    kanit: {g['evidence'][:300]}")
                if g["payload"]:
                    lines.append(f"    payload: {g['payload'][:120]}")
            lines.append("")

        resolved = sum(1 for r in self.results if r.resolved)
        lines.append(f"ÖZET: {resolved}/{len(self.results)} adim basarili")
        if self.memory_notes:
            lines.append("\n## NOTLAR (memory'ye yazilacak)")
            for n in self.memory_notes:
                lines.append(f"  - {n}")
        return "\n".join(lines)
