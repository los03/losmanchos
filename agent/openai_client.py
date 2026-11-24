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
                             #     http://localhost:11434/v1   (Ollama, yerel)
  LOS_OPENAI_MODEL=...       # ör: gpt-4o-mini | deepseek-chat | llama3 | gemini-1.5-flash
  LOS_OPENAI_API_KEY=...     # yerel modelde gerekmeyebilir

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
        self.session_id = "openai-compat"
        print(f"  ℹ  LLM sağlayıcı: OpenAI-uyumlu ({self.model} @ {self.base_url})")

    # — DeepSeekClient uyumluluk yüzeyi —
    def create_session(self) -> str:
        return self.session_id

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

        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        body = {"model": self.model, "messages": messages, "stream": True}

        got = False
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
                        yield delta
        except OpenAICompatError:
            raise
        except httpx.HTTPError as e:
            raise OpenAICompatError(f"bağlantı hatası: {e}")
        if not got:
            raise OpenAICompatError("boş yanıt (model/anahtar/base_url'i kontrol et)")
