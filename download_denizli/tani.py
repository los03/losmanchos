#!/usr/bin/env python3
"""Like/follow neden çalışmıyor - teşhis (düzeltilmiş)"""
import asyncio, aiohttp, subprocess, sys, random, string, hashlib, secrets
from aiohttp_socks import ProxyConnector

PW = "asddsa03"
SOCKS = "127.0.0.1:9052"

def calc_checksum(s):
    A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
    sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=32))

def gen_anon():
    pw = secrets.token_hex(20)
    nick = "anon-" + hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

async def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "objkpkegtmn"
    print(f"🎯 Hedef: {target}\n")

    # 1) Tor çalışıyor mu?
    r = subprocess.run(["curl","-s","--max-time","5","--socks5",SOCKS,
                        "https://api.ipify.org"],
                       capture_output=True, text=True)
    print(f"1) Tor IP: {r.stdout.strip() or 'YOK'} (rc={r.returncode})")

    # 2) aiohttp_socks kurulu mu?
    try:
        import aiohttp_socks
        print(f"2) aiohttp_socks: KURULU ({aiohttp_socks.__version__})")
    except ImportError:
        print("2) aiohttp_socks: YOK ❌  → pip install aiohttp_socks")
        return

    connector = ProxyConnector.from_url(f"socks5://{SOCKS}")
    async with aiohttp.ClientSession(connector=connector) as s:
        try:
            async with s.get("https://api.ipify.org", timeout=10) as resp:
                print(f"3) aiohttp_socks GET: {await resp.text()} (status={resp.status})")
        except Exception as e:
            print(f"3) aiohttp_socks GET HATA: {e}")

        # 4) like_story
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|DUMMY|")
        url = (f"https://api.c2me.cc/b/like_story?story_id=DUMMY"
               f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
        try:
            async with s.post(url,
                              headers={"User-Agent":"test"},
                              timeout=15) as resp:
                txt = await resp.text()
                print(f"4) like_story status={resp.status} body={txt[:200]}")
        except Exception as e:
            print(f"4) like_story HATA: {e}")

        # 5) get_user_info
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
        url = (f"https://api.c2me.cc/b/get_user_info?user={target}"
               f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
        try:
            async with s.get(url, headers={"User-Agent":"test"}, timeout=15) as resp:
                txt = await resp.text()
                print(f"5) get_user_info status={resp.status} body={txt[:300]}")
        except Exception as e:
            print(f"5) get_user_info HATA: {e}")

    # 6) curl ile karşılaştırma
    print("\n--- curl ile karşılaştırma ---")
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
    url = (f"https://api.c2me.cc/b/get_user_info?user={target}"
           f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
    r = subprocess.run(["curl","-s","--max-time","10","--socks5",SOCKS,url],
                       capture_output=True, text=True)
    print(f"6) curl get_user_info: {r.stdout[:300] or 'BOŞ'} (rc={r.returncode})")

if __name__ == "__main__":
    asyncio.run(main())
