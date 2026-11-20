#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-4838282113}"
PASSWORD="${2:-asddsa03}"
FILENAME="${3:-054240e7970c78a6bc8b2c2d262752a629e4075516b375063a8445e031d28af3.jpg}"
INTEGRITY="${4}"
BUILD='{"FINGERPRINT":"samsung/pa1qxtur/pa1q:17/CP2A.260605.016/S931BXXSDDZJ1_OXMDDZJ1:user/release-keys","MODEL":"SM-S931B","MANUFACTURER":"samsung","BRAND":"samsung","DEVICE":"pa1q","BOARD":"sun","HOST":"SWDK3004","PRODUCT":"pa1qxtur","BS_FOLDER":false}'

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$FILENAME" "$INTEGRITY" "$BUILD" << 'PYEOF'
import sys, random, string, subprocess, urllib.parse

nick, pw, filename, integrity, build = sys.argv[1:6]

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
build_enc = urllib.parse.quote(build, safe='')

variants = [
    ("filename|nick|o|password", lambda n,o,p,f,i,b: f"{f}|{n}|{o}|{p}|"),
    ("nick|o|password|filename", lambda n,o,p,f,i,b: f"{n}|{o}|{p}|{f}|"),
    ("nick|o|password", lambda n,o,p,f,i,b: f"{n}|{o}|{p}|"),
    ("filename|nick|o|password|integrity", lambda n,o,p,f,i,b: f"{f}|{n}|{o}|{p}|{i}|"),
    ("nick|o|password|filename|integrity", lambda n,o,p,f,i,b: f"{n}|{o}|{p}|{f}|{i}|"),
    ("integrity|filename|nick|o|password", lambda n,o,p,f,i,b: f"{i}|{f}|{n}|{o}|{p}|"),
    ("filename|integrity|nick|o|password", lambda n,o,p,f,i,b: f"{f}|{i}|{n}|{o}|{p}|"),
    ("filename|nick|o|password|source|type", lambda n,o,p,f,i,b: f"{f}|{n}|{o}|{p}|camera|photo|"),
    ("nick|o|password|source|type|filename", lambda n,o,p,f,i,b: f"{n}|{o}|{p}|camera|photo|{f}|"),
    ("filename|nick|o|password|build", lambda n,o,p,f,i,b: f"{f}|{n}|{o}|{p}|{b}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, filename, integrity, build)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/presigned_send_story_android?nick={nick}&integrity_token={integrity}&password={pw}&filename={filename}&hasEditing=false&build={build_enc}&source=camera&type=photo&o={o}&checksum={ck}"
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
    body = " | ".join(out[:-1])[:150]
    mark = "✅" if code == "200" else "❌"
    print(f"{mark} [{name}] HTTP {code}  {body}")
    if code == "200":
        print(f"   -> ÇALIŞAN: s = {s!r}")
        break
PYEOF
