#!/usr/bin/env python3
# C2ME - sadece like + Tor NEWNYM (follow kaldirildi)

import asyncio, aiohttp, time, secrets, random, string, sys, hashlib, subprocess
from proxmint.aiohttp import RotatingProxy

TOR_SOCKS = "127.0.0.1:9052"
TOR_CTRL = 9053

UA_POOL = [
    'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-S928B; Android 14; Scale/2.00)',
    'Connected2/3.394.1822300963 (Google Pixel 8; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (Xiaomi M2101K6G; Android 13; Scale/2.75)',
]

class C:
    R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'
    W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; M='\033[0;35m'

def ck(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1; sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
    return str(h)

def go(): return ''.join(random.choices(string.ascii_letters+string.digits,k=32))
def ua(): return random.choice(UA_POOL)

def gen_anon():
    pw = secrets.token_hex(20)
    nick = "anon-"+hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

def tor_newnym():
    try:
        import socket
        s = socket.socket(); s.settimeout(5)
        s.connect(('127.0.0.1', TOR_CTRL))
        s.send(b'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT\r\n')
        time.sleep(0.5); s.close()
        time.sleep(10)  # devre yenilenmesini bekle
    except Exception as e:
        print(f"   {C.D}NEWNYM hata: {e}{C.N}")

async def fetch_stories(session, target):
    nick, pw = gen_anon(); o = go()
    c = ck(f"{nick}|{o}|{pw}|{target}|")
    url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick={nick}&password={pw}&o={o}&checksum={c}"
    try:
        async with session.get(url, headers={'User-Agent': ua()}, timeout=12) as r:
            d = await r.json(content_type=None)
            return [s.get("story_id") for s in d.get("stories", [])]
    except: return []

async def like(story_id):
    nick, pw = gen_anon(); o = go()
    c = ck(f"{nick}|{o}|{pw}|{story_id}|")
    url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={nick}&password={pw}&o={o}&checksum={c}"
    try:
        r = await asyncio.to_thread(subprocess.run, [
            "curl","-s","--http2","--max-time","20","--socks5",TOR_SOCKS,
            "-X","POST",url,"-H",f"User-Agent: {ua()}",
            "-H","content-length: 0","--compressed"
        ], capture_output=True, text=True, timeout=25)
        out = r.stdout
        if '"status": "OK"' in out:
            return "OK"
        if 'err_ip_limit_reached' in out:
            return "IP_LIMIT"
        return out[:80]
    except Exception as e:
        return f"HATA:{type(e).__name__}"

async def main():
    if len(sys.argv) < 2:
        print("Kullanim: python3 b2_like_only.py <hedef1> [hedef2] ..."); sys.exit(1)
    targets = sys.argv[1:]
    print(f"{C.M}=== C2ME LIKE-ONLY (Tor NEWNYM) ==={C.N}")
    print(f"Hedefler: {', '.join(targets)}")
    print(f"Her like oncesi Tor devresi yenilenir (~10sn)\n")

    stats = {"ok":0, "ip_limit":0, "fail":0}
    start = time.time()

    async with aiohttp.ClientSession(middlewares=(RotatingProxy(sort="latency"),)) as s:
        try:
            while True:
                for t in targets:
                    print(f"\n{C.C}>>> {C.W}{t}{C.N}")
                    stories = await fetch_stories(s, t)
                    print(f"   {len(stories)} story bulundu")
                    for sid in stories:
                        print(f"   {C.D}NEWNYM...{C.N}", end=" ", flush=True)
                        tor_newnym()
                        res = await like(sid)
                        if res == "OK":
                            stats["ok"] += 1
                            print(f"{C.G}LIKE {sid} OK{C.N}")
                        elif res == "IP_LIMIT":
                            stats["ip_limit"] += 1
                            print(f"{C.Y}LIKE {sid} IP LIMIT - 60sn bekle{C.N}")
                            await asyncio.sleep(60)
                        else:
                            stats["fail"] += 1
                            print(f"{C.R}LIKE {sid} FAIL: {res}{C.N}")
                        await asyncio.sleep(2)
                el = time.time()-start
                print(f"\n{C.M}--- OK:{stats['ok']} IP_LIMIT:{stats['ip_limit']} FAIL:{stats['fail']} | {int(el//60)}m{int(el%60)}s ---{C.N}\n")
                await asyncio.sleep(5)
        except KeyboardInterrupt:
            pass

    el = time.time()-start
    print(f"\n{C.M}=== BITTI ==={C.N}")
    print(f"OK: {stats['ok']} | IP_LIMIT: {stats['ip_limit']} | FAIL: {stats['fail']} | {int(el//60)}m{int(el%60)}s")

if __name__ == "__main__":
    asyncio.run(main())
