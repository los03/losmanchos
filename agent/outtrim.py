"""Token tasarrufu: komut ciktisini akillica kisalt + sessiz hata izini yakala.

Eski yontem `out[:1500]` hatanin genelde bulundugu SONU kesiyordu."""
import re

_ERR_LINE = re.compile(
    r"(error|exception|traceback|failed|fatal|denied|not found|no such|refused|"
    r"timeout|timed out|cannot|unable|invalid|syntax|hata|bulunamad)", re.I)

# Cikis kodu 0 olsa da cikti gercekte basarisizlik gosterebilir
_SILENT_FAIL = re.compile(
    r"(Traceback \(most recent call last\)|^\s*(\w+Error|\w+Exception):|"
    r"command not found|No such file or directory|Permission denied|"
    r"Connection refused|Could not resolve host)", re.I | re.M)


def smart_trim(text: str, limit: int = 1500) -> str:
    """limit'i asan ciktida bas + hata satirlari + son kismi tutar, tekrar eden satirlari atar."""
    text = text or ""
    if len(text) <= limit:
        return text
    lines, seen, uniq = text.splitlines(), set(), []
    for ln in lines:                       # ardisik olmayan tekrarlari da at
        key = ln.strip()
        if key and key in seen:
            continue
        seen.add(key)
        uniq.append(ln)
    joined = "\n".join(uniq)
    if len(joined) <= limit:
        return joined
    head_n, tail_n = limit // 5, limit * 2 // 5
    head, tail = joined[:head_n], joined[-tail_n:]
    middle = joined[head_n:len(joined) - tail_n]
    budget = limit - head_n - tail_n
    errs, used = [], 0
    for ln in middle.splitlines():
        if _ERR_LINE.search(ln):
            ln = ln[:200]
            if used + len(ln) + 1 > budget:
                break
            errs.append(ln)
            used += len(ln) + 1
    mid = ("\n[... kisaltildi, hata satirlari: ...]\n" + "\n".join(errs) + "\n[...]\n") if errs \
        else "\n[... kisaltildi ...]\n"
    return head + mid + tail


def silent_failure(output: str) -> str:
    """Cikis kodu 0 ama ciktida hata izi varsa o satiri dondurur, yoksa ''."""
    m = _SILENT_FAIL.search(output or "")
    if not m:
        return ""
    start = (output or "").rfind("\n", 0, m.start()) + 1
    end = (output or "").find("\n", m.end())
    return (output or "")[start:end if end != -1 else None].strip()[:160]
