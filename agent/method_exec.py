# -*- coding: utf-8 -*-
"""MethodRunner parcasi: eylem yurutme (shell/dosya) ve cevap analizi yardimcilari.

agent/method.py'den ayrildi; metotlar MethodRunner'a mixin olarak eklenir, self.* ayni
nesnedir. HTTP istegi (_exec_http) ve onun yardimcilari testlerin `agent.method.requests`
/ `HAS_REQUESTS` patch'i icin method.py'de KALDI. Davranis birebir ayni.
"""
import json  # noqa: F401
import re  # noqa: F401

from agent.executor import classify_risk
from agent.method_types import (  # noqa: F401
    Observation, _http_error_status, _zero_result, _binary_download_corrupt)


class ExecMixin:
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
        if kind == "browser":
            return self._exec_browser(action, payload)
        return Observation(kind="skipped", detail=f"bilinmeyen kind: {kind}",
                           payload_sent=payload)

    # Tarayıcı aracından gelen "çalışmıyor/kurulum gerek" mesajlarının imzaları: gerçek
    # içerik değil, ortam eksikliği — başarı SAYILMAZ, Actions'a tırmanmak gerekir.
    _BROWSER_FAIL_SIG = (
        "playwright", "unsupported platform", "desteklemiyor", "gidilemedi",
        "baslatilamadi", "başlatılamadı", "gecersiz", "geçersiz", "yalniz http",
        "yalnız http", "kurulum", "pip install", "pkg install",
    )

    def _exec_browser(self, action: str, payload: str) -> Observation:
        """JS ile yüklenen / bot-korumalı / dinamik sayfaları GERÇEK tarayıcıyla (Playwright)
        oku — statik curl'ün göremediği içerik. action/payload içinden URL çıkarır,
        tools.tarayici.tarayici_git çağırır. Tarayıcı yoksa (ör. Termux: Playwright Android'i
        desteklemez) başarı DEĞİL, 'Actions'ta çalıştır' gözlemi döner (uydurma 'tamamlandı' yok)."""
        import re as _re
        blob = (action or "") + " " + (payload or "")
        m = _re.search(r"https?://[^\s'\"<>]+", blob)
        if m:
            url = m.group(0)
        else:
            # URL bulunamadi — son token'i dene, bos liste durumunda guvenli sekilde "" don
            toks = (payload or action or "").strip().split()
            url = toks[-1] if toks else ""
        if not url.startswith("http"):
            return Observation(kind="error_response", payload_sent=payload,
                               detail=f"tarayıcı için geçerli URL yok: {(action or '')[:120]}")
        try:
            from tools.tarayici import tarayici_git
            out = str(tarayici_git(url))
        except Exception as e:  # noqa: BLE001
            return Observation(kind="no_response", reason="browser_unavailable", payload_sent=payload,
                               detail=f"tarayıcı yüklenemedi ({type(e).__name__}); bu iş tarayıcı "
                                      f"gerektiriyor → GitHub Actions'ta çalıştır")
        low = out.lower()
        if any(sig in low for sig in self._BROWSER_FAIL_SIG) and len(out) < 400:
            # ortam tarayıcıyı desteklemiyor/kurulu değil — dürüstçe tırmanma öner
            return Observation(kind="no_response", reason="browser_unavailable", payload_sent=payload,
                               detail=f"tarayıcı burada çalışmıyor: {out[:200]} → bu sayfa JS/tarayıcı "
                                      f"gerektiriyor, GitHub Actions'ta (Playwright var) çalıştır")
        # giriş-duvarı: sayfa giriş istiyorsa, kayıtlı kimlik varsa OTOMATİK giriş + yeniden dene;
        # yoksa 'giriş gerekiyor' ihtiyacını bildir (kullanıcının uçak-bileti şikâyeti: bilgi gelmiyordu)
        try:
            from agent import sitelogin
            from config import CONFIG
            if sitelogin.giris_duvari_mi(icerik=out, url=url):
                dom = sitelogin._norm_domain(url)
                if sitelogin.al(dom, base=CONFIG.base_dir):
                    from tools.tarayici import tarayici_giris, tarayici_git as _git2
                    tarayici_giris(dom)
                    out = str(_git2(url))                         # girişten sonra yeniden çek
                if sitelogin.giris_duvari_mi(icerik=out, url=url):
                    return Observation(kind="error_response", payload_sent=payload,
                                       detail=f"sayfa GİRİŞ istiyor (giriş-arkası bilgi): {dom}",
                                       body_excerpt=out[:3000], extra={"login_required": dom})
            if sitelogin.captcha_var_mi(icerik=out):     # CAPTCHA/2FA: otomatik çözmeyiz, kullanıcıya devret
                return Observation(kind="error_response", payload_sent=payload,
                                   detail="sayfada CAPTCHA/insan-doğrulama var — otomatik çözülmez",
                                   body_excerpt=out[:3000],
                                   extra={"captcha_required": sitelogin._norm_domain(url) or url})
        except Exception:  # noqa: BLE001 — giriş-duvarı denetimi akışı bozmasın
            pass
        # render edilmiş içerik geldi — yine de 'sonuç 0' kalite denetimi uygula
        if _zero_result(out):
            return Observation(kind="error_response", payload_sent=payload,
                               detail=f"tarayıcı render etti ama sonuç SIFIR: {out[:200]}",
                               body_excerpt=out[:3000], extra={"output_zero_result": True})
        return Observation(kind="success", payload_sent=payload,
                           detail=f"tarayıcı render etti: {out[:200]}", body_excerpt=out[:3000],
                           extra={"rendered": True})

    @staticmethod
    def _clean_body(body: str):
        """HTML'den arindirilmis metin + form input/action listeleri. Donus: (ozet_metin, inputlar, actionlar)."""
        import re as _re_body
        clean = _re_body.sub(r'<script[^>]*>.*?</script>', ' ', body,
                             flags=_re_body.DOTALL | _re_body.IGNORECASE)
        clean = _re_body.sub(r'<style[^>]*>.*?</style>', ' ', clean,
                             flags=_re_body.DOTALL | _re_body.IGNORECASE)
        inputs = _re_body.findall(
            r'<input[^>]*?name\s*=\s*["\']([^"\']+)["\'][^>]*>', body, _re_body.IGNORECASE)
        form_actions = _re_body.findall(
            r'<form[^>]*?action\s*=\s*["\']([^"\']+)["\'][^>]*>', body, _re_body.IGNORECASE)
        clean = _re_body.sub(r'<[^>]+>', ' ', clean)
        clean = _re_body.sub(r'\s+', ' ', clean).strip()
        return clean, inputs, form_actions

    @staticmethod
    def _body_excerpt(body: str) -> tuple:
        """Donus: (body_excerpt, inputlar, actionlar)."""
        clean, inputs, form_actions = ExecMixin._clean_body(body)
        parts = []
        if form_actions:
            parts.append(f"[FORM ACTION: {', '.join(set(form_actions))}]")
        if inputs:
            parts.append(f"[FORM INPUTLARI: {', '.join(dict.fromkeys(inputs))}]")
        prefix = (" ".join(parts) + "\n") if parts else ""
        return prefix + clean[:3000], inputs, form_actions

    @staticmethod
    def _detect_reflection(body: str, payload: str) -> tuple:
        """Gonderilen payload (veya bir parcasi, duz ya da URL-decode) response'ta var mi?
        Donus: (var_mi, baglam)."""
        if not payload:
            return False, ""
        probe = payload.strip()[:60]
        if probe and len(probe) >= 6 and probe in body:
            i = body.find(probe)
            return True, body[max(0, i - 80):i + len(probe) + 80]
        try:
            import urllib.parse as _up
            decoded = _up.unquote(probe)
            if decoded != probe and len(decoded) >= 6 and decoded in body:
                i = body.find(decoded)
                return True, body[max(0, i - 80):i + len(decoded) + 80]
        except Exception:
            pass
        return False, ""

    @classmethod
    def _detect_sql_error(cls, body: str) -> tuple:
        """DB motorlarinin sabit hata imzalarini ara. Donus: (var_mi, baglam)."""
        import re as _re_sig
        for pat in cls._SQL_PATTERNS:
            m = _re_sig.search(pat, body, _re_sig.IGNORECASE)
            if m:
                i = m.start()
                return True, body[max(0, i - 80):i + 200]
        return False, ""

    @staticmethod
    def _classify_connection_error(e) -> str:
        s = str(e).lower()
        if "name or service" in s or "dns" in s:
            return "dns"
        if "ssl" in s or "certificate" in s:
            return "ssl"
        return "reset"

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
        if "<<" not in action and (action.count("'") % 2 != 0 or action.count('"') % 2 != 0):
            return Observation(
                kind="error_response",
                detail=f"Tirnak dengesiz (tek={action.count(chr(39))}, cift={action.count(chr(34))}): {action[:120]}",
                payload_sent=payload,
                extra={"shell_quote_imbalance": True},
            )
        # GÜVENLİK ZEMİNİ — executor ile aynı taban (bu yol da korumasiz kalmasin).
        # safe komutlar serbest akar; sadece yasakli/geri-donusu-olmayan engellenir.
        from agent import safety as _safety
        _ok, _why = _safety.check(action)
        if not _ok or classify_risk(action) == "block":
            return Observation(
                kind="error_response",
                detail=f"Güvenlik: komut engellendi ({_why or 'geri donusu olmayan islem'}): {action[:120]}",
                payload_sent=payload,
                extra={"blocked": True},
            )
        try:
            from agent.executor import fix_tmp as _fix_tmp
            action = _fix_tmp(action)   # Termux: /tmp yazılamaz -> yazılabilir dizin
            r = subprocess.run(action, shell=True, capture_output=True,
                               text=True, timeout=60, cwd=str(__import__('config').CONFIG.work_dir))
            out = (r.stdout or "") + (r.stderr or "")
            try:
                from tools import sanitize as _san
                out = _san.clean(out)   # sırlar (Bearer/api_key/token) LLM'e ham gitmesin
            except Exception:
                pass
            # exit=0 TEK BASINA basari degil: ciktida hata sinyali ara
            # (Genel hata sinyalleri — hedefe ozgu degil)
            _err_sig = (
                "error", "denied", "not found", "notfound", "failed",
                "modulenotfounderror", "importerror", "no module named",
                "traceback (most recent call last)", "access denied",
                "forbidden", "unauthorized", "timeout", "connection refused",
                "could not resolve", "cannot open", "permission denied",
                "no such file", "not acceptable", "bad gateway",
                "service unavailable", "empty response", "[]", "{}",
            )
            _out_l = (out or "").strip().lower()
            _http_err = _http_error_status(out)
            _has_err_sig = (any(sig in _out_l for sig in _err_sig) if _out_l else True) or _http_err is not None
            # "[]" veya "{}" — bos sonuc: basarisiz say (veri yok)
            _empty = _out_l in ("", "[]", "{}", "null", "none")
            # SONUÇ 0: komut calisti ama ISTENEN veriyi SIFIR buldu ("... SAYISI: 0", "0 results")
            # -> exit=0 + bos-olmayan ciktiyi yanlis 'dogrulandi' sayma (kanit kalitesi)
            _zero = _zero_result(out)
            # BOZUK İNDİRME: `file x.jpg` -> "HTML document/ASCII text" = resim/binary degil
            # (hata sayfasi/bos geldi). curl exit=0 olsa da basari sayma.
            _corrupt_dl = _binary_download_corrupt(out)

            if r.returncode != 0:
                kind = "error_response"
                _why = f"exit={r.returncode}"
            elif _empty or _has_err_sig or _zero or _corrupt_dl:
                kind = "error_response"
                _why = (f"exit=0 ama HTTP {_http_err} hatasi" if _http_err
                        else "exit=0 ama sonuc SIFIR (istenen veri bulunamadi)" if _zero
                        else "exit=0 ama indirilen dosya resim/binary DEGIL (HTML/metin geldi: hata sayfasi?)" if _corrupt_dl
                        else "exit=0 ama ciktida hata/bos sinyali var")
            else:
                kind = "success"
                _why = "exit=0 ve temiz cikti"

            return Observation(kind=kind, detail=f"{_why}: {out[:300]}",
                               body_excerpt=out[:3000], payload_sent=payload,
                               extra={"exit_code": r.returncode,
                                      "output_has_error_signal": _has_err_sig,
                                      "output_empty": _empty,
                                      "output_zero_result": _zero,
                                      "output_corrupt_download": _corrupt_dl})
        except subprocess.TimeoutExpired:
            return Observation(kind="no_response", reason="timeout",
                               detail="komut 60s'de bitmedi", payload_sent=payload)
        except Exception as e:
            return Observation(kind="no_response", reason="unknown",
                               detail=f"{type(e).__name__}: {str(e)[:200]}", payload_sent=payload)

    @staticmethod
    def _file_policy(path, write: bool):
        """LLM 'file' eylemi için yol politikası (safety zemininin dosya karşılığı).
        Döner: None (izinli) ya da ret nedeni (str).
        - Gizli alanlar (okuma+yazma yasak): ~/.ssh ~/.gnupg ~/.aws, repo state/, token dosyası
        - Yazma yasak: repo içi (work_dir hariç: kod, hakem dosyaları, .git), ev dizini altındaki
          gizli dosya/dizinler (~/.bashrc, ~/.config, ~/.termux ...)"""
        from pathlib import Path
        import config as _config
        C = _config.CONFIG
        try:
            p = Path(path).expanduser().resolve()
        except Exception:
            return "gecersiz yol"

        def _under(child, root):
            try:
                child.relative_to(Path(root).resolve())
                return True
            except Exception:
                return False

        home = Path.home().resolve()
        base = Path(C.base_dir).resolve()
        secret_dirs = [home / ".ssh", home / ".gnupg", home / ".aws", base / "state"]
        if any(_under(p, d) for d in secret_dirs) or p == Path(C.token_file).resolve():
            return "gizli alan (okuma/yazma yasak)"
        if write:
            if _under(p, base) and not _under(p, C.work_dir):
                return "repo icine yazma yasak (yalniz work dizini)"
            if _under(p, home):
                rel = p.relative_to(home)
                if rel.parts and rel.parts[0].startswith("."):
                    return "ev dizinindeki gizli dosya/dizine yazma yasak"
        return None

    def _file_blocked(self, path, write: bool, payload: str):
        why = self._file_policy(path, write)
        if why is None:
            return None
        return Observation(kind="error_response", detail=f"file {'yazma' if write else 'okuma'} engellendi: {why}",
                           payload_sent=payload, extra={"blocked": True})

    def _exec_file(self, action: str, payload: str) -> Observation:
        from pathlib import Path
        # action: "read /path" | "write /path content" | "exists /path"
        parts = action.split(None, 1)
        op = parts[0] if parts else ""
        arg = parts[1] if len(parts) > 1 else ""
        if op and op not in ("exists", "read", "write") and ("/" in op or "." in op) and payload:
            try:
                _p = Path(op).expanduser()
                if not _p.is_absolute():
                    _p = Path(__import__("config").CONFIG.work_dir) / _p
                _b = self._file_blocked(_p, True, payload)
                if _b:
                    return _b
                _p.write_text(payload)
                return Observation(kind="success", detail=f"{_p} yazildi", payload_sent=payload)
            except Exception as e:
                return Observation(kind="no_response", reason="unknown",
                                   detail=f"file write: {str(e)[:200]}", payload_sent=payload)
        try:
            if op == "exists":
                p = Path(arg.strip())
                return Observation(kind="success" if p.exists() else "error_response",
                                   detail=f"{p} {'var' if p.exists() else 'yok'}",
                                   payload_sent=payload)
            if op == "read":
                p = Path(arg.strip())
                _b = self._file_blocked(p, False, payload)
                if _b:
                    return _b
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
                _b = self._file_blocked(p, True, payload)
                if _b:
                    return _b
                p.write_text(content)
                return Observation(kind="success", detail=f"{p} yazildi", payload_sent=payload)
            return Observation(kind="skipped", detail=f"bilinmeyen file op: {op}",
                               payload_sent=payload)
        except Exception as e:
            return Observation(kind="no_response", reason="unknown",
                               detail=f"file {op}: {str(e)[:200]}", payload_sent=payload)
