#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""agent/loop.py: 'Test Ciktisi' satirini duzeltir.
- result_output'u satir satir basar (3 bulgu da gorunur)
- \\r sizintisini temizler
- [:1000] kesmesini kaldirir
- Yedek alir, idempotent (tekrar calistirilabilir)
"""
import re
import shutil
from pathlib import Path

PATH = Path("agent/loop.py")
BAK = Path("agent/loop.py.bak_testciktisi")

OLD = '        self.on_info("🔍 Test Ciktisi: " + result_output[:1000])'
NEW = (
    '        self.on_info("🔍 Test Ciktisi:")\n'
    '        for _ln in result_output.splitlines():\n'
    '            self.on_info(_ln.replace("\\r", ""))'
)

def main():
    if not PATH.exists():
        print(f"HATA: {PATH} bulunamadi. Once ~/losmanchos dizinine gir.")
        return 1

    src = PATH.read_text(encoding="utf-8")

    if NEW in src:
        print("Zaten duzeltilmis, islem yok.")
        return 0

    if OLD not in src:
        # farkli bosluk/emoji olabilir - esnek ara
        pat = re.compile(
            r'^[ \t]*self\.on_info\(\s*["\']🔍 Test Ciktisi:\s*["\']\s*\+\s*result_output\[:1000\]\s*\)\s*$',
            re.MULTILINE,
        )
        if not pat.search(src):
            print("HATA: hedef satir bulunamadi. loop.py degismis olabilir.")
            print("Aranan:")
            print("   ", OLD)
            return 2
        new_src = pat.sub(NEW, src, count=1)
    else:
        new_src = src.replace(OLD, NEW, 1)

    shutil.copy2(PATH, BAK)
    PATH.write_text(new_src, encoding="utf-8")
    print(f"OK: {PATH} guncellendi.")
    print(f"Yedek: {BAK}")
    print()
    print("Yeni kod:")
    for i, ln in enumerate(new_src.splitlines(), 1):
        if "Test Ciktisi" in ln:
            for j in range(i, min(i + 3, len(new_src.splitlines()) + 1)):
                print(f"  {j}: {new_src.splitlines()[j-1]}")
            break
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
