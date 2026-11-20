#!/usr/bin/env python3
"""Like neden fail - her porttan ayrı dene"""
import asyncio, aiohttp, random, string, hashlib, secrets, sys
from aiohttp_socks import ProxyConnector
from pathlib import Path

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PW = "asddsa03"

def ck(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
    return str(h)

def go(): return ''.join(random.choices(string.ascii_letters+string.digits,k=32))

def gen_anon_base32():
    n = secrets.randbits(200) or 1
    chars = "0123456789abcdefghijklmnopqrstuv"
    pw = ""
    while n > 0:
        pw = chars[n % 32] + pw
        n //= 32
    nick = "anon-" + hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

def gen_anon_hex():
    pw = secrets.token_hex(20)
    nick = "anon-" + hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

async def like(socks, story_id, anon_fn, label):
    anon_nick, anon_pw = anon_fn()
    o = go()
    c = ck(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
    url = (f"https://api.c2me.cc/b/like_story?story_id={story_id}"
           f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={c}")
    try:
        connector = ProxyConnector.from_url(f"socks5://{socks}")
        async with aiohttp.ClientSession(connector=connector,
                timeout=aiohttp.ClientTimeout(total=15)) as s:
            async with s.post(url, headers={"User-Agent":"test"}) as r:
                txt = await r.text()
                print(f"  [{label}] {socks} → status={r.status} | {txt[:120]}")
                return '"status": "OK"' in txt
    except Exception as e:
        print(f"  [{label}] {socks} → HATA {type(e).__name__}: {e}")
        return False

async def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "baydarknox34"

    accounts = [l.strip() for l in open(ACCOUNTS_FILE)
                if '|' in l and not l.startswith('#')]
    connector = ProxyConnector.from_url("socks5://127.0.0.1:9052")
    stories = []
    async with aiohttp.ClientSession(connector=connector,
            timeout=aiohttp.ClientTimeout(total=15)) as s:
        nick = pw = None
        for acc in accounts[:20]:
            parts = acc.split('|')
            n, p = parts[0], parts[1] if len(parts) > 1 else PW
            o = go(); c = ck(f"{n}|{o}|{p}|")
            url = (f"https://api.c2me.cc/b/get_me_bio_with_idle?"
                   f"nick={n}&password={p}&o={o}&checksum={c}")
            try:
                async with s.get(url, headers={"User-Agent":"test"}) as r:
                    if '"nick"' in await r.text():
                        nick, pw = n, p; break
            except: pass
        if not nick:
            print("❌ Canlı hesap yok"); return
        print(f"✅ Hesap: {nick}")

        o = go(); c = ck(f"{nick}|{o}|{pw}|{target}|")
        url = (f"https://api.c2me.cc/b/get_user_info?user={target}"
               f"&nick={nick}&password={pw}&o={o}&checksum={c}")
        async with s.get(url) as r:
            data = await r.json(content_type=None)
            stories = [str(x.get("story_id")) for x in data.get("stories", [])]
        print(f"📷 {len(stories)} story: {stories}\n")

    if not stories:
        print("❌ Story yok"); return

    sid = stories[0]
    print(f"--- Her porttan like (base32 anon) ---")
    for port in ["9052", "9062", "9072", "9082"]:
        await like(f"127.0.0.1:{port}", sid, gen_anon_base32, "B32")

    print(f"\n--- 9052'den hex anon ile like ---")
    await like("127.0.0.1:9052", sid, gen_anon_hex, "HEX")

    print(f"\n--- 9052'den aynı anon ile 3 kez like ---")
    anon = gen_anon_base32()
    for i in range(3):
        nick_, pw_ = anon
        o = go()
        c = ck(f"{nick_}|{o}|{pw_}|{sid}|")
        url = (f"https://api.c2me.cc/b/like_story?story_id={sid}"
               f"&nick={nick_}&password={pw_}&o={o}&checksum={c}")
        connector = ProxyConnector.from_url("socks5://127.0.0.1:9052")
        async with aiohttp.ClientSession(connector=connector,
                timeout=aiohttp.ClientTimeout(total=15)) as s:
            async with s.post(url, headers={"User-Agent":"test"}) as r:
                print(f"  [{i+1}] status={r.status} | {(await r.text())[:100]}")

if __name__ == "__main__":
    asyncio.run(main())
