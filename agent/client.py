import json
import base64
import subprocess
import logging
import time
from typing import Iterator, Optional

import httpx

from config import CONFIG

log = logging.getLogger("los.client")


CMD_RULE = (
    "SEN KOMUT URETICISISIN. Cevabin SADECE ```bash ... ``` blogu olsun.\n"
    "YASAK: 'Öneri:', 'TASK', 'Ancak', 'Sorun', 'Düşünce', 'Yapılacak:', "
    "'Şu komutu çalıştır', aciklama cumlesi, soru sorma, plan anlatma.\n"
    "SADECE komut(lar). Istek bitince veya yapilacak sey yoksa sadece DONE yaz.\n"
    "Termux ayari = ~/.termux/colors.properties veya ~/.termux/termux.properties + termux-reload-settings.\n"
    "ANSI escape (\\033[...) ve 'clear' ile kandirma YASAK.\n"
)


def with_command_rule(system_prompt: str, task_type: str) -> str:
    """command gorevinde LLM'i 'sadece bash blogu' uretmeye zorlayan kurali ekler (idempotent).
    Hem DeepSeek hem yerel model hem de damitma kaydi AYNI efektif prompt'u gorur:
    egitimde gorulen prompt = cikarimda verilen prompt."""
    if task_type != "command" or CMD_RULE in (system_prompt or ""):
        return system_prompt
    return (system_prompt + "\n\n" + CMD_RULE) if system_prompt else CMD_RULE


class DeepSeekError(Exception):
    pass


class RateLimitError(DeepSeekError):
    pass


class RetryableError(DeepSeekError):
    """Gecici ag/HTTP hatalari — guvenle yeniden denenebilir (idempotent istek)."""
    pass


class QuotaExceeded(DeepSeekError):
    pass


