import json
import re
from dataclasses import dataclass
from enum import Enum


class Kind(str, Enum):
    COMMAND = "command"
    CHAT = "chat"
    DONE = "done"
    MEMORY = "memory"
    TOOL = "tool"
    EMPTY = "empty"
    SELF_EDIT = "self_edit"
    SELF_READ = "self_read"
    SELF_TEST = "self_test"
    READ_RANGE = "read_range"


@dataclass
class Parsed:
    kind: Kind
    content: str
    raw: str = ""


BASH_CMDS = {
    "ls", "cd", "cat", "echo", "python", "python3", "bash", "sh",
    "pwd", "mkdir", "touch", "rm", "cp", "mv", "grep", "find",
    "chmod", "curl", "wget", "apt", "pkg", "pip", "npm", "git",
    "java", "apktool", "apksigner", "zipalign", "aapt", "aapt2",
    "unzip", "zip", "tar", "sed", "awk", "head", "tail", "wc",
    "sort", "uniq", "diff", "printf", "base64", "du", "df",
    "ps", "kill", "sleep", "test", "which", "whereis", "stat",
    "ln", "readlink", "realpath", "timeout", "nohup", "nice",
    "xargs", "tee", "tr", "cut", "paste", "join", "split",
    "sha256sum", "md5sum", "openssl", "lsof", "ping",
}

MEMORY_PATTERN = re.compile(r"^MEMORY:\s*(.+)$", re.MULTILINE)
TOOL_PATTERN = re.compile(r"TOOL:\s*(\w+)\((\{.*?\})\)", re.DOTALL)
RUN_CMD_PATTERN = re.compile(r"<run_command>(.*?)</run_command>", re.DOTALL)
SELF_EDIT_PATTERN = re.compile(
    r"<(?:self_edit|self_edit_file)>\s*(\{.*?\})\s*</(?:self_edit|self_edit_file)>",
    re.DOTALL
)
SELF_READ_PATTERN = re.compile(r"<self_read>(.*?)</self_read>", re.DOTALL)
READ_RANGE_PATTERN = re.compile(r"<read_range>\s*(\{.*?\})\s*</read_range>", re.DOTALL)
DONE_PATTERN = re.compile(r'^[\s*_`"\']*DONE[\s*_`"\'.!]*$', re.IGNORECASE)


FINISH_RE = re.compile(
    r'[\s\n]*(?:FINISHED|\[FINISHED\]|\[END\]|\[DONE\]|<END>|\[BİTTİ\]|'
    r'FİNİSHED|BITTI)(?:\s*.*)?$',
    re.IGNORECASE,
)

PREFIX_RE = re.compile(
    r'^(Sohbet|Cevap|Yanıt|Komut|Selam|Asistan|Assistant|AI)\s*[.:]\s*',
    re.IGNORECASE,
)


def _has_bash_block(text: str) -> bool:
    return bool(re.search(r"```(?:bash|sh|shell|python)?\s*\n", text))


def _clean_chat_text(text: str) -> str:
    t = text.strip()
    t = PREFIX_RE.sub('', t)
    t = FINISH_RE.sub('', t)
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()



