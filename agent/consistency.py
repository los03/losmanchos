"""Self-consistency — 3 yaklaşım, en tutarlısı."""

import logging
import re
from typing import List

from agent.client import DeepSeekClient

log = logging.getLogger("los.consistency")


MULTI_PROMPT = """Görevi 3 farklı yaklaşımla çöz. Her yaklaşımı bash bloğu ile yaz.

Görev: {task}

Format:
## Yaklaşım 1
[bash bloğu]

## Yaklaşım 2
[bash bloğu]

## Yaklaşım 3
[bash bloğu]"""


def generate_alternatives(client: DeepSeekClient, task: str) -> List[str]:
    """3 farklı komut alternatifi üret."""
    try:
        chunks = []
        for chunk in client.complete(MULTI_PROMPT.format(task=task), task_type="reasoner"):
            chunks.append(chunk)
        text = "".join(chunks)

        alternatives = []
        for m in re.finditer(r"```(?:bash)?\s*\n(.*?)```", text, re.DOTALL):
            cmd = m.group(1).strip()
            if cmd:
                alternatives.append(cmd)
        return alternatives[:3]
    except Exception as e:
        log.warning(f"Consistency hatası: {e}")
        return []


def pick_safest(alternatives: List[str]) -> str:
    """En güvenli komutu seç (en kısa, en az riskli)."""
    if not alternatives:
        return ""
    if len(alternatives) == 1:
        return alternatives[0]

    risk_words = ["rm", "mv", "dd", "mkfs", "chmod", "chown"]
    scored = []
    for a in alternatives:
        score = len(a)
        for w in risk_words:
            if w in a:
                score += 1000
        scored.append((score, a))
    scored.sort(key=lambda x: x[0])
    return scored[0][1]
