import json
import re
from typing import Optional

from tools.registry import get_registry

TOOL_PATTERN = re.compile(r"TOOL:\s*(\w+)\((\{.*?\})\)", re.DOTALL)


def parse_tool_call(text):
    import re, json
    m = re.search(r"TOOL:\s*(\w+)\s*\(", text)
    if not m:
        return None
    name = m.group(1)
    brace = text.find('{', m.end() - 1)
    if brace == -1:
        return None
    depth = 0
    in_str = False
    esc = False
    end = -1
    for i in range(brace, len(text)):
        ch = text[i]
        if esc:
            esc = False
            continue
        if ch == chr(92):
            esc = True
            continue
        if ch == chr(34):
            in_str = not in_str
            continue
        if in_str:
            continue
        if ch == '{':
            depth += 1
        elif ch == '}':
            depth -= 1
            if depth == 0:
                end = i + 1
                break
    if end == -1:
        return None
    raw = text[brace:end]
    # Cift suslu template → gecersiz
    if raw.startswith('{{') and raw.endswith('}}'):
        return None
    try:
        kwargs = json.loads(raw)
        # LLM bazen anahtarlari kacisli tirnakla gonderir: {chr(34)+path+chr(34): ...}
        kwargs = {(k.strip(chr(34)).strip(chr(39)) if isinstance(k, str) else k): v for k, v in kwargs.items()}
        return {'name': name, 'kwargs': kwargs}
    except Exception as _e1:
        try:
            return {'name': name, 'kwargs': json.loads(raw.replace(chr(39), chr(34)))}
        except Exception as _e2:
            import sys
            print(f'  [parse_debug] raw={raw!r}', file=sys.stderr)
            print(f'  [parse_debug] e1={_e1!r} e2={_e2!r}', file=sys.stderr)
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
