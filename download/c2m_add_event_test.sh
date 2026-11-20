#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-4838282113}"
PASSWORD="${2:-asddsa03}"
EVENT="${3:-first_login}"
DEVICE_ID="${4:-c6a0debb1401cedf}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$EVENT" "$DEVICE_ID" << 'PYEOF'
import sys, random, string, subprocess

nick, pw, event, device_id = sys.argv[1:5]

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
    ("nick|o|password", lambda n,o,p,e,d: f"{n}|{o}|{p}|"),
    ("nick|o|password|event_name", lambda n,o,p,e,d: f"{n}|{o}|{p}|{e}|"),
    ("nick|o|password|device_id", lambda n,o,p,e,d: f"{n}|{o}|{p}|{d}|"),
    ("nick|o|password|event_name|device_id", lambda n,o,p,e,d: f"{n}|{o}|{p}|{e}|{d}|"),
    ("nick|o|password|device_id|event_name", lambda n,o,p,e,d: f"{n}|{o}|{p}|{d}|{e}|"),
    ("event_name|nick|o|password", lambda n,o,p,e,d: f"{e}|{n}|{o}|{p}|"),
    ("nick|event_name|o|password", lambda n,o,p,e,d: f"{n}|{e}|{o}|{p}|"),
    ("device_id|nick|o|password|event_name", lambda n,o,p,e,d: f"{d}|{n}|{o}|{p}|{e}|"),
    ("event_name|device_id|nick|o|password", lambda n,o,p,e,d: f"{e}|{d}|{n}|{o}|{p}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, event, device_id)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/add_event?event_name={event}&device_id={device_id}&nick={nick}&password={pw}&o={o}&checksum={ck}"
    r = subprocess.run([
        "curl", "-s", "--http2", "-L", "-X", "POST", url,
        "-H", f"User-Agent: {UA}",
        "-H", "Accept-Encoding: gzip",
        "-H", "content-length: 0",
        "--compressed",
        "-w", "\nHTTP:%{http_code}"
    ], capture_output=True, text=True)
    out = r.stdout.strip().split("\n")
    code = out[-1].replace("HTTP:", "")
    body = " | ".join(out[:-1])[:120]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
