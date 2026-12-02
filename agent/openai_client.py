# -*- coding: utf-8 -*-
"""OpenAI-UYUMLU LLM istemcisi — herhangi bir LLM'de çalıştırmak için.

Çoğu LLM aynı '/chat/completions' API'sini konuşur: OpenAI (GPT), DeepSeek API,
OpenRouter, Together/Groq, Google Gemini'nin OpenAI-uyumlu ucu, ve YEREL modeller
(Ollama, LM Studio, llama.cpp). Bu istemci hepsine tek arayüzle bağlanır.

Kullanım (ortam değişkenleriyle, repoya anahtar yazılmaz):
  LOS_PROVIDER=openai
  LOS_OPENAI_BASE_URL=...    # ör: https://api.openai.com/v1
                             #     https://api.deepseek.com/v1
                             #     https://openrouter.ai/api/v1
                             #     https://evren-llmapi.ssyz.org.tr/v1   (SAYZEK/EVREN platformu)
                             #     http://localhost:11434/v1   (Ollama, yerel)
  LOS_OPENAI_MODEL=...       # ör: gpt-4o-mini | deepseek-chat | llama3 | gemini-1.5-flash | auto (EVREN)
  LOS_OPENAI_API_KEY=...     # yerel modelde gerekmeyebilir
  LOS_OPENAI_API_KEY_HEADER=... # varsayılan "Authorization" (Bearer <key>); EVREN gibi sağlayıcılar
                             # için "X-API-Key" (prefiksiz, header değeri doğrudan anahtar)

DeepSeekClient/ClaudeCodeClient ile AYNI arayüz: complete() parça parça metin verir.
Yalnız httpx (zaten bağımlılık) + stdlib. Araçlar KAPALI: sadece metin üretir,
komutu ajanın kendi executor'ı çalıştırır.
"""
import json
import logging
import os
from typing import Iterator, Optional

import httpx

from config import CONFIG
from agent.client import DeepSeekError

log = logging.getLogger("los.openai")

# Claude/DeepSeek ile aynı: command modunda yalnız bash blogu iste.
CMD_RULE = (
    "SEN KOMUT URETICISISIN. Cevabin SADECE ```bash ... ``` blogu olsun.\n"
    "Aciklama/plan/soru YOK. Istek bitince veya yapilacak sey yoksa sadece DONE yaz.\n"
)


class OpenAICompatError(DeepSeekError):
    """loop.py DeepSeekError yakaladığı için ondan türer (uyumluluk)."""


