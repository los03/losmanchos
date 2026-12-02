import re

PATTERNS = [
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*"), "Bearer [REDACTED]"),
    (re.compile(r"api[_-]?key[\"'\s:=]+\S+", re.IGNORECASE), "api_key=[REDACTED]"),
    (re.compile(r"password[\"'\s:=]+\S+", re.IGNORECASE), "password=[REDACTED]"),
    (re.compile(r"\b\d{10}:AA[A-Za-z0-9_-]{30,}\b"), "[TELEGRAM_TOKEN]"),
    (re.compile(r"AKIA[0-9A-Z]{16}"), "[AWS_KEY]"),
    (re.compile(r"eyJ[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{20,}"), "[JWT]"),
    (re.compile(r"ghp_[A-Za-z0-9]{36}"), "[GITHUB_TOKEN]"),
    (re.compile(r"sk-[A-Za-z0-9]{20,}"), "[OPENAI_KEY]"),
    (re.compile(r"xox[baprs]-[A-Za-z0-9-]+"), "[SLACK_TOKEN]"),
]


def clean(text: str) -> str:
    if not text:
        return text
    for pat, repl in PATTERNS:
        text = pat.sub(repl, text)
    return text


def contains_secret(text: str) -> bool:
    if not text:
        return False
    for pat, _ in PATTERNS:
        if pat.search(text):
            return True
    return False
