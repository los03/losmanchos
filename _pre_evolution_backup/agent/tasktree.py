"""Görev ağacı — büyük görevi alt görevlere böl."""

import json
import logging
from dataclasses import dataclass, field
from typing import List, Optional

from agent.client import DeepSeekClient

log = logging.getLogger("los.tasktree")


TREE_PROMPT = """Büyük görevi alt görevlere böl. JSON formatında yaz:

{{
  "subtasks": [
    {{"id": 1, "title": "alt görev 1", "depends_on": []}},
    {{"id": 2, "title": "alt görev 2", "depends_on": [1]}}
  ]
}}

Kurallar:
- Maksimum 10 alt görev
- Bağımsız görevler paralel çalışabilir (depends_on boş)
- Her alt görev somut ve tek eylem

Görev: {task}"""


@dataclass
class SubTask:
    id: int
    title: str
    depends_on: List[int] = field(default_factory=list)
    status: str = "pending"  # pending, running, done, failed


def decompose(client: DeepSeekClient, task: str) -> List[SubTask]:
    """Görevi alt görevlere böl."""
    try:
        chunks = []
        for chunk in client.complete(TREE_PROMPT.format(task=task), task_type="plan"):
            chunks.append(chunk)
        text = "".join(chunks)

        # JSON çıkar
        import re
        m = re.search(r"\{.*\}", text, re.DOTALL)
        if not m:
            return [SubTask(id=1, title=task)]

        data = json.loads(m.group(0))
        subtasks = []
        for item in data.get("subtasks", [])[:10]:
            subtasks.append(SubTask(
                id=item["id"],
                title=item["title"][:100],
                depends_on=item.get("depends_on", []),
            ))
        return subtasks if subtasks else [SubTask(id=1, title=task)]
    except Exception as e:
        log.warning(f"Tree hatası: {e}")
        return [SubTask(id=1, title=task)]


def next_ready(subtasks: List[SubTask]) -> Optional[SubTask]:
    """Sıradaki çalıştırılabilir görev (bağımlılıkları tamam)."""
    done_ids = {s.id for s in subtasks if s.status == "done"}
    for s in subtasks:
        if s.status != "pending":
            continue
        if all(d in done_ids for d in s.depends_on):
            return s
    return None