def _st_tool_call_tag(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # ── <tool_call> etiketi (LLM bazı sürümlerde kullanıyor) ──
    _m_tc = re.search(r"<tool_call>\s*(.*?)\s*</tool_call>", text, re.DOTALL)
    if _m_tc:
        inner = _m_tc.group(1).strip()
        if inner:
            m_name = re.search(r"<tool_name>\s*(\w+)\s*</tool_name>", inner)
            m_params = re.search(r"<parameters>\s*(\{.*?\})\s*</parameters>", inner, re.DOTALL)
            if m_name:
                name = m_name.group(1)
                params = m_params.group(1) if m_params else "{}"
                return Parsed(Kind.TOOL, f"TOOL: {name}({params})", raw=text)
            if inner.startswith("{") and inner.endswith("}"):
                try:
                    obj = json.loads(inner)
                    name = obj.get("name") or obj.get("tool")
                    params = obj.get("parameters") or obj.get("args") or {}
                    if name:
                        return Parsed(Kind.TOOL, f"TOOL: {name}({json.dumps(params)})", raw=text)
                except json.JSONDecodeError:
                    pass
            return Parsed(Kind.COMMAND, inner, raw=text)
    return None


def _st_run_command_tag(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # ── <run_command> (geriye uyum) ──
    _m_rc = re.search(r"<run_command>\s*(.*?)\s*</run_command>", text, re.DOTALL)
    if _m_rc:
        inner = _m_rc.group(1).strip()
        if inner:
            return Parsed(Kind.COMMAND, inner, raw=text)
    return None


def _st_self_tags(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # SELF_EDIT — en spesifik, önce kontrol
    m = SELF_EDIT_PATTERN.search(text)
    if m:
        return Parsed(Kind.SELF_EDIT, m.group(1).strip(), raw=text)

    # READ_RANGE (spesifik, once kontrol)
    m = READ_RANGE_PATTERN.search(text)
    if m:
        return Parsed(Kind.READ_RANGE, m.group(1).strip(), raw=text)

    # SELF_READ
    m = SELF_READ_PATTERN.search(text)
    if m:
        return Parsed(Kind.SELF_READ, m.group(1).strip(), raw=text)

    # SELF_TEST
    if "<self_test" in text:
        return Parsed(Kind.SELF_TEST, "", raw=text)
    return None


def _st_done_memory(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # DONE
    has_code_block = bool(re.search(r"```(?:bash|sh|shell|python)?\s*\n", text))
    if not has_code_block:
        for line in text.split("\n"):
            if DONE_PATTERN.match(line.strip()):
                return Parsed(Kind.DONE, "")

    # MEMORY
    m = MEMORY_PATTERN.search(text)
    if m and not _has_bash_block(text):
        return Parsed(Kind.MEMORY, m.group(1).strip())
    return None


def _st_komut_line(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # "KOMUT:" veya "Komut:" ile başlayan satırları yakala ve bash bloğuna çevir
    m = re.search(r'^(?:KOMUT|Komut)\s*:\s*(.+)$', text, re.MULTILINE)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)
    return None


def _st_tool_pattern(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # TOOL
    m = TOOL_PATTERN.search(text)
    if m:
        return Parsed(Kind.TOOL, m.group(0), raw=text)
    return None


def _st_run_cmd_pattern(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # <run_command>
    m = RUN_CMD_PATTERN.search(text)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)
    return None


def _st_fenced(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # ```bash
    m = re.search(r"```(?:bash|sh|shell)\s*\n(.*?)```", text, re.DOTALL)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)

    # ```python
    m = re.search(r"```python\s*\n(.*?)```", text, re.DOTALL)
    if m:
        code = m.group(1).strip()
        if code:
            return Parsed(Kind.COMMAND,
                          "cat > _tmp.py <<'PYEOF_X'\n" + code + "\nPYEOF_X\npython3 _tmp.py",
                          raw=text)

    # ```dil
    m = re.search(r"```\w*\s*\n(.*?)```", text, re.DOTALL)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)
    return None


def _st_heredoc(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # Heredoc (cat > dosya << EOF)
    lines = text.split("\n")
    for i, line in enumerate(lines):
        s = line.strip()
        m = re.match(r'^cat\s*>\s*(\S+)\s*<<\s*[\'"]?(\w+)[\'"]?\s*$', s)
        if m:
            filename = m.group(1)
            delim = m.group(2)
            result = [line]
            for j in range(i + 1, len(lines)):
                result.append(lines[j])
                if lines[j].strip() == delim:
                    break
            # Dosyayı oluştur ve Python ise çalıştır
            cmd = "\n".join(result)
            if filename.endswith(".py"):
                cmd += f"\npython3 {filename}"
            return Parsed(Kind.COMMAND, cmd, raw=text)
    return None


def _st_bare_command(text: str):
    """classify aşaması: eşleşirse Parsed, değilse None."""
    # Tek satır komut
    stripped = text.strip()
    if "\n" not in stripped:
        m = re.match(r'^(?:[A-Z_][A-Z0-9_]*=\S+\s+)*(\S+)', stripped)
        if m and m.group(1) in BASH_CMDS:
            return Parsed(Kind.COMMAND, stripped, raw=text)
    # ── Çıplak komut yakalama (LLM bazen etiketsiz komut yazar) ──
    text_stripped = text.strip()

    # "KOMUT\nls -la ..." başlıklı
    import re as _re
    bare_match = _re.match(
        r'^(?:KOMUT|COMMAND|Komut|Command|BASH|Bash)\s*:?\s*\n+(.+)$',
        text_stripped, _re.DOTALL | _re.IGNORECASE
    )
    if bare_match:
        candidate = bare_match.group(1).strip()
        if candidate:
            first = candidate.split()[0] if candidate.split() else ""
            if first in BASH_CMDS:
                return Parsed(Kind.COMMAND, candidate, raw=text)

    # Çıplak çok satırlı komut
    if "\n" in text_stripped:
        lines = [ln.strip() for ln in text_stripped.splitlines() if ln.strip()]
        cmd_lines = 0
        checked = 0
        for ln in lines[:5]:
            checked += 1
            first_word = ln.split()[0] if ln.split() else ""
            while "=" in first_word and len(first_word.split("=")) == 2:
                parts = ln.split(None, 1)
                if len(parts) < 2:
                    break
                ln = parts[1]
                first_word = ln.split()[0] if ln.split() else ""
            if first_word in BASH_CMDS:
                cmd_lines += 1
        if cmd_lines >= 1 and cmd_lines == checked:
            return Parsed(Kind.COMMAND, text_stripped, raw=text)
    return None

_STAGES = (_st_tool_call_tag, _st_run_command_tag, _st_self_tags, _st_done_memory, _st_komut_line, _st_tool_pattern, _st_run_cmd_pattern, _st_fenced, _st_heredoc, _st_bare_command)

def classify(text: str) -> Parsed:
    text = text.strip()
    if not text:
        return Parsed(Kind.EMPTY, "")

    # _DONE_FIRST: LLM "DONE"u ```bash blogu icine yazsa bile DONE say.
    _raw_l = text.strip().lower()
    if _raw_l == "done" or _raw_l.endswith("\ndone") or _raw_l.startswith("done\n"):
        _inner = text
        if "```" in _inner:
            _m = re.search(r"```(?:bash|sh)?\s*\n?(.*?)```", _inner, re.DOTALL | re.IGNORECASE)
            if _m:
                _inner = _m.group(1).strip()
        if _inner.strip().upper() == "DONE":
            return Parsed(kind=Kind.DONE, content="DONE")

    text = re.sub(r'(DONE)(FINISHED|\[FINISHED\]|\[END\]|<END>)', r'\1', text, flags=re.IGNORECASE)

    for _stage in _STAGES:
        _res = _stage(text)
        if _res is not None:
            return _res

    # Hiçbiri değilse SOHBET
    clean = _clean_chat_text(text)
    return Parsed(Kind.CHAT, clean, raw=text)