class DeepSeekClient:
    def __init__(self):
        self.token = self._load_token()
        self.session_file = CONFIG.state_dir / "session_id.txt"
        self.session_id: Optional[str] = None
        
        # Kayıtlı oturum varsa yükle
        if self.session_file.exists():
            saved = self.session_file.read_text().strip()
            if saved:
                self.session_id = saved
                print(f"  ℹ  Kayıtlı oturum bulundu: {saved[:8]}...")
        else:
            print("  ℹ  Yeni oturum açılacak...")

        self.headers = {
            "User-Agent": "DeepSeek/2.7.1 Android/37",
            "Accept": "application/json",
            "x-client-platform": "android",
            "x-client-version": "2.7.1",
            "x-client-locale": "tr",
            "x-client-bundle-id": "com.deepseek.chat",
            "x-client-timezone-offset": "10800",
            "x-device-model": "SM-S931B",
            "x-rangers-id": CONFIG.rangers_id,
            "x-device-id": CONFIG.device_id,
            "authorization": f"Bearer {self.token}",
        }

    def _load_token(self) -> str:
        tok = CONFIG.get_token()
        if not tok:
            raise DeepSeekError("Token bulunamadı.")
        return tok

    def _pow_challenge(self, target: str = "/api/v0/chat/completion") -> dict:
        try:
            r = httpx.post(
                f"{CONFIG.api_base}/chat/create_pow_challenge",
                headers=self.headers,
                json={"target_path": target},
                timeout=30,
            )
            r.raise_for_status()
        except httpx.RequestError as e:
            raise DeepSeekError(f"PoW challenge ağ hatası: {e}") from e
        except httpx.HTTPStatusError as e:
            raise DeepSeekError(
                f"PoW challenge HTTP hatası: {e.response.status_code}"
            ) from e
        data = r.json()
        if "challenge" not in json.dumps(data):
            raise DeepSeekError(f"PoW yanıtı geçersiz: {data}")
        return data["data"]["biz_data"]["challenge"]

    def _solve_wasm(self, ch: dict) -> str:
        """Android dışı ortam (GitHub Actions vb.): deepseek-pow (wasmtime) ile çöz."""
        try:
            from deepseek_pow import Challenge
            from deepseek_pow.solvers import DeepSeekHashV1Solver
        except ImportError:
            raise DeepSeekError("pow_native çalışmıyor ve deepseek-pow kurulu değil: pip install deepseek-pow")
        sol = DeepSeekHashV1Solver().solve(Challenge(
            algorithm=ch["algorithm"], challenge=ch["challenge"], salt=ch["salt"],
            difficulty=ch["difficulty"], expire_at=ch["expire_at"]))
        return str(int(sol.answer))

    def _solve_pow(self, ch: dict) -> str:
        base = f"{ch['salt']}_{ch['expire_at']}_"
        nonce = ""
        if CONFIG.pow_native.exists():
            try:
                result = subprocess.run(
                    [str(CONFIG.pow_native), str(CONFIG.so_path), base,
                     ch["challenge"], str(ch["difficulty"])],
                    capture_output=True, text=True, timeout=60,
                )
                nonce = result.stdout.strip()
            except subprocess.TimeoutExpired:
                raise DeepSeekError("PoW zaman aşımı")
            except OSError:
                nonce = ""  # farklı mimari (x86 vb.) → WASM yedeği
        if not nonce:
            nonce = self._solve_wasm(ch)
        try:
            answer = int(nonce)
        except (ValueError, TypeError):
            raise DeepSeekError(
                f"PoW geçersiz nonce (sayı değil): {nonce[:100]!r}"
            )
        payload = {
            "algorithm": ch["algorithm"],
            "challenge": ch["challenge"],
            "salt": ch["salt"],
            "answer": answer,
            "signature": ch["signature"],
            "target_path": ch["target_path"],
        }
        return base64.b64encode(
            json.dumps(payload, separators=(",", ":")).encode()
        ).decode()

    def create_session(self) -> str:
        try:
            r = httpx.post(
                f"{CONFIG.api_base}/chat_session/create",
                headers=self.headers, json={}, timeout=30,
            )
            r.raise_for_status()
        except httpx.RequestError as e:
            raise DeepSeekError(f"Oturum oluşturma ağ hatası: {e}") from e
        except httpx.HTTPStatusError as e:
            raise DeepSeekError(
                f"Oturum oluşturma HTTP hatası: {e.response.status_code}"
            ) from e
        data = r.json()
        # API bazen 200 + code=40003 (INVALID_TOKEN) veya data=null döner
        if not isinstance(data, dict):
            raise DeepSeekError(f"Oturum oluşturma beklenmeyen yanıt: {data!r}")
        code = data.get("code")
        if code not in (None, 0, 200):
            msg = data.get("msg") or data.get("message") or str(code)
            if code == 40003 or "INVALID_TOKEN" in str(msg).upper():
                raise DeepSeekError(
                    "DeepSeek token geçersiz veya süresi dolmuş (INVALID_TOKEN). "
                    "state/token dosyasını güncelleyin."
                )
            raise DeepSeekError(f"Oturum oluşturma hatası: {msg} (code={code})")
        biz = (data.get("data") or {}).get("biz_data") or {}
        sess = (biz.get("chat_session") or {}).get("id")
        if not sess:
            raise DeepSeekError(
                f"Oturum id alınamadı (data={data.get('data')!r})"
            )
        self.session_id = sess
        try:
            self.session_file.write_text(self.session_id)
            print(f"  ✅ Yeni oturum kaydedildi: {self.session_id[:8]}...")
        except Exception:
            pass
        return self.session_id

    def get_last_message_id(self) -> int:
        if not self.session_id:
            return 0
        try:
            r = httpx.get(
                f"{CONFIG.api_base}/chat/history_messages",
                headers=self.headers,
                params={"chat_session_id": self.session_id},
                timeout=10,
            )
            if r.status_code in (401, 403, 404):
                print(f"  ⚠ Oturum geçersiz, yenisi açılıyor...")
                self.create_session()
                return 0
                
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, dict):
                return 0
            _bd = (data.get("data") or {}).get("biz_data")
            if not _bd:
                print("  ⚠ Oturum geçersiz, yenisi açılıyor..."); self.create_session(); return 0
            msgs = _bd.get("chat_messages") or []
            user_msgs = [m for m in msgs if m.get("role") == "user"]
            return user_msgs[-1]["message_id"] if user_msgs else 0
        except Exception as e:
            log.warning("history_messages alinamadi: %s", e)
            return 0

    def _parse_sse_line(self, line: str) -> Optional[dict]:
        if not line.startswith("data: "):
            return None
        try:
            return json.loads(line[6:])
        except json.JSONDecodeError:
            return None

    def _extract_text(self, d: dict) -> Optional[str]:
        # Gelen JSON'dan metni çıkar
        text = None
        
        # 1. Standart append formatı
        if d.get("o") == "APPEND" and isinstance(d.get("v"), str):
            text = d.get("v")
        # 2. Doğrudan v string ise
        elif isinstance(d.get("v"), str):
            text = d.get("v")
        # 3. v dict ve fragments içeriyorsa
        elif isinstance(d.get("v"), dict):
            for frag in d.get("v").get("response", {}).get("fragments", []):
                c = frag.get("content", "")
                if c:
                    text = c
                    break
        # 4. Doğrudan content alanı varsa
        elif isinstance(d.get("content"), str) and d.get("type") != "error":
            text = d.get("content")
            
        if text:
            # Sadece bitiş etiketlerini temizle, boşluklara dokunma!
            text = text.replace("FINISHED", "").replace("[END]", "")
            return text
        return None


    def _is_error(self, d: dict) -> Optional[str]:
        if d.get("type") == "error":
            return d.get("content", "bilinmeyen hata")
        if d.get("finish_reason") in ("rate_limit_reached", "content_filter"):
            return f"{d.get('finish_reason')}: {d.get('content', '')}"
        return None

    def _is_rate_limit(self, d: dict) -> bool:
        return (
            d.get("finish_reason") == "rate_limit_reached"
            or "rate_limit" in str(d.get("finish_reason", ""))
            or "çok sık" in str(d.get("content", ""))
        )

    def complete(self, prompt: str, system_prompt: str = "",
                 parent_id: Optional[int] = None,
                 task_type: str = "chat") -> Iterator[str]:
        """Sarmalayici: damitma verisi (tools.distill) kaydeder; hata ajani ASLA bozmaz."""
        eff_system = with_command_rule(system_prompt, task_type)
        parts, ok, t0, err = [], False, time.time(), ""
        try:                                # token olcumu (state/meter.jsonl); hata ajani bozmaz
            from tools.meter import get_meter
            _m = get_meter()
            _h = _m.start(task_type, len(prompt or "") + len(eff_system or ""))
            self._meter_h = _h
        except Exception:
            _m = _h = None
        try:
            for chunk in self._complete_raw(prompt, eff_system, parent_id, task_type):
                parts.append(chunk)
                if _m is not None:
                    _m.add_out(_h, len(chunk))
                yield chunk
            ok = True
        except BaseException as e:      # hata nedenini kaydet (kota mı, ağ mı?) sonra aynen fırlat
            err = f"{type(e).__name__}: {str(e)[:150]}"
            raise
        finally:
            if _m is not None:
                try:
                    _m.finish(_h)
                except Exception:
                    pass
            try:
                from tools.distill import get_store
                get_store().record_call(task_type, eff_system, prompt, "".join(parts),
                                        time.time() - t0, ok, err=err)
            except Exception:
                pass

    def _refresh_session_if_invalid(self) -> None:
        """Oturum gecerli mi kontrol et; 401/403/404 ise yenisini ac. Ag hatasi sessizce yutulur."""
        try:
            r = httpx.get(
                f"{CONFIG.api_base}/chat/history_messages",
                headers=self.headers,
                params={"chat_session_id": self.session_id},
                timeout=5,
            )
            if r.status_code in (401, 403, 404):
                print(f"  ⚠ Oturum geçersiz ({r.status_code}), yeni oturum açılıyor...")
                self.create_session()
        except Exception:
            pass

    @staticmethod
    def _should_skip_sse_event(d: dict) -> bool:
        """Ic monolog (thinking) turlerini sizdirma: tum task_type'lar icin filtrelenir."""
        return (d.get("type") == "thinking" or d.get("p") == "thinking_content"
                or d.get("o") == "THINKING")

    @staticmethod
    def _sse_fragments(d: dict):
        """Tek bir SSE olayindan sirayla yayinlanacak metin parcalarini uret."""
        v = d.get("v", "")
        if "p" in d and d.get("o") == "APPEND" and isinstance(v, str):
            if v:
                yield v
            return
        if "p" in d:
            return
        if isinstance(v, str):
            if v:
                yield v
        elif isinstance(v, dict):
            for frag in v.get("response", {}).get("fragments", []):
                c = frag.get("content", "")
                if c:
                    yield c

    def _stream_once(self, body: dict):
        """Tek bir SSE istegi/stream turu. Metin parcalarini yield eder; sonda got_text dondurur."""
        ch = self._pow_challenge()
        pow_resp = self._solve_pow(ch)
        headers = {**self.headers, "x-ds-pow-response": pow_resp}
        got_text = False
        with httpx.stream(
            "POST", f"{CONFIG.api_base}/chat/completion",
            headers=headers, json=body,
            timeout=httpx.Timeout(120, connect=30),
        ) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if not line.startswith("data: "):
                    continue
                try:
                    d = json.loads(line[6:])
                except json.JSONDecodeError:
                    continue
                try:                        # akista gercek usage alani varsa kaydet
                    from tools.meter import get_meter
                    get_meter().note_usage(getattr(self, "_meter_h", None), d)
                except Exception:
                    pass

                if d.get("type") == "error" or d.get("finish_reason") == "rate_limit_reached":
                    m = str(d.get("content") or d)
                    print(f"  ⛔ DeepSeek: {m}")
                    raise QuotaExceeded(m)
                if self._should_skip_sse_event(d):
                    continue
                for frag in self._sse_fragments(d):
                    got_text = True
                    yield frag
        return got_text

    def _recover_from_network_error(self, e, attempt: int, max_retries: int) -> bool:
        """ConnectError/NetworkError/OSError sonrasi online bekle. Donus: devam et (True) / dur (False)."""
        log.warning(f"Ağ hatası {attempt}/{max_retries}: {e}")
        try:
            from tools import net as _net
            if _net.looks_like_net_error(e) or not _net.is_online():
                if not _net.is_online():
                    log.warning("internet koptu — bağlantı bekleniyor (boşa LLM çağrısı yok)")
                    if not _net.wait_online(max_wait=120):
                        return attempt < max_retries
                if attempt < max_retries:
                    time.sleep(1)
                return True
            return False
        except Exception:
            if attempt < max_retries:
                time.sleep(2 ** (attempt - 1))
                return True
            return False

    def _complete_raw(self, prompt: str, system_prompt: str = "",
                      parent_id: Optional[int] = None,
                      task_type: str = "chat") -> Iterator[str]:
        system_prompt = with_command_rule(system_prompt, task_type)
        if not self.session_id:
            self.create_session()
        self._refresh_session_if_invalid()

        pid = parent_id if parent_id is not None else self.get_last_message_id()
        body = {
            "chat_session_id": self.session_id,
            "prompt": prompt,
            "ref_file_ids": [],
            "thinking_enabled": False,  # ic monolog sizmasin: tum task_type'lar icin kapali
            "search_enabled": CONFIG.search,
            "audio_id": None,
            "preempt": False,
            "model_type": None,
            "action": None,
        }
        if pid:
            body["parent_message_id"] = int(pid)
        if system_prompt:
            body["system_prompt"] = system_prompt

        last_err = None
        for attempt in range(1, CONFIG.max_retries + 1):
            try:
                got_text = yield from self._stream_once(body)
                if not got_text:
                    log.warning(f"API boş döndü (Deneme {attempt}/{CONFIG.max_retries}). Bekleniyor...")
                    if attempt < CONFIG.max_retries:
                        time.sleep(3)
                        continue
                return

            except RateLimitError as e:
                last_err = e
                wait = 60 * attempt
                log.warning(f"Rate limit, {wait}s bekle ({attempt}/{CONFIG.max_retries})")
                time.sleep(wait)

            except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
                last_err = e
                log.warning(f"Completion {attempt}/{CONFIG.max_retries}: {e}")
                if attempt < CONFIG.max_retries:
                    time.sleep(2 ** (attempt - 1))

            except (httpx.ConnectError, httpx.NetworkError, OSError) as e:
                last_err = e
                if self._recover_from_network_error(e, attempt, CONFIG.max_retries):
                    continue
                break

        raise DeepSeekError(f"Completion başarısız: {last_err}")



