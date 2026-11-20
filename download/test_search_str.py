import subprocess, urllib.parse

NICK = "RabidSaint"
PASSWORD = "asddsa03"
UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
S = "#sarcasm"
O = "M7DiSNKJ9DA7mPaKeMLp7NhRMgN8UUD2"

def hash_str(s):
    A = 0x1003F
    OFF = 0x93
    M = (1 << 60) - 1
    h = 0x1865
    for ch in s.encode():
        h = (h * A + ch + OFF) & M
    return str(h)

SB = "15CSD8J1B15A41MAS7D10UPM3G1T5"

def checksum(input_str):
    return hash_str(input_str + SB)

# Tüm 4 eleman sıralamaları (s, nick, password, o)
import itertools
elems = {"s": S, "nick": NICK, "pw": PASSWORD, "o": O}

variants = []
for perm in itertools.permutations(["s", "nick", "pw", "o"]):
    s = "|".join(elems[p] for p in perm) + "|"
    variants.append(("/".join(perm), s))

# 3 eleman (s olmadan)
for perm in itertools.permutations(["nick", "pw", "o"]):
    s = "|".join(elems[p] for p in perm) + "|"
    variants.append(("(no s)" + "/".join(perm), s))

print(f"Toplam {len(variants)} sıra denenecek\n")

ok = None
for name, str_in in variants:
    ck = checksum(str_in)
    url = (f"https://api.c2me.cc/b/search?"
           f"s={urllib.parse.quote(S)}"
           f"&nick={NICK}&password={PASSWORD}&o={O}&checksum={ck}")
    r = subprocess.run(
        ["curl", "-s", "-o", "/dev/null", "-w", "%{http_code}",
         url, "-H", f"User-Agent: {UA}", "--compressed"],
        capture_output=True, text=True, timeout=15
    )
    status = r.stdout.strip()
    if status == "200":
        print(f"*** MATCH: {name} ***")
        print(f"    str = {str_in!r}")
        print(f"    ck  = {ck}")
        ok = name
    elif status == "401":
        pass  # sessiz
    else:
        print(f"  {name}: HTTP={status}")

if not ok:
    print("\nHiçbir sıra 200 vermedi.")
