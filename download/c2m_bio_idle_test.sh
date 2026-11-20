#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-anon-0e776ae89d43a39}"
PASSWORD="${2:-}"
U="${3:-cfaav}"
ENABLED="${4:-1}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$U" "$ENABLED" << 'PYEOF'
import sys, random, string, subprocess

nick, pw, u, enabled = sys.argv[1:5]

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
    ("nick|o|password", lambda n,o,p,u,e: f"{n}|{o}|{p}|"),
    ("nick|o|", lambda n,o,p,u,e: f"{n}|{o}|"),
    ("nick|o|password|u", lambda n,o,p,u,e: f"{n}|{o}|{p}|{u}|"),
    ("u|nick|o|password", lambda n,o,p,u,e: f"{u}|{n}|{o}|{p}|"),
    ("nick|o|password|enabled_check", lambda n,o,p,u,e: f"{n}|{o}|{p}|{e}|"),
    ("nick|o|password|u|enabled_check", lambda n,o,p,u,e: f"{n}|{o}|{p}|{u}|{e}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, u, enabled)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/get_bio_with_idle?enabled_check={enabled}&u={u}&nick={nick}&password={pw}&o={o}&checksum={ck}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "GET", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
        "--compressed",
        "-w", "\nHTTP:%{http_code}"
    ], capture_output=True, text=True)
    out = r.stdout.strip().split("\n")
    code = out[-1].replace("HTTP:", "")
    body = " | ".join(out[:-1])[:200]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
