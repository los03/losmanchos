"""Yerel model istemcisi: OpenAI uyumlu /v1/chat/completions (llama.cpp `llama-server`, Ollama, vLLM).

Amac: kendi (ince ayarli) modeli DeepSeek'in yerine koyabilmek. Arayuz DeepSeekClient.complete ile AYNI:
complete(prompt, system_prompt, parent_id, task_type) -> parca parca str.

Ayar (ortam degiskeni): LOS_LOCAL_URL (varsayilan http://127.0.0.1:8080), LOS_LOCAL_MODEL (varsayilan
'local'), LOS_LOCAL_TIMEOUT (sn, varsayilan 120), LOS_LOCAL_MAX_TOKENS (varsayilan 1024).

NOT: Yerel cagrilar tools.distill'e KAYDEDILMEZ. Kendi ciktisi egitim verisi olursa model kendini taklit
eder (kalite duser); egitim verisi sadece ogretmenden (DeepSeek) gelir.
"""
import json
import os
import time
from typing import Iterator, Optional

import httpx

from agent import heartbeat
from agent.client import with_command_rule


class LocalModelError(Exception):
    pass


class LocalClient:
    def __init__(self, base_url: Optional[str] = None, model: Optional[str] = None,
                 timeout: Optional[float] = None, max_tokens: Optional[int] = None,
                 transport=None):
        self.base_url = (base_url or os.environ.get("LOS_LOCAL_URL", "http://127.0.0.1:8080")).rstrip("/")
        self.model = model or os.environ.get("LOS_LOCAL_MODEL", "local")
        self.timeout = float(timeout or os.environ.get("LOS_LOCAL_TIMEOUT", "120"))
        self.max_tokens = int(max_tokens or os.environ.get("LOS_LOCAL_MAX_TOKENS", "1024"))
        self.transport = transport           # test icin httpx.MockTransport
        self._meter_call = None
        self.session_id = "local"            # DeepSeekClient uyumu (losmanchos oturum)

    def _body(self, prompt: str, system_prompt: str, task_type: str) -> dict:
        msgs = []
        sysm = with_command_rule(system_prompt, task_type)
        if sysm:
            msgs.append({"role": "system", "content": sysm})
        msgs.append({"role": "user", "content": prompt})
        return {"model": self.model, "messages": msgs, "stream": True,
                "max_tokens": self.max_tokens, "temperature": 0.2}

    def complete(self, prompt: str, system_prompt: str = "", parent_id: Optional[int] = None,
                 task_type: str = "chat") -> Iterator[str]:
        from tools.meter import get_meter
        m = get_meter()
        h = m.start(task_type, len(prompt or "") + len(system_prompt or ""))
        try:
            for chunk in self._stream(prompt, system_prompt, task_type):
                m.add_out(h, len(chunk))
                yield chunk
        finally:
            m.finish(h)

    def _stream(self, prompt: str, system_prompt: str, task_type: str) -> Iterator[str]:
        url = f"{self.base_url}/v1/chat/completions"
        try:
            heartbeat.pulse()
            with httpx.Client(transport=self.transport,
                              timeout=httpx.Timeout(self.timeout, connect=5)) as c:
                with c.stream("POST", url, json=self._body(prompt, system_prompt, task_type)) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        heartbeat.pulse()
                        if not line.startswith("data:"):
                            continue
                        data = line[5:].strip()
                        if data == "[DONE]":
                            return
                        try:
                            d = json.loads(data)
                        except json.JSONDecodeError:
                            continue
                        for ch in d.get("choices") or []:
                            piece = (ch.get("delta") or {}).get("content")
                            if piece:
                                yield piece
        except httpx.HTTPError as e:
            raise LocalModelError(f"yerel model: {type(e).__name__}: {e}") from e

    def create_session(self) -> str:
        """DeepSeekClient uyumu — yerel modelde oturum yok, sabit kimlik."""
        self.session_id = self.session_id or "local"
        return self.session_id

    def healthy(self) -> bool:
        """Sunucu ayakta mi? (router acilista bakar; kapaliysa her sey DeepSeek'e gider)"""
        try:
            with httpx.Client(transport=self.transport, timeout=2) as c:
                return c.get(f"{self.base_url}/v1/models").status_code < 500
        except Exception:
            return False
