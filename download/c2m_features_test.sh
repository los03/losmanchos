#!/data/data/com.termux/files/usr/bin/bash

APP="${1:-android}"
DEVICE_ID="${2:-c6a0debb1401cedf}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$APP" "$DEVICE_ID" << 'PYEOF'
import sys, random, string, subprocess

app, device_id = sys.argv[1:3]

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
    ("o", lambda a,d,o: f"{o}|"),
    ("app|o", lambda a,d,o: f"{a}|{o}|"),
    ("app|device_id|o", lambda a,d,o: f"{a}|{d}|{o}|"),
    ("device_id|o", lambda a,d,o: f"{d}|{o}|"),
    ("app|o|device_id", lambda a,d,o: f"{a}|{o}|{d}|"),
    ("device_id|app|o", lambda a,d,o: f"{d}|{a}|{o}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(app, device_id, o)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/features?app={app}&device_id={device_id}&o={o}&checksum={ck}"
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
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
