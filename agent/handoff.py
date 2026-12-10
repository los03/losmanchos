# -*- coding: utf-8 -*-
"""Oturumlar arası devir notu: HANDOFF.md git'e yazılır.

Amaç: bir oturum yarıda kesilirse sonraki oturum (insan, Claude, agent) nerede
kalındığını repodan okuyabilsin.

Kullanım (stdlib, bağımsız):
  python -m agent.handoff status                 açık iş var mı göster
  python -m agent.handoff start "görev"          açık oturum başlat (commit)
  python -m agent.handoff note  "metin"          not ekle (commit)
  python -m agent.handoff checkpoint ["mesaj"]   tüm değişiklikleri WIP commit et + notu güncelle
  python -m agent.handoff done  "özet"           işi kapat, geçmişe taşı
"""
import re
import subprocess
import sys
import time
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
FILE = BASE / "HANDOFF.md"
BEGIN, END = "<!-- OPEN:BEGIN -->", "<!-- OPEN:END -->"
HIST = "<!-- HISTORY -->"
CHG = "**Son değişiklikler:**"
EMPTY = "(yok)"

TEMPLATE = f"""# HANDOFF — oturumlar arası devir

Yeni oturum başlarken: `python -m agent.handoff status` çalıştır ya da bu dosyayı oku.
"Açık oturum" doluysa iş **YARIM** kalmıştır; oradan devam et. İş bitince `done` ile kapat.

## Açık oturum
{BEGIN}
{EMPTY}
{END}

## Geçmiş
{HIST}
"""


def _git(*args, check=False):
    r = subprocess.run(["git", "-c", "user.name=los03", "-c", "user.email=34426628+los03@users.noreply.github.com", *args],
                       cwd=str(BASE), capture_output=True, text=True)
    if check and r.returncode != 0:
        raise RuntimeError(r.stderr.strip()[:300])
    return r.returncode, (r.stdout + r.stderr).strip()


def _now():
    return time.strftime("%Y-%m-%d %H:%M")


def _read():
    if not FILE.exists():
        FILE.write_text(TEMPLATE, encoding="utf-8")
    return FILE.read_text(encoding="utf-8")


def _get_block(text):
    m = re.search(re.escape(BEGIN) + r"\n(.*?)\n" + re.escape(END), text, re.S)
    return m.group(1) if m else EMPTY


def _set_block(text, block):
    pat = re.compile(re.escape(BEGIN) + r"\n.*?\n" + re.escape(END), re.S)
    new = f"{BEGIN}\n{block}\n{END}"
    if pat.search(text):
        return pat.sub(lambda _: new, text)
    return text + "\n" + new + "\n"


def _is_open(block):
    return block.strip() not in ("", EMPTY)


def _branch_head():
    _, br = _git("rev-parse", "--abbrev-ref", "HEAD")
    _, hd = _git("rev-parse", "--short", "HEAD")
    return br, hd


def _commit_handoff(msg):
    _git("add", "HANDOFF.md")
    return _git("commit", "-m", msg[:200], "--", "HANDOFF.md")


def status_text():
    """Açık oturum varsa metnini, yoksa '' döndürür."""
    block = _get_block(_read())
    return block if _is_open(block) else ""


def start(task):
    text = _read()
    br, hd = _branch_head()
    block = (f"**Görev:** {task}\n**Başladı:** {_now()} · branch `{br}` · commit `{hd}`\n"
             f"**Durum:** YARIM\n**Notlar:**\n{CHG}\n(henüz yok)")
    FILE.write_text(_set_block(text, block), encoding="utf-8")
    _commit_handoff(f"handoff: başladı - {task}")


def note(msg):
    text = _read()
    block = _get_block(text)
    if not _is_open(block):
        start("(otomatik açıldı)")
        text = _read()
        block = _get_block(text)
    line = f"- [{time.strftime('%H:%M')}] {msg}"
    if CHG in block:
        block = block.replace(CHG, line + "\n" + CHG, 1)
    else:
        block += "\n" + line
    FILE.write_text(_set_block(text, block), encoding="utf-8")
    _commit_handoff(f"handoff: {msg}")


def checkpoint(msg="ara kayıt"):
    """Tüm (ignore edilmeyen) değişiklikleri WIP olarak commit et, notu güncelle."""
    text = _read()
    if not _is_open(_get_block(text)):
        start("(otomatik açıldı)")
    _git("add", "-A")
    _, stat = _git("diff", "--cached", "--stat")
    _, names = _git("diff", "--cached", "--name-only")
    text = _read()
    block = _get_block(text)
    head = block.split(CHG)[0] if CHG in block else block
    block = f"{head}{CHG}\n```\n{stat or 'değişiklik yok'}\n```"
    FILE.write_text(_set_block(text, block), encoding="utf-8")
    _git("add", "HANDOFF.md")
    body = "Değişen dosyalar:\n" + (names or "(yok)")
    rc, out = _git("commit", "-m", f"WIP: {msg}"[:200], "-m", body)
    return rc == 0, out


def done(summary="tamamlandı"):
    text = _read()
    block = _get_block(text)
    if _is_open(block):
        task = re.search(r"\*\*Görev:\*\* (.*)", block)
        entry = f"- {_now()} · {task.group(1) if task else '?'} → {summary}"
        text = text.replace(HIST, HIST + "\n" + entry, 1)
        hist_start = text.index(HIST) + len(HIST)
        lines = text[hist_start:].strip("\n").split("\n")
        text = text[:hist_start] + "\n" + "\n".join(lines[:15]) + "\n"
    FILE.write_text(_set_block(text, EMPTY), encoding="utf-8")
    _commit_handoff(f"handoff: bitti - {summary}")


def main(argv):
    cmd = argv[0] if argv else "status"
    arg = " ".join(argv[1:]).strip()
    if cmd == "status":
        s = status_text()
        print(s if s else "Açık oturum yok.")
    elif cmd == "start" and arg:
        start(arg)
    elif cmd == "note" and arg:
        note(arg)
    elif cmd == "checkpoint":
        ok, out = checkpoint(arg or "ara kayıt")
        print("checkpoint OK" if ok else f"checkpoint: {out[:200]}")
    elif cmd == "done":
        done(arg or "tamamlandı")
    else:
        print(__doc__)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