def _make_client_base(provider: str = None):
    """CONFIG.provider'a göre LLM istemcisi döndür (DeepSeek veya Claude Code).

    provider: "deepseek" | "claude" | "openai" | "local" | "auto" (None -> CONFIG.provider).
      auto: `claude` CLI kuruluysa Claude Code, değilse DeepSeek.
      local: LocalClient; ayakta değilse LocalModelError (DeepSeek yedek YOK).
    Claude/openai hata verirse DeepSeek yedek; local yedeklemez.
    """
    import shutil
    prov = (provider or getattr(CONFIG, "provider", "auto") or "auto").lower()
    if prov == "auto":
        prov = "claude" if shutil.which("claude") else "deepseek"
    if prov == "local":
        # DeepSeek yok: llama-server / Ollama (LocalClient). Fallback yok — bilinçli offline.
        from agent.local_client import LocalClient, LocalModelError
        lc = LocalClient()
        if not lc.healthy():
            raise LocalModelError(
                "LOS_PROVIDER=local ama yerel model ayakta değil "
                "(LOS_LOCAL_URL, scripts/local_model.sh start)."
            )
        return lc
    if prov in ("openai", "openai-compat"):
        from agent.openai_client import OpenAIClient, OpenAICompatError
        try:
            return OpenAIClient()
        except OpenAICompatError as e:
            print(f"  ⚠ OpenAI-uyumlu sağlayıcı kullanılamadı ({e}); DeepSeek'e düşülüyor.")
            return DeepSeekClient()
    if prov in ("github", "github-models"):
        # GitHub Models (ücretsiz): GH token (GITHUB_TOKEN/GH_TOKEN/state/gh_token) ile OpenAI-uyumlu uç.
        import os as _os
        from agent import livesync
        tok = (_os.getenv("GITHUB_TOKEN") or _os.getenv("GH_TOKEN") or livesync.token() or "").strip()
        if not tok:
            print("  ⚠ provider=github ama GH token yok (GH_TOKEN / state/gh_token); DeepSeek'e düşülüyor.")
            return DeepSeekClient()
        from agent.openai_client import OpenAIClient, OpenAICompatError
        keys = {"LOS_OPENAI_BASE_URL": getattr(CONFIG, "github_base_url", "https://models.github.ai/inference"),
                "LOS_OPENAI_MODEL": getattr(CONFIG, "github_model", "openai/gpt-4o-mini"),
                "LOS_OPENAI_API_KEY": tok, "LOS_OPENAI_API_KEY_HEADER": "Authorization"}
        old = {k: _os.environ.get(k) for k in keys}
        try:
            _os.environ.update(keys)
            return OpenAIClient()
        except OpenAICompatError as e:
            print(f"  ⚠ GitHub Models kullanılamadı ({e}); DeepSeek'e düşülüyor.")
            return DeepSeekClient()
        finally:
            for k, v in old.items():
                _os.environ.pop(k, None) if v is None else _os.environ.__setitem__(k, v)
    if prov == "claude":
        from agent.claude_client import ClaudeCodeClient, ClaudeCodeError
        try:
            return ClaudeCodeClient()
        except ClaudeCodeError as e:
            print(f"  ⚠ Claude Code kullanılamadı ({e}); DeepSeek'e düşülüyor.")
            return DeepSeekClient()
    return DeepSeekClient()


