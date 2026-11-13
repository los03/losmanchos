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
    raw_args = m.group(2).strip()
    
    try:
        # Bazen LLM JSON'u tırnak içine alır veya bozuk yazar
        if raw_args.startswith("'") and raw_args.endswith("'"):
            raw_args = raw_args[1:-1]
        kwargs = json.loads(raw_args)
        return {"name": name, "kwargs": kwargs}
    except Exception:
        # Hatalı JSON gelirse, regex ile kurtarmaya çalış (query: "kelime")
        import re
        qm = re.search(r'"query"\s*:\s*"([^"]+)"', raw_args)
        if qm and name == "web_search":
            return {"name": name, "kwargs": {"query": qm.group(1)}}
        return None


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