class OpenAIClient:
    def __init__(self):
        self.base_url = (os.getenv("LOS_OPENAI_BASE_URL")
                         or getattr(CONFIG, "openai_base_url", "") or "").rstrip("/")
        self.api_key = (os.getenv("LOS_OPENAI_API_KEY")
                        or getattr(CONFIG, "openai_api_key", "") or "")
        self.model = (os.getenv("LOS_OPENAI_MODEL")
                      or getattr(CONFIG, "openai_model", "") or "")
        if not self.base_url:
            raise OpenAICompatError(
                "LOS_OPENAI_BASE_URL gerekli (ör. https://api.openai.com/v1 veya "
                "http://localhost:11434/v1).")
        if not self.model:
            raise OpenAICompatError(
                "LOS_OPENAI_MODEL gerekli (ör. gpt-4o-mini, deepseek-chat, llama3).")
        self.timeout = int(getattr(CONFIG, "openai_timeout", 180))
        self.auth_header = (os.getenv("LOS_OPENAI_API_KEY_HEADER")
                            or getattr(CONFIG, "openai_api_key_header", "") or "Authorization")
        self.session_id = "openai-compat"
        # DeepSeekClient uyumluluğu: /new ve /reset `session_file`'a dokunur.
        self.session_file = CONFIG.state_dir / "openai_session.txt"
        # Sağlayıcı sunucu tarafında geçmiş tutmaz (stateless): son turları burada tut.
        self._turns = []
        print(f"  ℹ  LLM sağlayıcı: OpenAI-uyumlu ({self.model} @ {self.base_url})")

    def _auth_headers(self) -> dict:
        """Çoğu sağlayıcı 'Authorization: Bearer <key>' bekler; bazıları (ör. EVREN/SAYZEK)
        kendi header'ını prefiksiz ister (ör. 'X-API-Key: <key>')."""
        if not self.api_key:
            return {}
        if self.auth_header.lower() == "authorization":
            return {"Authorization": f"Bearer {self.api_key}"}
        return {self.auth_header: self.api_key}

    def list_models(self) -> list:
        """GET {base_url}/models — bağlantı/anahtar/model-erişim doğrulaması için.
        Dönüş: model id listesi (OpenAI uyumlu {'data': [{'id': ...}, ...]} şeması)."""
        headers = {"Accept": "application/json", **self._auth_headers()}
        try:
            r = httpx.get(f"{self.base_url}/models", headers=headers, timeout=self.timeout)
        except httpx.HTTPError as e:
            raise OpenAICompatError(f"bağlantı hatası (/models): {e}")
        if r.status_code != 200:
            raise OpenAICompatError(f"HTTP {r.status_code} (/models): {r.text[:300]}")
        try:
            data = r.json()
        except json.JSONDecodeError:
            raise OpenAICompatError(f"/models JSON değil: {r.text[:200]}")
        items = data.get("data") if isinstance(data, dict) else data
        return [m.get("id") for m in (items or []) if isinstance(m, dict) and m.get("id")]

    # — DeepSeekClient uyumluluk yüzeyi —
    def create_session(self) -> str:
        # /new, /reset ve compaction `session_id = None` yapıp tekrar çağırır:
        # id'yi geri ver ve yerel geçmişi temizle (temiz oturum).
        self.session_id = "openai-compat"
        self._turns = []
        return self.session_id

    def history_text(self, limit: int = 10) -> str:
        """DeepSeek'in /chat/history_messages karşılığı: son `limit` mesajı prompt formatında ver."""
        out = []
        for role, content in self._turns[-limit:]:
            if not content:
                continue
            cs = content.strip()
            if cs.startswith("{") and ('"kind"' in cs or '"finding"' in cs):
                continue  # MethodRunner JSON prompt'ları geçmişe girmesin
            lim = 2000 if "```" in content else 300
            out.append(f"{role}: {content[:lim]}")
        return "\n".join(out)

    def get_last_message_id(self) -> int:
        return 0

    def complete(self, prompt: str, system_prompt: str = "",
                 parent_id: Optional[int] = None,
                 task_type: str = "chat") -> Iterator[str]:
        if task_type == "command":
            system_prompt = (system_prompt + "\n\n" + CMD_RULE) if system_prompt else CMD_RULE

        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})

        headers = {"Content-Type": "application/json", **self._auth_headers()}
        body = {"model": self.model, "messages": messages, "stream": True}

        got = False
        reply = []
        try:
            with httpx.stream("POST", f"{self.base_url}/chat/completions",
                              headers=headers, json=body, timeout=self.timeout) as r:
                if r.status_code != 200:
                    detail = r.read().decode("utf-8", errors="replace")[:300]
                    raise OpenAICompatError(f"HTTP {r.status_code}: {detail}")
                for line in r.iter_lines():
                    if not line:
                        continue
                    # SSE: "data: {...}" (bazı sunucularda boşluksuz)
                    s = line[5:].strip() if line.startswith("data:") else line.strip()
                    if not s or s == "[DONE]":
                        if s == "[DONE]":
                            break
                        continue
                    try:
                        d = json.loads(s)
                    except json.JSONDecodeError:
                        continue
                    try:
                        delta = (d["choices"][0].get("delta") or {}).get("content")
                    except (KeyError, IndexError, TypeError):
                        delta = None
                    if delta:
                        got = True
                        reply.append(delta)
                        yield delta
        except OpenAICompatError:
            raise
        except httpx.HTTPError as e:
            raise OpenAICompatError(f"bağlantı hatası: {e}")
        if not got:
            raise OpenAICompatError("boş yanıt (model/anahtar/base_url'i kontrol et)")
        self._turns.append(("Kullanıcı", prompt[:2000]))
        self._turns.append(("Asistan", "".join(reply)[:2000]))
        del self._turns[:-40]