def _fallback_factory():
    """Yedek: LOS_FALLBACK_BASE_URL/MODEL/API_KEY/API_KEY_HEADER (OpenAI-uyumlu, orn. EVREN).
    Yoksa None. OpenAIClient env'den okudugu icin LOS_OPENAI_* gecici degistirilir."""
    import os
    base = os.environ.get("LOS_FALLBACK_BASE_URL", "").strip()
    model = os.environ.get("LOS_FALLBACK_MODEL", "").strip()
    if not base or not model:
        return None

    def build():
        from agent.openai_client import OpenAIClient
        keys = {"LOS_OPENAI_BASE_URL": base, "LOS_OPENAI_MODEL": model,
                "LOS_OPENAI_API_KEY": os.environ.get("LOS_FALLBACK_API_KEY", ""),
                "LOS_OPENAI_API_KEY_HEADER":
                    os.environ.get("LOS_FALLBACK_API_KEY_HEADER", "Authorization")}
        old = {k: os.environ.get(k) for k in keys}
        try:
            os.environ.update(keys)
            return OpenAIClient()
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
    return build


def _claude_tier():
    """Claude Code CLI yedegi: `claude` kuruluysa (abonelik girisli) fabrika, yoksa None.
    LOS_FALLBACK_CLAUDE=0 kapatir."""
    import os
    import shutil
    if os.environ.get("LOS_FALLBACK_CLAUDE", "1") == "0" or not shutil.which("claude"):
        return None

    def build():
        from agent.claude_client import ClaudeCodeClient
        return ClaudeCodeClient()
    return build


