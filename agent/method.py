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

from agent.executor import classify_risk

try:
    import requests
    requests.packages.urllib3.disable_warnings()
    HAS_REQUESTS = True
except Exception:
    HAS_REQUESTS = False

from agent.method_types import (  # noqa: F401 (geri uyum: agent.method.X)
    Observation, StepResult, RECON_MAX_GROUPS, RECON_MAX_CHARS, PROMPT_MAX_CHARS, _split_cmd, _ORIENT_CMDS, _VERSION_FLAGS, _is_orientation_cmd, _HTTP_ERR_RES, _http_error_status, _is_rate_limit_err)
from agent.method_exec import ExecMixin
from agent.method_parse import ParseMixin


class MethodRunner(ExecMixin, ParseMixin):
    def __init__(self, client, expertise: dict, task: str,
                 on_info: Callable[[str], None] = None,
                 on_success: Callable[[str], None] = None,
                 on_error: Callable[[str], None] = None,
                 recon: dict = None,
                 memory_summary: str = "",
                 learn_key: str = ""):
        self.client = client
        self.exp = expertise or {}
        self.task = task
        # ÖĞRENME ANAHTARI: strateji/skill kaydı ve araması için TEMİZ görev metni
        # (ham kullanıcı isteği). self.task env/[ORTAM]/memory bağlamıyla şişmiş olur;
        # onu anahtar yaparsak learned_router ham istekle eşleştiremez (kirli eşleşme).
        self.learn_key = (learn_key or task or "").strip()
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
        # Strateji öğrenme: benzer geçmiş görevde işe yarayan komutları yükle (token-hafif)
        self._strategy_hint = ""
        try:
            from agent.strategy_memory import get_strategy
            self._strategy_hint = get_strategy().format_for_prompt(self.learn_key) or ""
        except Exception:
            pass
        # Genel bağlam: skill + codegraph + obs (yalnız evrim değil)
        self._ctx_pack = ""
        try:
            from agent.context_pack import for_task
            self._ctx_pack = for_task(self.learn_key or self.task, budget_chars=2000)
            if self._ctx_pack:
                self.on_info(f"   📦 Bağlam paketi: {len(self._ctx_pack)} karakter")
        except Exception:
            pass

    # ─── Planlama ────────────────────────────────────────────────
    def _target_line(self) -> str:
        """Gorev metninden hedef URL/domain/dosya cikar."""
        import re as _re
        t = self.task or ""
        m = _re.search(r"(https?://\S+|\b[\w.-]+\.[a-z]{2,}\b|/\S+)", t)
        return m.group(1).rstrip(".,;)") if m else ""

    def _recon_block(self, focus: str = None) -> str:
        """Recon verisinden LLM'e URL listesi olustur.

        FILTRELEME YOK. Sadece:
          - gecerli http(s) URL'leri alir
          - ayni path'in tekrarini atar (dedup)
          - cok uzun URL'leri atar (teknik sinir)
        Hangi URL'nin gercek, hangisinin cop olduguna LLM karar verir.
        LLM cop buldugunu `finding` ile isaretler -> memory'ye gider.

        focus: verilirse SADECE o grubun URL'lerini gosterir (baglam yonetimi).
               None ise tum gruplari (initial plan icin).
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
        # YAPISAL filtre sadece: gecerli URL + dedup + uzunluk
        seen_paths = set()
        candidates = []
        for u in wayback:
            if not u.startswith("http"):
                continue
            if len(u) > 500:
                continue
            try:
                path = _re.sub(r"https?://[^/]+", "", u)
            except Exception:
                continue
            if not path or path == "/":
                continue
            path_key = path.split("?")[0].lower()
            if path_key in seen_paths:
                continue
            seen_paths.add(path_key)
            candidates.append(u)

        if not candidates:
            return ""

        # GRUPLA: path yapisindan (kod degil, yapi)
        groups: dict[str, list] = {}
        for u in candidates:
            try:
                path = _re.sub(r"https?://[^/]+", "", u)
            except Exception:
                path = u
            path_no_query = path.split("?")[0].strip("/")
            parts = path_no_query.split("/")
            if len(parts) >= 2:
                dir_key = "/" + "/".join(parts[:-1])
            else:
                dir_key = "(kök)"
            groups.setdefault(dir_key, []).append(u)

        if not groups:
            return ""

        if focus:
            # FOCUS modu: sadece bu grubu goster
            focus_key = focus.strip("/")
            if not focus_key.startswith("/"):
                focus_key = "/" + focus_key
            # Tam eslesme veya prefix eslesme
            matched = {}
            for k, v in groups.items():
                if k == focus_key or k.startswith(focus_key + "/"):
                    matched[k] = v
            if matched:
                lines.append(f"## ODAK: {focus_key}/ (sadece bu grubun URL'leri)")
                for dir_key, urls in sorted(matched.items(), key=lambda kv: -len(kv[1])):
                    lines.append(f"  {dir_key}/ ({len(urls)} URL):")
                    for u in urls[:5]:
                        lines.append(f"    - {u}")
                    if len(urls) > 5:
                        lines.append(f"    ... ({len(urls) - 5} tane daha)")
                return "\n".join(lines) + "\n"
            # focus bulunamadi -> tam listeye don
            lines.append(f"  (Odak grubu '{focus_key}' bulunamadi, tam liste gosteriliyor)")

        # TAM mod: tum gruplar, her birinden 3 ornek
        lines.append(f"Wayback URL'leri ({len(candidates)} adet, {len(groups)} grup):")
        lines.append("  NOT: Bu liste FILTRESIZ. Bazi URL'ler bozuk veya cop olabilir "
                     "(baska araclarin artigi, URL birlestirmesi, vs.).")
        lines.append("  GERCEK endpoint olup olmadigina SEN karar ver. Bir URL cop ise, "
                     "finding alanina {\"var\": true, \"type\": \"cop_url\", "
                     "\"evidence\": \"<neden cop>\"} yaz -> memory'ye kaydedilir.")
        # Buyuk gruplar once; grup sayisi ve toplam uzunluk sinirli
        ranked = sorted(groups.items(), key=lambda kv: -len(kv[1]))
        for dir_key, urls in ranked[:RECON_MAX_GROUPS]:
            lines.append(f"  {dir_key}/ ({len(urls)} URL):")
            for u in urls[:3]:
                lines.append(f"    - {u}")
            if len(urls) > 3:
                lines.append(f"    ... ({len(urls) - 3} tane daha)")
        if len(ranked) > RECON_MAX_GROUPS:
            lines.append(f"  ... ve {len(ranked) - RECON_MAX_GROUPS} grup daha "
                         f"(en buyuk {RECON_MAX_GROUPS} grup gosterildi)")

        out = "\n".join(lines) + "\n"
        if len(out) > RECON_MAX_CHARS:
            out = out[:RECON_MAX_CHARS] + "\n  ... (recon kisaltildi, sinir)\n"
        return out


    def _initial_plan(self) -> dict:
        """expertise'ten gelen adimlari LLM'e gosterip somut ilk eylemi iste.

        HEDEF acikca verilir; soyut cumle ('belirlenen parametre') YASAK.
        """
        from .expert import format_expertise
        exp_txt = format_expertise(self.exp)
        target = self._target_line()
        target_block = f"\n## HEDEF (SOMUT)\n{target}\n" if target else ""
        # FOCUS: son kullanilan URL'nin grubunu bul (baglam yonetimi)
        _focus = None
        if self.results:
            _last = self.results[-1]
            _pu = (_last.observation.extra or {}).get("url") or _last.observation.payload_sent or ""
            _m = re.search(r"https?://[^/]+(/[^?\s]*)", _pu)
            if _m:
                _path = _m.group(1).strip("/")
                _parts = _path.split("/")
                if len(_parts) >= 2:
                    _focus = "/" + "/".join(_parts[:-1])
                elif _parts and _parts[0]:
                    _focus = "/" + _parts[0]
        recon_block = self._recon_block(focus=_focus)
        _mem_block = ""
        if self.memory_summary:
            _mem_block = f"\n## ONCEKI BILDIKLERIN (memory)\n{self.memory_summary[:1500]}\n"
        if self._strategy_hint:
            _mem_block += self._strategy_hint      # benzer görevde işe yarayan strateji
        if getattr(self, "_ctx_pack", ""):
            _mem_block += "\n" + self._ctx_pack + "\n"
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
            "- EĞER yukarida '## RECON' bolumu ve icinde GRUPLANMIS URL listesi VARSA: "
            "1. adimda MUTLAKA o gruplardan bir URL sec. "
            "Ornek: /bank/ grubundan /bank/customize.jsp?content=... gibi. "
            "Uydurma path (/search, /api, /admin gibi) denemek YASAK.\n"
            "- Recon listesi bos veya yoksa kendi tahminini kullanabilirsin.\n"
            "\n## ARAC FARKINDALIGI (senin araclarin)\n"
            "Sadece su eylemleri yapabilirsin: kind='http' (HTTP istegi), "
            "kind='shell' (shell komutu), kind='file' (dosya oku/yaz), kind='none' (yapamiyorum).\n"
            "Bir is icin kutuphane/arac eksikse (orn. kroki cizmek icin matplotlib, "
            "harita icin folium):\n"
            "  1) Once HATAYI OKU (ModuleNotFoundError, 'command not found', 'access denied'...)\n"
            "  2) Cozmeyi DENE: 'pip install <paket>' veya 'pkg install <paket>' (shell)\n"
            "  3) Kurulum basarisizsa ALTERNATIF ara: baska kutuphane, baska API, "
            "saf python, curl ile veri cek + baska aracla ciz, vs.\n"
            "  4) Hicbiri olmuyorsa kind='none' de ve NEDEN'ini acikla. "
            "AMA DENEMEDEN pes etme.\n"
            "\n## KANIT ILKESI (ilk adim icin)\n"
            "Ilk adimda 'basarili gorunen' bir cikti (200 OK, 'done', exit 0) "
            "TEK BASINA kanit DEGILDIR. Gozlem kriterini (yukarida) karsilayan "
            "SOMUT bir sinyal ara. Ilk adim genelde KESIF adimidir; bu adimda "
            "bulgu beklenmez, sadece ORTAM HAKKINDA GERCEK VERI topla.\n"
            "- HTTP icin: URL TAM yaz, method yaz, payload/param TAM yaz.\n"
            "  ORNEK: {\"kind\":\"http\",\"action\":\"GET http://demo.testfire.net/search?query=1%27\","
            "\"payload_sent\":\"query=1%27\",\"why\":\"arama parametresi\"}\n"
            "- Shell icin: TAM komut yaz, tirnaklari DENGELI tut.\n"
            "  ORNEK: {\"kind\":\"shell\",\"action\":\"curl -s 'http://x/y?a=1'\","
            "\"payload_sent\":\"curl...\",\"why\":\"...\"}\n"
            "- Hedef erisilemez/dosya yok ise: {\"kind\":\"none\",\"why\":\"neden\"}\n"
            "- VERI UYDURMA YASAGI: arama/API basarisiz olursa degeri (koordinat, ID, "
            "URL, isim) UYDURMA; gercek veri yoksa 'none' + neden.\n"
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
        # TOKEN TASARRUFU: tam recon 1. adimda verildi; sonraki adimlarda kisa tut
        # (adimlar arasi degismiyor, her seferinde 6KB gondermek israf).
        recon_block = self._recon_block()
        if len(recon_block) > 1500:
            recon_block = recon_block[:1500] + "\n  ... (tam recon 1. adimda verildi)\n"
        _mem_block = ""
        if self.memory_summary:
            _mem_block = f"\n## ONCEKI BILDIKLERIN (memory)\n{self.memory_summary[:1500]}\n"
        if getattr(self, "_ctx_pack", ""):
            _mem_block += "\n" + self._ctx_pack + "\n"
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
            "- Tarayici icin (JS ile yuklenen/dinamik/bot-korumali sayfa — ucus/fiyat/SPA: curl BOS doner): "
            "kind=browser, action=TAM url. ORNEK:\n"
            '  {"kind":"browser","action":"https://www.google.com/travel/flights?q=IST-DLM","payload_sent":"","decision":"devam","why":"JS sayfasi, curl yetmez"}\n'
            "- curl/GET ile aldigin sayfa BOS/JS iskeleti/dogrulama ise AYNISINI curl'le tekrarlama: "
            "kind=browser'a GEC (gercek render). Tarayici 'burada calismiyor/Actions' derse: dur ve GitHub Actions'ta calistirilmasi gerektigini soyle; UYDURMA veri YAZMA.\n"
            "- 'no_response' aldiysan AYNI istegi tekrarlama. Farkli UA/encoding/parametre dene, "
            "veya 'atla'/'dur' de.\n"
            "- EĞER son gozlem HTTP 404 ise: AYNI path'i TEKRARLAMA. "
            "Recon GRUPLARINDAN farkli bir path sec (orn. /bank/ grubundan customize.jsp, "
            "/admin/ grubundan login.aspx gibi).\n"
            "- EĞER yukarida '## RECON' bolumu ve GRUPLANMIS URL listesi VARSA: "
            "path'i MUTLAKA o gruplardan sec. Uydurma path denemek YASAK.\n"
            "- Ayni eylem 3 kez basarisiz -> 'atla'.\n"
            "- Adim bittiyse: 'decision':'devam', action 'sonraki adima gec'.\n"
            "- Is bittiyse: 'decision':'dur'.\n"
            "\n## ARAC FARKINDALIGI (senin araclarin)\n"
            "Eylemlerin: 'http' | 'shell' | 'file' | 'none'. "
            "Kutuphane/arac eksikse: once oku (ModuleNotFoundError, 'command not found'), "
            "sonra 'pip install' / 'pkg install' dene, olmazsa ALTERNATIF ara "
            "(baska kutuphane/API/saf python). Hicbiri olmuyorsa 'none' + neden. "
            "DENEMEDEN pes etme.\n"
            "\n## KANIT ILKESI (her gorevde gecerli, konuya ozgu degil)\n"
            "Asagidaki ilkeyi HER adimda uygula:\n"
            "\n"
            "1) Bir cikti 'basarili gorunmek' (200 OK, 'done', exit 0, bos olmayan yanit) "
            "TEK BASINA kanit DEGILDIR.\n"
            "2) KANIT = gozlem kriterinin (yukarida 'GOZLEM KRITERI') somut olarak "
            "karsilanmasidir. Kriteri karsilayan SOMUT bir sinyal yoksa, kanit YOKTUR.\n"
            "3) Kendine sor: 'Bu ciktida, aradigim seyin GERCEKTEN oldugunu gosteren "
            "HANGI SOMUT iz var?' Cevap 'sadece 200/basari' ise -> kanit yok.\n"
            "4) Kanit yoksa 'finding.var' = false yaz ve AYNI eylemi TEKRARLAMA; "
            "farkli bir yaklasim dene veya 'atla' de.\n"
            "5) Kanit varsa 'finding.var' = true yaz, 'evidence' alanina "
            "ciktidan AYNEN alinti yap (yorum degil, kanit).\n"
            "6) VERI UYDURMA YASAGI: bir arama/geocode/API/okuma BASARISIZ olursa "
            "(403, bos yanit, hata) o degeri (koordinat, ID, URL, isim, sayi) ASLA "
            "tahminle ya da uydurmayla doldurma. Gercek veri alinamadiysa farkli bir "
            "GERCEK kaynak dene; olmazsa 'none' + neden yaz.\n"
            "\n"
            "## FINDING ALANI (ZORUNLU)\n"
            "Her adimda 'finding' alanini EKLE:\n"
            '  {"finding": {"var": true/false, "severity": "...", '
            '"type": "tek_tip", "evidence": "ciktidan somut alinti"}}\n'
            "Bulgu yoksa: {\"finding\": {\"var\": false, \"evidence\": \"<neden kanit yok>\"}}\n"
            "\n"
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


    @staticmethod
    def _http_default_headers(headers: dict) -> dict:
        headers = dict(headers or {})
        if not any(k.lower() == "user-agent" for k in headers):
            headers["User-Agent"] = "losmanchos-agent/1.0 (research; Termux)"
        if not any(k.lower() == "accept" for k in headers):
            headers["Accept"] = "application/json, text/plain, */*"
        return headers

    @staticmethod
    def _http_fallback_data(method: str, data, payload: str):
        """POST/PUT/PATCH + data bos + payload form-encoded gibiyse -> payload'i data yap."""
        if method in ("POST", "PUT", "PATCH") and not data and payload:
            pl = (payload or "").strip()
            if "=" in pl and " " not in pl.split("=")[-1].strip():
                return pl
        return data


    _SQL_PATTERNS = [
        r"SQL syntax", r"mysql_fetch", r"Warning:\s*mysql",
        r"ORA-\d{4,}", r"Microsoft OLE DB.*SQL Server",
        r"ODBC SQL Server Driver", r"PostgreSQL.*ERROR",
        r"unclosed quotation mark", r"quoted string not properly terminated",
        r"SQLSTATE\[", r"\bSQL error\b", r"syntax error at or near",
    ]


    def _exec_http(self, action: str, payload: str) -> Observation:
        if not HAS_REQUESTS:
            return Observation(kind="no_response", reason="requests yok",
                               detail="requests kutuphanesi kurulu degil", payload_sent=payload)
        url, method, params, data, headers = self._parse_http_action(action)
        headers = self._http_default_headers(headers)
        if not url:
            return Observation(kind="skipped", detail="URL cikarilamadi", payload_sent=payload)
        data = self._http_fallback_data(method, data, payload)

        try:
            r = requests.request(
                method, url,
                params=params, data=data, headers=headers,
                timeout=10, verify=False, allow_redirects=True,
            )
        except requests.exceptions.Timeout:
            return Observation(kind="no_response", reason="timeout",
                               detail=f"{method} {url} -> timeout (10s)", payload_sent=payload)
        except requests.exceptions.ConnectionError as e:
            return Observation(kind="no_response", reason=self._classify_connection_error(e),
                               detail=f"{method} {url} -> connection error: {str(e)[:200]}",
                               payload_sent=payload)
        except Exception as e:
            return Observation(kind="no_response", reason="unknown",
                               detail=f"{method} {url} -> {type(e).__name__}: {str(e)[:200]}",
                               payload_sent=payload)

        body = r.text or ""
        kind = "success" if 200 <= r.status_code < 400 else "error_response"
        body_excerpt, inputs, form_actions = self._body_excerpt(body)
        reflected, reflected_ctx = self._detect_reflection(body, payload)
        sql_error, sql_error_ctx = self._detect_sql_error(body)
        size = len(body)

        post_body_empty = False
        post_body_sent = None
        if method in ("POST", "PUT", "PATCH"):
            post_body_sent = data
            if not data or not str(data).strip():
                post_body_empty = True

        return Observation(
            kind=kind,
            detail=f"{method} {url} -> {r.status_code} ({size} bayt)"
                   + (f" [reflected]" if reflected else "")
                   + (f" [sql_error]" if sql_error else "")
                   + (f" [POST_BOS]" if post_body_empty else ""),
            status=r.status_code,
            body_excerpt=body_excerpt,
            payload_sent=payload,
            extra={
                "headers": dict(r.headers),
                "reflected": reflected,
                "reflected_ctx": reflected_ctx[:300],
                "sql_error": sql_error,
                "sql_error_ctx": sql_error_ctx[:400],
                "body_size": size,
                "url": url,
                "method": method,
                "post_body_sent": str(post_body_sent)[:200] if post_body_sent else None,
                "post_body_empty": post_body_empty,
                "form_inputs": inputs[:20] if inputs else [],
                "form_actions": form_actions[:5] if form_actions else [],
            },
        )


    # ─── Ana dongu ──────────────────────────────────────────────
    def _step_action_spec(self, idx: int) -> dict:
        """Adimin eylem spec'i. TOKEN TASARRUFU: onceki adim sonunda 'sonraki eylem' zaten
        hesaplandiysa (last.next_spec) onu KULLAN, ayni soruyu LLM'e iki kez sorma."""
        if idx == 0:
            return self._initial_plan()
        last = self.results[-1] if self.results else StepResult(idx - 1, "?", Observation("skipped"))
        if last.next_spec and last.next_spec.get("action"):
            return last.next_spec
        return self._next_action(last, idx)

    def _attempt_exceeded(self, idx: int, step: dict, action_spec: dict) -> bool:
        """Ayni (adim, eylem) icin deneme sayacini artir; sinir asildiysa adimi atla (True)."""
        key = f"{idx}:{action_spec.get('action', '')[:80]}"
        self._attempts[key] = self._attempts.get(key, 0) + 1
        if self._attempts[key] <= self.max_attempts_per_step:
            return False
        self.on_info(f"  ⚠ {self.max_attempts_per_step} deneme asildi, adim atlaniyor")
        self.results.append(StepResult(
            step_idx=idx, action=step["action"],
            observation=Observation(kind="skipped", detail="max deneme"),
            decision="atla", resolved=False,
        ))
        return True

    def _show_observation(self, obs: Observation) -> None:
        """Yesil / kirmizi gosterim."""
        if obs.kind == "success":
            self.on_success(f"  ✓ {obs.detail[:100]}")
        elif obs.kind == "no_response":
            self.on_error(f"  ⚠ yanit yok ({obs.reason}): {obs.detail[:100]}")
        elif obs.kind == "error_response":
            self.on_error(f"  ✗ {obs.detail[:100]}")
        else:
            self.on_info(f"  · {obs.detail[:100]}")

    def _update_net_block(self, obs: Observation, streak: int) -> int:
        """ORTAM ENGELI devre kesici: ust uste ag-engeli (reset/dns/timeout) -> hedef bu
        agdan erisilemiyor; kalan adim + alternatif + selfheal ATLANIR (bosuna LLM/komut
        yakma). Gercek yanit (success/error) sayaci sifirlar. Donus: yeni sayac."""
        if obs.kind == "no_response" and obs.reason in ("reset", "dns", "timeout"):
            streak += 1
            if streak >= 2:
                self._env_blocked = True
                self.on_error("  🛑 ORTAM ENGELİ: hedefe bu ağdan erişilemiyor "
                              f"({obs.reason}) — boşuna LLM yakmamak için durdu")
        elif obs.kind in ("success", "error_response"):
            streak = 0   # sunucudan gercek yanit geldi
        return streak

    def _apply_decision(self, sr: StepResult, idx: int) -> str:
        """LLM karar versin: devam/tekrar/atla/dur. Bulguyu kaydeder. Donus: karar."""
        decision = self._next_action(sr, idx + 1)
        sr.decision = decision.get("decision", "devam")
        sr.next_action = decision.get("action", "")
        sr.next_spec = decision        # sonraki adim bastan bunu kullanacak (tekrar sorma)
        fnd = decision.get("finding") or {}
        if fnd.get("var"):
            sr.observation.finding = fnd
            self.on_info(
                f"  🎯 BULGU [{fnd.get('severity','?')}]: "
                f"{fnd.get('type','?')} — {fnd.get('evidence','')[:80]}"
            )
            self.memory_notes.append(
                f"BULGU[{fnd.get('severity','?')}] {fnd.get('type','?')}: "
                f"{fnd.get('evidence','')[:200]}"
            )
        if sr.decision == "dur":
            self.on_info("  🛑 LLM 'dur' dedi")
        elif sr.decision == "atla":
            self.on_info("  ⏭ LLM 'atla' dedi")
        return sr.decision

    def _try_alternatives(self, unresolved: list) -> None:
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

    def _selfheal_note(self, unresolved: list) -> str:
        """Alternatifler de yetmediyse kendi kodunu yazip dene. Rapor notunu dondurur.
        NOT: attribute adi self.exp (self.expertise diye okununca hep None donup
        guvenlik-alani selfheal atlamasi CALISMIYORDU — duzeltildi)."""
        exp = getattr(self, "exp", None)
        dom = exp.get("domain", "") if isinstance(exp, dict) else ""
        if not (unresolved and not self._env_blocked and dom != "security"
                and sum(1 for r in self.results if r.resolved) * 2 < len(self.steps)):
            return ""
        note = ""
        try:
            import sys as _sys, os as _os
            root = _os.path.dirname(_os.path.dirname(_os.path.abspath(__file__)))
            if root not in _sys.path:
                _sys.path.insert(0, root)
            import selfheal
            from config import CONFIG as _CFG
            _os.makedirs(str(_CFG.work_dir), exist_ok=True)
            selfheal._CL = self.client
            selfheal.WD = str(_CFG.work_dir)
            self.on_info("\n🛠 Alternatifler yetmedi: selfheal devrede (kod yaz → çalıştır → doğrula)")
            ok, msg = selfheal.solve(self.task, 5)
            if ok:
                self.on_success(f"  ✓ selfheal: {msg[:150]}")
                self.memory_notes.append(f"COZUM: {self.learn_key[:60]} | selfheal -> {msg[:100]}")
                note = f"\n\n## SELFHEAL\n✓ {msg}"
            else:
                self.on_error(f"  ✗ selfheal başarısız: {msg[:150]}")
                note = f"\n\n## SELFHEAL\n✗ {msg}"
        except (Exception, SystemExit) as e:
            self.on_error(f"selfheal hata: {e}")
        return note

    def _env_blocked_note(self) -> str:
        if not getattr(self, "_env_blocked", False):
            return ""
        return ("\n\n## ORTAM ENGELİ\n🛑 Hedefe bu ağdan erişilemiyor "
                "(üst üste bağlantı reset/dns/timeout). Kalan adımlar, "
                "alternatifler ve selfheal ATLANDI (boşuna LLM/komut yakmamak için). "
                "Öneri: sistem VPN'i aç, farklı ağ dene veya erişilebilir bir hedef seç.")

    def run(self) -> str:
        """Adimlari sirayla uygula, takilinca _final_check ile kullaniciya sor."""
        if not self.steps:
            self.on_error("Expertise'ten adim gelmedi, calistirilamiyor.")
            return "⚠ Metodoloji bos."

        self.on_info(f"🧭 {len(self.steps)} adimlik metodoloji uygulaniyor")
        self._env_blocked = False
        net_streak = 0

        for idx in range(len(self.steps)):
            if self.stop_requested or self._env_blocked:
                break
            step = self.steps[idx]
            self.on_info(f"\n▸ Adım {idx + 1}/{len(self.steps)}: {step['action'][:60]}")

            action_spec = self._step_action_spec(idx)
            if self._attempt_exceeded(idx, step, action_spec):
                continue

            obs = self._execute(action_spec)
            self._show_observation(obs)

            sr = StepResult(step_idx=idx, action=step["action"],
                            observation=obs, resolved=(obs.kind == "success"))
            # Ogrenme icin CALISTIRILAN somut komutu ve turunu sakla (aciklama degil!)
            sr.exec_kind = action_spec.get("kind", "")
            sr.exec_command = (action_spec.get("action") or "").strip()
            self.results.append(sr)

            # Gozlem anlamliysa memory'ye not
            if obs.kind == "no_response" and obs.reason:
                self.memory_notes.append(
                    f"{self.learn_key[:60]} | adim {idx+1} | yanit yok ({obs.reason}): {obs.detail[:120]}"
                )

            net_streak = self._update_net_block(obs, net_streak)
            if self._env_blocked:
                break

            if idx < len(self.steps) - 1 and self._apply_decision(sr, idx) == "dur":
                break

        # Is bitti — cozulmemis adimlar icin TUM secenekleri sirayla dene (otonom).
        # ORTAM ENGELI varsa ATLA: erisilemeyen hedef icin alternatif uretmek bosa LLM.
        unresolved = [r for r in self.results if not r.resolved and r.observation.kind != "skipped"]
        if unresolved and not self._env_blocked:
            self._try_alternatives(unresolved)
        sh_note = self._selfheal_note(unresolved)

        # Strateji ogren: ise YARAYAN komutlari kaydet (bir dahaki benzer gorevde kullanilsin)
        try:
            self._learn_strategy()
        except Exception:
            pass
        # Otomatik skill: gorev TAM basariliysa yontemi yeniden-kullanilabilir skill yap
        try:
            self._maybe_save_skill()
        except Exception:
            pass
        return self._format_report() + sh_note + self._env_blocked_note()

    def _maybe_save_skill(self):
        """Görev tam çözüldüyse (tüm adımlar) işe yarayan yöntemi SKILL olarak kaydet.
        Kendini geliştirmenin halkası: aynı tür işi bir daha sıfırdan çözme."""
        import re
        total = len(self.results)
        resolved = sum(1 for r in self.results if r.resolved)
        if total < 2 or resolved != total:
            return   # yalnızca TAM başarılı + anlamlı görevler
        # Skill gövdesi "işe yarayan komutlar" der -> açıklama değil GERÇEK komut yaz
        ok_cmds = []
        for r in self.results:
            if r.resolved and r.exec_kind == "shell":
                cmd = (r.exec_command or "").strip()
                if cmd and cmd not in ok_cmds:
                    ok_cmds.append(cmd)
        if len(ok_cmds) < 2:
            return
        # Ad: TEMİZ görevden 2-3 anlamlı kelime (slug) — env/[ORTAM] boilerplate değil
        words = [w for w in re.findall(r"\w{3,}", (self.learn_key or "").lower())
                 if w not in ("için", "bir", "yap", "ile", "olan", "http", "https", "www",
                              "ortam", "dizin", "dizini", "baglam", "hedef")][:3]
        name = "oto-" + "-".join(words) if words else ""
        if not name or len(name) < 6:
            return
        from agent import skillbook
        # Var olan skill'i (kullanıcı/örnek) EZME; sadece yeni oto-skill yaz
        if skillbook.load(name):
            return
        desc = (self.learn_key or "").strip().split("\n")[0][:120]
        body = ("Bu yöntem geçmişte bu görevi ÇÖZDÜ. İşe yarayan komutlar (sırayla):\n"
                + "\n".join(f"{i+1}. {c[:160]}" for i, c in enumerate(ok_cmds[:8])))
        tags = self.exp.get("domain", "genel")
        ok, _msg = skillbook.save(name, desc, body, tags=tags)
        if ok:
            self.on_success(f"   🧩 Yeni skill öğrenildi: {name}")

    def _learn_strategy(self):
        """Çözülen adımların ÇALIŞTIRILAN SHELL komutlarını strateji olarak kaydet.
        (Açıklama değil gerçek komut — yoksa öğrenme katmanı replay'de patlar.)"""
        ok_cmds = []
        for r in self.results:
            # sadece shell türü + gerçek komut (learned_router executor.run ile oynatacak)
            if r.resolved and r.exec_kind == "shell":
                cmd = (r.exec_command or "").strip()
                if cmd and cmd not in ok_cmds:
                    ok_cmds.append(cmd)
        if not ok_cmds:
            return   # çalıştırılabilir komut yok -> yanlış öğrenme olmasın
        from agent.strategy_memory import get_strategy
        plan = [s.get("action", "")[:120] for s in self.steps[:5]]
        get_strategy().record(self.learn_key, plan, ok_cmds, success=True)
        self.on_info(f"   📚 Strateji öğrenildi ({len(ok_cmds)} işe yarayan komut)")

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
                '{"action": "somut eylem (HTTP icin URL+method, shell icin komut, browser icin TAM url)",\n'
                ' "kind": "http" | "shell" | "file" | "browser" | "none",\n'
                '   # browser = JS ile yuklenen/dinamik/bot-korumali sayfayi gercek tarayiciyla oku (curl bos doner)\n'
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
                    f"COZUM: {self.learn_key[:60]} | secenek [{n}] '{label[:60]}' -> {obs.detail[:100]}"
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
                f"COZULEMEDI: {self.learn_key[:60]} | {n_tried} alternatif denendi"
            )

    # ─── Yardimcilar ───────────────────────────────────────────
    @staticmethod
    def _truncate_prompt(prompt: str, limit: int = PROMPT_MAX_CHARS) -> str:
        """Son çare: prompt sınırı aşarsa ORTADAN kırp. Baştaki görev ve
        sondaki talimat (JSON formatı vb.) korunur; sadece orta doldurma atılır."""
        if len(prompt) <= limit:
            return prompt
        head = int(limit * 0.6)
        tail = limit - head
        return (prompt[:head]
                + f"\n\n... [prompt kisaltildi: {len(prompt) - limit} karakter atlandi] ...\n\n"
                + prompt[-tail:])

    def _ask(self, prompt: str) -> str:
        prompt = self._truncate_prompt(prompt)
        try:
            from ui.code_display import activity as _activity
        except Exception:
            _activity = None

        def _once():
            chunks = []
            _spin = _activity("LLM düşünüyor") if _activity else None
            if _spin:
                _spin.start()
            try:
                for c in self.client.complete(prompt, task_type="chat"):
                    if _spin and chunks == []:
                        _spin.stop()      # ilk parça geldi, sayacı kapat
                        _spin = None
                    chunks.append(c)
            finally:
                if _spin:
                    _spin.stop()
            return "".join(chunks)

        import time as _time
        for _attempt in range(3):
            try:
                return _once()
            except Exception as e:
                # Hız limiti ("çok sık", rate limit): üstel backoff ile bekle, yeniden dene
                if _is_rate_limit_err(e) and _attempt < 2:
                    _wait = 8 * (2 ** _attempt)   # 8s, 16s
                    self.on_info(f"⏳ LLM hız limiti — {_wait}s bekleniyor ({_attempt + 1}/2)")
                    _time.sleep(_wait)
                    continue
                # Ağ koptuysa: bağlantıyı bekle, 1 kez yeniden dene
                from tools import net as _net
                if _net.looks_like_net_error(e) and not _net.is_online():
                    self.on_error("📡 internet koptu — bağlantı bekleniyor (boşa LLM çağrısı yok)")
                    if _net.wait_online(max_wait=120, on_status=self.on_info):
                        try:
                            return _once()
                        except Exception as e2:
                            e = e2
                self.on_error(f"LLM hatasi: {e}")
                return ""
        return ""


