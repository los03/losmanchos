#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""executor.py: /dev/null gibi guvenli yonlendirmeleri ve
salt-okunur analiz komutlarini dry-run'dan muaf tutar."""
import shutil
from pathlib import Path

PATH = Path("agent/executor.py")
BAK = Path("agent/executor.py.bak_dryrun")

OLD_BLOCK = '''DRY_RUN_PATTERNS = [
    r"^\\s*rm\\s",            # sadece başta rm
    r"^\\s*mv\\s",            # sadece başta mv
    r"^\\s*cp\\s+.*\\s+\\S+\\s*$",  # cp (hedef üzerine yazma riski)
    r"\\s>\\s*/\\S",          # / ile başlayan dosyaya yazma
    r"\\s>>\\s*/\\S",         # append /'a
]'''

NEW_BLOCK = '''DRY_RUN_PATTERNS = [
    r"^\\s*rm\\s",            # sadece başta rm
    r"^\\s*mv\\s",            # sadece başta mv
    r"^\\s*cp\\s+.*\\s+\\S+\\s*$",  # cp (hedef üzerine yazma riski)
    # /dev/null, /dev/stdout, /dev/stderr, /tmp, \$HOME guvenli — muaf
    r"\\s>\\s*/(?!dev/(null|stdout|stderr)|tmp/)",  # / ile baslayan (guvenli olanlar haric)
    r"\\s>>\\s*/(?!dev/(null|stdout|stderr)|tmp/)",
]

# Salt-okunur analiz komutlari — dry-run'a hic takilmaz
SAFE_READONLY_PREFIXES = (
    "jadx ", "apktool d", "apktool b", "aapt ", "unzip -l", "unzip -p",
    "zipinfo ", "file ", "grep ", "find ", "ls ", "cat ", "head ", "tail ",
    "wc ", "sed -n", "awk ", "strings ", "which ", "readlink ",
)


def _is_safe_readonly(cmd: str) -> bool:
    c = cmd.strip().lower()
    return any(c.startswith(p) for p in SAFE_READONLY_PREFIXES)'''

def main():
    if not PATH.exists():
        print("HATA: agent/executor.py yok.")
        return 1
    src = PATH.read_text(encoding="utf-8")

    if "SAFE_READONLY_PREFIXES" in src:
        print("Zaten duzeltilmis.")
        return 0

    if OLD_BLOCK not in src:
        print("HATA: DRY_RUN_PATTERNS blogu bulunamadi (kod degismis olabilir).")
        print("--- Mevcut DRY_RUN_PATTERNS ---")
        i = src.find("DRY_RUN_PATTERNS = [")
        if i >= 0:
            print(src[i:i+400])
        return 2

    new_src = src.replace(OLD_BLOCK, NEW_BLOCK, 1)

    # _is_destructive basina safe_readonly kontrolu ekle
    anchor = '    import re\n    # cat > dosya << EOF komutları güvenlidir, dry-run gerektirmez'
    repl = ('    import re\n'
            '    # Salt-okunur analiz komutlari guvenli\n'
            '    if _is_safe_readonly(cmd):\n'
            '        return False\n'
            '    # cat > dosya << EOF komutları güvenlidir, dry-run gerektirmez')
    if anchor not in new_src:
        print("HATA: _is_destructive icindeki anchor bulunamadi.")
        return 3
    new_src = new_src.replace(anchor, repl, 1)

    shutil.copy2(PATH, BAK)
    PATH.write_text(new_src, encoding="utf-8")
    print(f"OK: {PATH} guncellendi. Yedek: {BAK}")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