def _bridge_tier():
    """Sohbetteki Claude'a git koprusu (agent/claude_bridge.py). Claude bagli degilse anında hata verir.
    LOS_FALLBACK_BRIDGE=0 kapatir."""
    import os
    if os.environ.get("LOS_FALLBACK_BRIDGE", "1") == "0":
        return None

    def build():
        from agent.claude_bridge import ClaudeBridgeClient
        return ClaudeBridgeClient()
    return build


def make_client(provider: str = None):
    """_make_client_base + istege bagli yedek zinciri: Claude koprusu -> Claude CLI -> EVREN (LOS_FALLBACK_*).
    Zincir bossa ya da local ise tum davranis eskisiyle ayni."""
    import os
    client = _make_client_base(provider)
    prov = (provider or getattr(CONFIG, "provider", "auto") or "auto").lower()
    if prov == "auto":      # _make_client_base ile ayni cozum: claude CLI varsa ana saglayici zaten Claude
        import shutil
        prov = "claude" if shutil.which("claude") else "deepseek"
    if prov == "local":
        return client
    tiers = []
    bt = _bridge_tier()
    if bt:
        tiers.append(("claude-kopru", bt))
    if prov != "claude":
        ct = _claude_tier()
        if ct:
            tiers.append(("claude", ct))
    ev = _fallback_factory()
    if ev:
        tiers.append(("evren", ev))
    if not tiers:
        return client
    from agent.failover import FailoverClient
    return FailoverClient(
        client, tiers,
        threshold=int(os.environ.get("LOS_FAILOVER_THRESHOLD", "3")),
        cooldown=float(os.environ.get("LOS_FAILOVER_COOLDOWN", "300")))
