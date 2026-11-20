#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-4838282113}"
PASSWORD="${2:-asddsa03}"
EXT="${3:-.jpg}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$EXT" << 'PYEOF'
import sys, random, string, subprocess, urllib.parse

nick, pw, ext = sys.argv[1:4]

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
ext_enc = urllib.parse.quote(ext)

variants = [
    ("nick|o|password", lambda n,o,p,e: f"{n}|{o}|{p}|"),
    ("nick|o|password|extension", lambda n,o,p,e: f"{n}|{o}|{p}|{e}|"),
    ("extension|nick|o|password", lambda n,o,p,e: f"{e}|{n}|{o}|{p}|"),
    ("nick|extension|o|password", lambda n,o,p,e: f"{n}|{e}|{o}|{p}|"),
    ("nick|o|extension|password", lambda n,o,p,e: f"{n}|{o}|{e}|{p}|"),
    ("nick|o|password|extension_enc", lambda n,o,p,e: f"{n}|{o}|{p}|{urllib.parse.quote(e)}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, ext)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/get_presigned_url?extension={ext_enc}&nick={nick}&password={pw}&o={o}&checksum={ck}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "GET", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
        "--compressed",
        "-w", "\nHTTP:%{http_code}"
    ], capture_output=True, text=True)
    out = r.stdout.strip().split("\n")
    code = out[-1].replace("HTTP:", "")
    body = " | ".join(out[:-1])[:150]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
