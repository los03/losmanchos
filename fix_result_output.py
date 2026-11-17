#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""agent/loop.py: komut dalinda result_output tanimsizligini giderir.
Her 'result = executor.run(...)' satirindan sonra
'result_output = result.output or ""' ekler (zaten yoksa).
Yedek alir, idempotent.
"""
import re
import shutil
from pathlib import Path

PATH = Path("agent/loop.py")
BAK = Path("agent/loop.py.bak_resultoutput")

# result = executor.run(...) satirlarini yakala (opsiyonel bosluk/giris)
PATTERN = re.compile(
    r'^([ \t]*)(result\s*=\s*executor\.run\([^\n]*\))[ \t]*$',
    re.MULTILINE,
)

def main():
    if not PATH.exists():
        print("HATA: agent/loop.py yok.")
        return 1
    src = PATH.read_text(encoding="utf-8")

    added = []
    def repl(m):
        indent, call = m.group(1), m.group(2)
        # Bu call'dan hemen sonra result_output atamasi var mi?
        after = src[m.end():m.end() + 200]
        if re.match(r'\s*\n[ \t]*result_output\s*=', after):
            return m.group(0)  # zaten var
        added.append(call.strip())
        return f"{indent}{call}\n{indent}result_output = result.output or \"\""

    new_src = PATTERN.sub(repl, src)

    if not added:
        print("Eklenecek yer yok (zaten duzeltilmis veya pattern bulunamadi).")
        return 0

    shutil.copy2(PATH, BAK)
    PATH.write_text(new_src, encoding="utf-8")
    print(f"OK: {len(added)} yere 'result_output = result.output or \"\"' eklendi.")
    for a in added:
        print(f"  + {a}")
    print(f"Yedek: {BAK}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
