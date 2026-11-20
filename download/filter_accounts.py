#!/usr/bin/env python3
"""Çalışan hesapları bul, valid_accounts.txt'ye yaz"""

import subprocess, sys, random, string

UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
PW = "asddsa03"
IN_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
OUT_FILE = "/data/data/com.termux/files/home/valid_accounts.txt"

def calc_ck(s):
    A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
    sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def test_account(nick):
    o = ''.join(random.choices(string.ascii_letters+string.digits, k=32))
    ck = calc_ck(f"{nick}|{o}|{PW}|")
    url = f"https://api.c2me.cc/b/get_me_bio_with_idle?nick={nick}&password={PW}&o={o}&checksum={ck}"
    r = subprocess.run(
        ["curl", "-s", "--max-time", "8", url, "-H", f"User-Agent: {UA}"],
        capture_output=True, text=True, timeout=12
    )
    return '"nick"' in r.stdout

def main():
    with open(IN_FILE) as f:
        lines = [l.strip() for l in f if '|' in l]
    
    print(f"Toplam: {len(lines)} hesap\n")
    valid = []
    try:
        for i, line in enumerate(lines):
            nick = line.split('|')[0]
            ok = test_account(nick)
            print(f"[{i+1}/{len(lines)}] {'✅' if ok else '❌'} {nick}", end='\r')
            if ok:
                valid.append(line)
    except KeyboardInterrupt:
        print("\n\nDurduruldu")
    
    with open(OUT_FILE, 'w') as f:
        f.write('\n'.join(valid) + '\n')
    
    print(f"\n\n✅ {len(valid)}/{len(lines)} çalışan hesap → {OUT_FILE}")

if __name__ == "__main__":
    main()
