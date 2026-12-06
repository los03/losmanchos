# -*- coding: utf-8 -*-
"""MethodRunner parcasi: LLM cevabi ayristirma, gozlem sinyalleri ve rapor bicimleme.

agent/method.py'den ayrildi; metotlar MethodRunner'a mixin olarak eklenir. Davranis birebir ayni.
"""
import json
import re

from agent.method_types import Observation  # noqa: F401


class ParseMixin:
    def _format_observation_signals(self, obs: Observation) -> str:
        """Gozlem verisini LLM'e HAM olarak ver. Yorum YOK.

        LLM ham veriyi gorur, kendi yorumlar. Liste/kural yok.
        """
        ex = obs.extra or {}
        lines = []

        # Temel gercekler (veri, yorum degil)
        if obs.status:
            lines.append(f"  ## HTTP: {obs.status}")
        if obs.reason:
            lines.append(f"  ## BAGLANTI: {obs.reason}")
        if ex.get("post_body_empty"):
            lines.append("  ## POST BODY: BOS (payload sunucuya gitmedi)")
        elif ex.get("post_body_sent"):
            lines.append(f"  ## POST BODY: {ex['post_body_sent'][:200]}")
        if ex.get("reflected"):
            lines.append(f"  ## YANSIMA: payload response'ta goruldu")
            if ex.get("reflected_ctx"):
                lines.append(f"     ...{ex['reflected_ctx'][:250]}...")
        if ex.get("sql_error"):
            lines.append(f"  ## SQL HATA MESAJI TESPIT EDILDI")
            if ex.get("sql_error_ctx"):
                lines.append(f"     ...{ex['sql_error_ctx'][:300]}...")
        if ex.get("body_size"):
            lines.append(f"  ## BOYUT: {ex['body_size']} bayt")

        # Response'un tamami (HTML'den arindirilmis)
        if obs.body_excerpt:
            lines.append(f"  ## RESPONSE:\n{obs.body_excerpt[:3000]}")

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

        # 4) POST body — JSON veya form-encoded
        if method in ("POST", "PUT", "PATCH"):
            # Once JSON dene
            bm = re.search(r"\{[^{}]*\}", action)
            if bm:
                data = bm.group(0)
            else:
                # Form-encoded: "key=value&key2=value2" — action icinde ara
                # (tirnak icinde veya tirnaksiz, URL'den SONRA)
                fm = re.search(r"(?:^|\s|['\"])([\w.-]+=[^\s'\"&]+(?:&[\w.-]+=[^\s'\"&]+)*)(?:['\"]|$)", action)
                if fm:
                    data = fm.group(1)
                else:
                    # Son sans: action'da "username=", "password=" gibi ipucu varsa
                    # bu kismi al
                    fm2 = re.search(r"((?:[\w.-]+=[^\s'\"]+)(?:&[\w.-]+=[^\s'\"]+)*)", action)
                    if fm2:
                        data = fm2.group(1)

        return url, method, params, data, headers

    def _completion_verdict(self) -> str:
        """Kanıt kapısı: yönelim (ls/pwd) adımları kanıt sayılmaz."""
        total = len(self.results)
        # Yalnız gerçek çözüm; orientation_only (ls/pwd/which) "doğrulandı" sayılmaz
        verified = sum(1 for r in self.results if r.resolved and not r.orientation_only)
        orient = sum(1 for r in self.results if r.resolved and r.orientation_only)
        weak = [r for r in self.results
                if not r.resolved and r.observation.kind != "skipped"]
        if total == 0:
            return "❓ HÜKÜM: adım çalışmadı."
        if verified == total and total > 0:
            return f"✅ HÜKÜM: TAMAMLANDI ({verified}/{total} adım doğrulandı)."
        if verified == 0:
            extra = f" ({orient} adım yalnız yönelim: ls/pwd — kanıt değil)" if orient else ""
            return (f"❌ HÜKÜM: YAPILAMADI (0/{total} adım doğrulanamadı){extra}. "
                    f"Sonuç başarılı DEĞİL; nedeni rapordaki gözlemlerde.")
        return (f"⚠ HÜKÜM: KISMEN ({verified}/{total} doğrulandı, {len(weak)} adım doğrulanamadı"
                + (f", {orient} yönelim" if orient else "")
                + "). Sonucu kabul etmeden önce doğrulanamayan adımları kontrol et.")

    def _detect_needs(self) -> list:
        """GÖREV BAŞARISIZ/EKSİK kaldığında NEDEN'i otomatik teşhis et ve KULLANICIDAN ne
        gerektiğini söyle — sistem kendi eksiğini bulsun, sessizce 'yapılamadı' deyip susmasın.
        Gözlem imzalarından (tarayıcı yok, kimlik doğrulama, canlı-veri boş) eyleme dönük
        ihtiyaçlar çıkarır. Döner: kısa ihtiyaç cümleleri (benzersiz, sıralı)."""
        needs, seen = [], set()

        def _add(key, msg):
            if key not in seen:
                seen.add(key); needs.append(msg)

        for r in self.results:
            obs = r.observation
            detail = (obs.detail or "").lower()
            reason = (obs.reason or "").lower()
            if reason == "browser_unavailable" or "playwright" in detail or "tarayıcı burada çalışmıyor" in detail:
                _add("browser", "Bu görev JS/dinamik (bot-korumalı) sayfa gerektiriyor; burada tarayıcı yok "
                                "→ GitHub Actions'ta çalıştır (orada Playwright var) ya da sayfanın API'sini kullan.")
            if obs.status in (401, 403) or any(w in detail for w in
                    ("unauthorized", "forbidden", "api key", "api anahtar", "token gerek", "kimlik doğrula", "401", "403")):
                _add("auth", "Bu kaynak kimlik doğrulama istiyor; çalışması için bir API anahtarı/token ver "
                             "(ben güvenli şekilde kullanırım, state/'e yazılır, git'e girmez).")
            if obs.extra.get("output_zero_result") and r.exec_kind in ("http", "shell", "browser"):
                _add("livedata", "Canlı/dinamik veri (ör. fiyat/stok) statik çekimle gelmiyor; güvenilir sonuç için "
                                 "bir API anahtarı (ör. bu servisin resmi API'si) ya da Actions'ta tarayıcı gerekir.")
            if obs.extra.get("output_corrupt_download"):
                _add("baddl", "İndirilen dosya resim/binary değil (hata sayfası/boş geldi); URL yanlış ya da "
                              "erişim engelli olabilir — doğru/erişilebilir bir kaynak URL'si ya da resmi API gerekir.")
            _lw = obs.extra.get("login_required")
            if _lw:
                _add("login", f"Bu sayfa GİRİŞ istiyor; giriş olmadan bilgi gelmiyor. '{_lw}' için giriş "
                              f"bilgisini (parolayı sohbete YAZMADAN) şununla ver: "
                              f"`python -m agent.sitelogin ekle {_lw} <kullanıcı> <parola>` — sonra tekrar deneyeyim.")
            _cap = obs.extra.get("captcha_required")
            if _cap:
                _add("captcha", f"'{_cap}' sayfasında CAPTCHA/insan-doğrulama (veya 2FA) var. Bunu OTOMATİK "
                                f"çözmem (bot korumasını aşmak olur). Görünür bir tarayıcıda sen çöz; ya da "
                                f"siteyi kendi tarayıcında açıp giriş/doğrulamayı tamamla, sonra bilgiyi birlikte alalım.")
        return needs

    def _format_report(self) -> str:
        lines = [f"## METODOLOJI RAPORU: {self.exp.get('domain', 'genel')}",
                 self._completion_verdict(), ""]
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

        resolved = sum(1 for r in self.results if r.resolved and not r.orientation_only)
        lines.append(f"ÖZET: {resolved}/{len(self.results)} adim basarili")
        # Tam başarılı DEĞİLSE: sistem kendi eksiğini söylesin (sessiz 'yapılamadı' değil)
        if resolved < len(self.results):
            needs = self._detect_needs()
            if needs:
                lines.append("\n## İHTİYAÇ / SONRAKİ ADIM (bunlar olmadan tamamlanamaz)")
                for n in needs:
                    lines.append(f"  → {n}")
        if self.memory_notes:
            lines.append("\n## NOTLAR (memory'ye yazilacak)")
            for n in self.memory_notes:
                lines.append(f"  - {n}")
        return "\n".join(lines)
