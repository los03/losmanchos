"""AgentLoop mixin: _system_prompt, _identity_prefix, _get_history, _initial_prompt, _continue_prompt (loop.py'den ayrıldı)."""
from config import CONFIG
from agent.loop_common import SYSTEM_BASE, TaskState


class PromptMixin:
    def _system_prompt(self) -> str:
        result = SYSTEM_BASE
        result = result.replace('{name}', CONFIG.personality_name)
        result = result.replace('{tone}', CONFIG.personality_tone)
        result = result.replace('{work_dir}', str(CONFIG.work_dir))
        result = result.replace('{base_dir}', str(CONFIG.base_dir))
        result = result.replace('{context}', self.context.summary())
        result = result.replace('{brain}', self.memory.summary())
        return result

    def _identity_prefix(self) -> str:
        """Sohbet promptunun basina kimlik (DeepSeek web API system_prompt'u yok sayar)."""
        return ("[KIMLIK] Adin Losmanchos (kisaca Los). Termux uzerinde calisan otonom bir ajansin; "
                f"dusunmeyi LLM yapar, isi Termux'ta sen yaparsin. Ton: {CONFIG.personality_tone}. "
                "Kendini asla 'DeepSeek' diye tanitma. Turkce cevap ver.\n\n")

    def _get_history(self) -> str:
        """Son 10 mesajı API'den çek, prompt formatına çevir."""
        try:
            import httpx
            r = httpx.get(
                f"{CONFIG.api_base}/chat/history_messages",
                headers=self.client.headers,
                params={"chat_session_id": self.client.session_id},
                timeout=10,
            )
            if r.status_code != 200:
                return ""
            msgs = r.json().get("data", {}).get("biz_data", {}).get("chat_messages", []) or []
            recent = msgs[-10:]
            history = []
            for m in recent:
                role = "Kullanıcı" if m.get("role") == "user" else "Asistan"
                content = ""
                for frag in m.get("fragments", []):
                    content += frag.get("content", "")
                if content:
                    # JSON sizintisini filtrele (MethodRunner prompt'lari history'e girmesin)
                    _cs = content.strip()
                    if _cs.startswith("{") and ('"kind"' in _cs or '"finding"' in _cs):
                        continue
                    if "```" in content:
                        limit = 2000
                    else:
                        limit = 300
                    history.append(f"{role}: {content[:limit]}")
            return "\n".join(history)
        except Exception:
            return ""

    def _initial_prompt(self, state: TaskState, project: dict = None) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        project_info = ""
        if project:
            project_info = f"\n\n## PROJE BİLGİSİ\n- Proje dizini: {project['path']}\n- Kaynak dosya: {project['source']}\n"
        # Calisma dizini (LLM mutlak yol kullansin)
        try:
            project_info += f"\n## CALISMA DIZINI (cwd): {CONFIG.work_dir}\n"
            project_info += f"## Ajanin kendi kodu: {CONFIG.base_dir}\n"
            # Onceki asistan mesaji (secenek baglami icin)
            last_asst = self.context.data.get("last_assistant_msg", "")
            if last_asst:
                project_info += f"\n## ONCEKI ASISTAN MESAJI (baglam - secenek varsa)\n{last_asst[:1500]}\n"
        except Exception:
            pass
        return (
            f"Kullanıcı isteği: {state.request}\n\n"
            f"Plan:\n{plan_txt}{project_info}\n\n"
            f"GOREV: Istegi yerine getirecek SHELL KOMUTUNU tek ```bash blogu icinde yaz.\n"
            f"KURALLAR:\n"
            f"- SADECE ```bash ... ``` blogu yaz. Baska hicbir sey yazma.\n"
            f"- 'Öneri:', 'TASK', 'Ancak', 'Sorun', 'Düşünce', 'Yapılacak:' gibi ACIKLAMA/dusunce YASAK.\n"
            f"- Kullaniciya sorma, kendin karar ver.\n"
            f"- Once mevcut durumu kontrol et (test -f, command -v vb.), sonra degisikligi yap.\n"
            f"- Termux ayarlari icin DOGRU dosyayi sec:\n"
            f"  * Renkler (background, foreground, cursor, color0..15) -> ~/.termux/colors.properties (HEX: #000000, #8B0000)\n"
            f"  * fontsize, extra-keys, cursor-style, fullscreen -> ~/.termux/termux.properties\n"
            f"  * termux.properties'e ASLA background/foreground YAZMA; colors.properties'e ASLA fontsize YAZMA.\n"
            f"- Her komut blogunda SADECE O ANDAKI ADIMI yap. Plan birden fazla adimsa, ilk komutta sadece 1. adimi yap, DONE yazma.\n"
            f"- termux-reload-settings'i her degisiklikten sonra calistir.\n"
            f"- termux-notification / termux-battery-status / termux-camera-photo / termux-location / termux-toast / termux-vibrate gibi termux-* komutlari KULLANMADAN ONCE kontrol et:\n"
            f"  * `pm list packages | grep com.termux.api` -> cikti BOSSA 'Termux:API' uygulamasi YOK.\n"
            f"  * Bu durumda komutu DENEME. Kullaniciya KISA bir mesaj yaz (URL YAZMA):\n"
            f"    'Termux:API uygulamasi kurulu degil. F-Droid veya Play Store'dan Termux:API uygulamasini kurmalisin. pkg install termux-api sadece komutlari kurar, uygulamayi kurmaz.'\n"
            f"  * URL/link YAZMA; DeepSeek URL'leri otomatik cekmeye calisir ve cevap kirlenir.\n"
            f"  * Cikti VARSA termux-* komutunu normal kullan (5s icinde cevap gelir).\n"
            f"- ANSI escape (\\033[...) veya 'clear' ile kandirma YASAK.\n"
            f"- Is bittiyse (yapilacak bir sey yoksa) sadece DONE yaz.\n\n"
            f"## ARAC CAGIRMA (TOOL)\n"
            f"Mevcut araclari kullanmak icin:\n"
            f"```\n"
            f'TOOL: arac_adi({{"param": "deger"}})\n'
            f"```\n"
            f"Ornekler:\n"
            f'- GitHub arama: TOOL: github_search({{"query": "stock analysis python"}})\n'
            f'- README oku: TOOL: github_readme({{"repo": "ranaroussi/yfinance"}})\n'
            f'- Depoyu indir: TOOL: fetch_repo({{"repo": "ranaroussi/yfinance", "target_name": "yfinance"}})\n'
            f"\n"
            f"NOT: bash blogu YERINE TOOL kullan. Arac mevcutsa bash ile tekrar yazma."
        )

    def _continue_prompt(self, state: TaskState, feedback: str, project: dict = None) -> str:
        plan_txt = "\n".join(f"{i}. {s}" for i, s in enumerate(state.plan, 1)) or "(plan yok)"
        # Gecmis hatalar + cozumler
        _mem_block = ""
        try:
            _errs = self.memory.data.get("errors", [])[-3:]
            if _errs:
                _lines = ["\n## GECMIS HATALAR (tekrar etme)"]
                for e in _errs:
                    _err = (e.get("error", "") or "")[:120]
                    _sol = (e.get("solution", "") or "")[:120]
                    _cnt = e.get("occurrences", 1)
                    _lines.append(f"- [{_cnt}x] {_err}")
                    if _sol:
                        _lines.append(f"  COZUM: {_sol}")
                _mem_block = "\n".join(_lines) + "\n"
        except Exception:
            pass
        # Onceki asistan mesajini baglam olarak ekle
        _ctx_block = ""
        try:
            _last = self.context.data.get("last_assistant_msg", "")
            if _last:
                _ctx_block = f"\n## ONCEKI ASISTAN MESAJI (baglam)\n{_last[:1500]}\n"
        except Exception:
            pass

        # ── Ilk adim (henuz komut yok) -> kisa prompt ──
        if not state.last_command:
            return (
                f"Plan:\n{plan_txt}\n\n"
                f"Adim {state.current_step + 1}.\n"
                f"{feedback}\n\n"
                f"## cwd: {CONFIG.work_dir}\n\n"
                f"{_mem_block}"
                f"SADECE ```bash ... ``` blogu yaz. Mevcut araclari kullan."
            )
        # ── Plan bitti + basarili -> sadece DONE ──
        if state.last_ok and state.current_step >= len(state.plan):
            return "Plan tamamlandi ve son komut basarili. SADECE DONE yaz." + (_mem_block or "") + (_mem_block or "")

        # ── BASARISIZ komut sonrasi KISA prompt (LLM bogulmasin) ──
        if not state.last_ok and state.last_command:
            return (
                f"Plan:\n{plan_txt}\n\n"
                f"Adım {state.current_step + 1}.\n"
                f"{feedback}\n\n"
                f"## BASARISIZ KOMUT: {state.last_command[:200]}\n"
                f"## HATA: {(state.last_output or '')[:400]}\n\n"
                f"## cwd: {CONFIG.work_dir}\n\n"
                f"{_mem_block}"
                f"KURALLAR:\n"
                f"- SADECE ```bash ... ``` blogu yaz.\n"
                f"- Mevcut araclari kullan (qrcode, curl, python3, find, ls).\n"
                f"- Farkli bir yol dene.\n"
                f"- Is bittiyse DONE yaz."
            )

        # ── Onceki komut ciktisi + exit code + degisen dosyalar ──
        parts = []

        if state.last_command:
            parts.append(f"## SON KOMUT\n```bash\n{state.last_command[:500]}\n```")

        exit_code = getattr(state, "last_exit_code", 0)
        ok_str = "BASARILI" if state.last_ok else "HATA"
        parts.append(f"## SON KOMUT DURUMU: {ok_str} (exit_code={exit_code})")

        last_out = state.last_output or ""
        if last_out:
            # Kisalt: ilk 700 + son 700 (toplam max 1500 char)
            if len(last_out) > 1500:
                last_out = last_out[:700] + "\n... (kirpildi) ...\n" + last_out[-700:]
            parts.append(f"## SON KOMUT CIKTISI\n```\n{last_out}\n```")

        new_files = getattr(state, "last_new_files", []) or []
        if new_files:
            lines = ["## SON KOMUTTA OLUSAN/DEGISEN DOSYALAR"]
            for nf in new_files[:10]:
                path = nf.get("path", "?")
                size = nf.get("size", 0)
                ftype = nf.get("type", "?")[:80]
                lines.append(f"- {path} ({size} byte) — {ftype}")
            parts.append("\n".join(lines))

        # Hizli kontrol sonuclari (gercek veri)
        quick = getattr(state, "quick_checks", []) or []
        if quick:
            lines = ["## HIZLI KONTROL SONUCLARI (gercek veri - kullan)"]
            for qc in quick:
                if qc.get("ok") and qc.get("output"):
                    cmd = qc.get("command", "")[:60]
                    out = qc.get("output", "").strip()[:200]
                    lines.append(f"- {cmd} → {out}")
            if len(lines) > 1:
                parts.append("\n".join(lines))

        # Son komut basarisizsa alternatif oner
        if not state.last_ok and state.last_command:
            parts.append("## SON KOMUT BASARISIZ. Farkli bir yol dene (pip, python3, curl, wget, vb.).")
        # Calisma dizini bilgisi (LLM mutlak yol kullansin)
        try:
            parts.append(f"## CALISMA DIZINI (cwd): {CONFIG.work_dir}")
        except Exception:
            pass

        if _mem_block:
            parts.append(_mem_block)
        if _mem_block:
            parts.append(_mem_block)
        context_block = "\n\n".join(parts)

        return (
            f"Plan:\n{plan_txt}\n\n"
            f"Adım {state.current_step + 1}.\n"
            f"{feedback}\n\n"
            f"{context_block}\n\n"
            f"KURALLAR (MUTLAK):\n"
            f"- Cevabin SADECE ```bash ... ``` blogu veya tek kelime DONE olsun.\n"
            f"- 'Öneri:', 'Sorun', 'Ancak', 'Düşünce', aciklama cumlesi YASAK.\n"
            f"- Son komut ciktisi varsa onu KULLAN, sifirdan placeholder yazma.\n"
            f"- Termux ayari icin ~/.termux/ + termux-reload-settings; ANSI/clear YASAK.\n"
            f"- Is bittiyse sadece DONE yaz.\n"
            f"- SON KOMUT BASARILIYSA (exit 0, cikti var) DONE yaz. Ekstra dogrulama/ls/pwd/cat YAPMA.\n"
            f"- Kullanici 'dogrula' demedikce kontrol komutu yazma.\n"
            f"- Sadece son komut HATA verdiyse duzeltme komutu yaz."
        )
