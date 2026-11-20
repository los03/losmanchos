#!/data/data/com.termux/files/usr/bin/bash

S="${1:-bipolar}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$S" << 'PYEOF'
import sys, random, string, subprocess

s_val = sys.argv[1]

A = 0x1003F
OFF = 0x93
M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'

def cksum(s):
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters+string.digits, k=32))

UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

variants = [
    ("o", lambda s,o: f"{o}|"),
    ("s|o", lambda s,o: f"{s}|{o}|"),
    ("o|s", lambda s,o: f"{o}|{s}|"),
]

for name, fn in variants:
    o = gen_o()
    st = fn(s_val, o)
    ck = cksum(st)
    url = f"https://api.c2me.cc/b/search?s={s_val}&o={o}&checksum={ck}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "GET", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
        "--compressed",
        "-w", "\nHTTP:%{http_code}"
    ], capture_output=True, text=True)
    out = r.stdout.strip().split("\n")
    code = out[-1].replace("HTTP:", "")
    body = " | ".join(out[:-1])[:300]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {st!r}")
        break
PYEOF
