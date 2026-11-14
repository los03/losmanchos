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
DONE_PATTERN = re.compile(r'^[\s*_`"\']*DONE[\s*_`"\'.!]*$', re.IGNORECASE)


# Sondaki işaretler: FINISHED, DONE, [END], <END>, vs + sonrasında tekrar eden mesaj
FINISH_RE = re.compile(
    r'[\s\n]*(?:FINISHED|\[FINISHED\]|\[END\]|\[DONE\]|<END>|\[BİTTİ\]|'
    r'FİNİSHED|BITTI)(?:\s*.*)?$',
    re.IGNORECASE,
)

# Baş prefix'ler
PREFIX_RE = re.compile(
    r'^(Sohbet|Cevap|Yanıt|Komut|Selam|Asistan|Assistant|AI)\s*[.:]\s*',
    re.IGNORECASE,
)


def _has_bash_block(text: str) -> bool:
    return bool(re.search(r"```(?:bash|sh|shell|python)?\s*\n", text))


def _clean_chat_text(text: str) -> str:
    """Sohbet metnini temizle: prefix, FINISHED, tekrarlanan mesaj."""
    t = text.strip()
    # Baş prefix
    t = PREFIX_RE.sub('', t)
    # Sondaki FINISHED ve sonrası (LLM bazen "FINISHED" sonrası kullanıcı mesajını tekrar eder)
    t = FINISH_RE.sub('', t)
    # Birden fazla newline temizle
    t = re.sub(r'\n{3,}', '\n\n', t)
    return t.strip()


def classify(text: str) -> Parsed:
    text = text.strip()
    if not text:
        return Parsed(Kind.EMPTY, "")

    # Yapışık işaretleri temizle: DONEFINISHED → DONE
    text = re.sub(r'(DONE)(FINISHED|\[FINISHED\]|\[END\]|<END>)', r'\1', text, flags=re.IGNORECASE)

    # DONE kontrolü — kod bloğu YOKSA tam satır eşleşmesi
    has_code_block = bool(re.search(r"```(?:bash|sh|shell|python)?\s*\n", text))
    if not has_code_block:
        for line in text.split("\n"):
            if DONE_PATTERN.match(line.strip()):
                return Parsed(Kind.DONE, "")

    # MEMORY
    m = MEMORY_PATTERN.search(text)
    if m and not _has_bash_block(text):
        return Parsed(Kind.MEMORY, m.group(1).strip())

    # TOOL
    m = TOOL_PATTERN.search(text)
    if m:
        return Parsed(Kind.TOOL, m.group(0), raw=text)

    # <run_command> etiketi
    m = RUN_CMD_PATTERN.search(text)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)

    # ```bash bloğu
    m = re.search(r"```(?:bash|sh|shell)\s*\n(.*?)```", text, re.DOTALL)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)

    # ```python bloğu
    m = re.search(r"```python\s*\n(.*?)```", text, re.DOTALL)
    if m:
        code = m.group(1).strip()
        if code:
            return Parsed(Kind.COMMAND,
                          "cat > _tmp.py <<'PYEOF_X'\n" + code + "\nPYEOF_X\npython3 _tmp.py",
                          raw=text)

    # Dil belirtilmemiş kod bloğu
    m = re.search(r"```\w*\s*\n(.*?)```", text, re.DOTALL)
    if m:
        cmd = m.group(1).strip()
        if cmd:
            return Parsed(Kind.COMMAND, cmd, raw=text)

    # Heredoc
    lines = text.split("\n")
    for i, line in enumerate(lines):
        s = line.strip()
        m = re.match(r'^cat\s*>.*<<\s*[\'"]?(\w+)[\'"]?\s*$', s)
        if m:
            delim = m.group(1)
            result = [line]
            for j in range(i + 1, len(lines)):
                result.append(lines[j])
                if lines[j].strip() == delim:
                    break
            return Parsed(Kind.COMMAND, "\n".join(result), raw=text)

    # Tek satır bash komutu (ENV prefix destekli)
    stripped = text.strip()
    if "\n" not in stripped:
        m = re.match(r'^(?:[A-Z_][A-Z0-9_]*=\S+\s+)*(\S+)', stripped)
        if m and m.group(1) in BASH_CMDS:
            return Parsed(Kind.COMMAND, stripped, raw=text)

    # Hiçbiri değilse SOHBET — temizle
    clean = _clean_chat_text(text)
    return Parsed(Kind.CHAT, clean, raw=text)
