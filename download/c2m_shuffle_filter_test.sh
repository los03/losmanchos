#!/data/data/com.termux/files/usr/bin/bash

NICK="${1:-4838282113}"
PASSWORD="${2:-asddsa03}"
AGE_START="${3:-17}"
AGE_STOP="${4:-35}"
COUNTRY="${5:-TR}"
GENDER="${6:-f}"

UA='Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

python3 - "$NICK" "$PASSWORD" "$AGE_START" "$AGE_STOP" "$COUNTRY" "$GENDER" << 'PYEOF'
import sys, random, string, subprocess

nick, pw, age_start, age_stop, country, gender = sys.argv[1:7]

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
    ("nick|o|password", lambda n,o,p,as_,ae,c,g: f"{n}|{o}|{p}|"),
    ("nick|o|password|age_start|age_stop|country|gender", lambda n,o,p,as_,ae,c,g: f"{n}|{o}|{p}|{as_}|{ae}|{c}|{g}|"),
    ("age_start|age_stop|country|gender|nick|o|password", lambda n,o,p,as_,ae,c,g: f"{as_}|{ae}|{c}|{g}|{n}|{o}|{p}|"),
    ("nick|o|password|country|gender", lambda n,o,p,as_,ae,c,g: f"{n}|{o}|{p}|{c}|{g}|"),
    ("nick|o|password|gender", lambda n,o,p,as_,ae,c,g: f"{n}|{o}|{p}|{g}|"),
    ("nick|o|password|country", lambda n,o,p,as_,ae,c,g: f"{n}|{o}|{p}|{c}|"),
]

for name, fn in variants:
    o = gen_o()
    s = fn(nick, o, pw, age_start, age_stop, country, gender)
    ck = cksum(s)
    url = f"https://api.c2me.cc/b/shuffle_filter?age_start={age_start}&country={country}&gender={gender}&age_stop={age_stop}&nick={nick}&password={pw}&o={o}&checksum={ck}"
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
