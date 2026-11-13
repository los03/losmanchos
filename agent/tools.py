import json
import re
from typing import Optional

from tools.registry import get_registry

TOOL_PATTERN = re.compile(r"TOOL:\s*(\w+)\((\{.*?\})\)", re.DOTALL)


def parse_tool_call(text: str) -> Optional[dict]:
    m = TOOL_PATTERN.search(text)
    if not m:
        return None
    name = m.group(1)
    try:
        kwargs = json.loads(m.group(2))
    except json.JSONDecodeError:
        return None
    return {"name": name, "kwargs": kwargs}


def execute_tool(tool_name: str, kwargs: dict) -> str:
    reg = get_registry()
    return reg.call(tool_name, **kwargs)


def list_tools_prompt() -> str:
    reg = get_registry()
    tools = reg.list_tools()
    if not tools:
        return "(henüz araç yok)"
    lines = []
    for t in tools[:20]:
        lines.append(f"- {t['name']}: {t['doc'][:100]}")
    return "\n".join(lines)
