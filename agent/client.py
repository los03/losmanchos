import json
import base64
import subprocess
import logging
import time
from typing import Iterator, Optional

import httpx

from config import CONFIG

log = logging.getLogger("los.client")


class DeepSeekError(Exception):
    pass


class RateLimitError(DeepSeekError):
    pass


class DeepSeekClient:
    def __init__(self):
        self.token = self._load_token()
        self.session_id: Optional[str] = None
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
        r = httpx.post(
            f"{CONFIG.api_base}/chat/create_pow_challenge",
            headers=self.headers,
            json={"target_path": target},
            timeout=30,
        )
        r.raise_for_status()
        data = r.json()
        if "challenge" not in json.dumps(data):
            raise DeepSeekError(f"PoW yanıtı geçersiz: {data}")
        return data["data"]["biz_data"]["challenge"]

    def _solve_pow(self, ch: dict) -> str:
        if not CONFIG.pow_native.exists():
            raise DeepSeekError(f"pow_native bulunamadı: {CONFIG.pow_native}")
        base = f"{ch['salt']}_{ch['expire_at']}_"
        try:
            result = subprocess.run(
                [str(CONFIG.pow_native), str(CONFIG.so_path), base,
                 ch["challenge"], str(ch["difficulty"])],
                capture_output=True, text=True, timeout=60,
            )
        except subprocess.TimeoutExpired:
            raise DeepSeekError("PoW zaman aşımı")
        nonce = result.stdout.strip()
        if not nonce:
            raise DeepSeekError(f"PoW boş nonce: {result.stderr[:200]}")
        payload = {
            "algorithm": ch["algorithm"],
            "challenge": ch["challenge"],
            "salt": ch["salt"],
            "answer": int(nonce),
            "signature": ch["signature"],
            "target_path": ch["target_path"],
        }
        return base64.b64encode(
            json.dumps(payload, separators=(",", ":")).encode()
        ).decode()

    def _safe_extract_session(self, r: httpx.Response) -> Optional[str]:
        """API yanıtından session ID çıkar, hata varsa None döner."""
        try:
            data = r.json()
        except Exception as e:
            log.error(f"JSON parse hatası: {e}, text: {r.text[:200]}")
            return None

        if not isinstance(data, dict):
            log.error(f"Beklenmeyen yanıt: {data}")
            return None

        # Normal yol
        try:
            return data["data"]["biz_data"]["chat_session"]["id"]
        except (KeyError, TypeError):
            pass

        # Hata mesajı var mı?
        code = data.get("code")
        msg = data.get("msg") or data.get("message") or ""
        if code and code != 0:
            log.error(f"API kodu {code}: {msg}")
            if "rate" in str(msg).lower() or "sık" in str(msg) or "频繁" in str(msg):
                raise RateLimitError(f"Rate limit: {msg}")
            raise DeepSeekError(f"API hatası (kod {code}): {msg}")
        if data.get("data") is None:
            log.error(f"data null: {data}")
            raise DeepSeekError(f"API boş yanıt: {msg or data}")
        return None

    def create_session(self, retries: int = 3) -> str:
        last_err = None
        for attempt in range(1, retries + 1):
            try:
                r = httpx.post(
                    f"{CONFIG.api_base}/chat_session/create",
                    headers=self.headers, json={}, timeout=30,
                )

                if r.status_code == 429:
                    raise RateLimitError("HTTP 429 — rate limit")
                if r.status_code == 401:
                    # Token yenilemeyi dene
                    log.warning("401 — token yenileniyor...")
                    new_tok = CONFIG.get_token()
                    if new_tok and new_tok != self.token:
                        self.token = new_tok
                        self.headers["authorization"] = f"Bearer {new_tok}"
                        log.info("Token yenilendi, tekrar deneniyor")
                        continue
                    raise DeepSeekError("HTTP 401 — token geçersiz, /sdcard/Download/deepseek_token.txt güncelle")
                if r.status_code >= 500:
                    raise DeepSeekError(f"HTTP {r.status_code} — sunucu hatası")

                r.raise_for_status()
                sid = self._safe_extract_session(r)
                if not sid:
                    raise DeepSeekError(f"Session ID çıkarılamadı: {r.text[:300]}")
                self.session_id = sid
                return sid
            except RateLimitError as e:
                last_err = e
                wait = 60 * attempt
                log.warning(f"Rate limit, {wait}s bekle ({attempt}/{retries})")
                time.sleep(wait)
            except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
                last_err = e
                log.warning(f"Session deneme {attempt}/{retries}: {e}")
                if attempt < retries:
                    time.sleep(5 * attempt)

        raise DeepSeekError(f"Session açılamadı: {last_err}")

    def get_last_message_id(self) -> int:
        if not self.session_id:
            return 0
        try:
            r = httpx.get(
                f"{CONFIG.api_base}/chat/history_messages",
                headers=self.headers,
                params={"chat_session_id": self.session_id},
                timeout=30,
            )
            r.raise_for_status()
            data = r.json()
            if not isinstance(data, dict):
                return 0
            msgs = (data.get("data") or {}).get("biz_data", {}).get("chat_messages", []) or []
            user_msgs = [m for m in msgs if m.get("role") == "user"]
            return user_msgs[-1]["message_id"] if user_msgs else 0
        except Exception as e:
            log.warning(f"history_messages: {e}")
            return 0

    def _parse_sse_line(self, line: str) -> Optional[dict]:
        if not line.startswith("data: "):
            return None
        try:
            return json.loads(line[6:])
        except json.JSONDecodeError:
            return None

    def _extract_text(self, d: dict) -> Optional[str]:
        # Yeni format: APPEND
        if d.get("o") == "APPEND":
            v = d.get("v")
            if isinstance(v, str) and v:
                return v

        # v string
        v = d.get("v")
        if isinstance(v, str) and v:
            return v

        # v dict → fragments
        if isinstance(v, dict):
            for frag in v.get("response", {}).get("fragments", []):
                c = frag.get("content", "")
                if c:
                    return c

        # hint/text format
        if d.get("type") in ("text", "content", None):
            c = d.get("content")
            if isinstance(c, str) and c and d.get("type") != "error":
                return c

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
        from agent.router import pick_model
        model = pick_model(task_type)
        if not self.session_id:
            self.create_session()

        pid = parent_id if parent_id is not None else self.get_last_message_id()

        body = {
            "chat_session_id": self.session_id,
            "prompt": prompt,
            "ref_file_ids": [],
            "thinking_enabled": CONFIG.thinking,
            "search_enabled": CONFIG.search,
            "audio_id": None,
            "preempt": False,
            "model_type": model,
            "action": None,
        }
        if pid:
            body["parent_message_id"] = int(pid)
        if system_prompt:
            body["system_prompt"] = system_prompt

        last_err = None
        for attempt in range(1, CONFIG.max_retries + 1):
            try:
                ch = self._pow_challenge()
                pow_resp = self._solve_pow(ch)
                headers = {**self.headers, "x-ds-pow-response": pow_resp}

                got_text = False

                with httpx.stream(
                    "POST",
                    f"{CONFIG.api_base}/chat/completion",
                    headers=headers, json=body,
                    timeout=httpx.Timeout(120, connect=30),
                ) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        d = self._parse_sse_line(line)
                        if d is None:
                            continue

                        err = self._is_error(d)
                        if err:
                            if self._is_rate_limit(d):
                                raise RateLimitError(err)
                            log.warning(f"SSE hata: {err}")
                            continue

                        text = self._extract_text(d)
                        if text:
                            got_text = True
                            yield text

                if not got_text:
                    log.warning("Completion boş döndü")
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

        raise DeepSeekError(f"Completion başarısız: {last_err}")
