#!/usr/bin/env python3
"""Story görünürlüğü testi: follow öncesi/sonrası"""
import asyncio, aiohttp, sys, random, string, hashlib, secrets, subprocess
from pathlib import Path
from aiohttp_socks import ProxyConnector

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PROXIES_FILE  = HOME / "proxies_all.txt"
PW = "asddsa03"
SOCKS = "127.0.0.1:9052"

def calc_checksum(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode('utf-8'):
        h=(h*A+ch+OFF)&M
    return str(h)

def gen_o(): return ''.join(random.choices(string.ascii_letters+string.digits, k=32))
def gen_anon():
    pw = secrets.token_hex(20)
    return "anon-"+hashlib.sha256(pw.encode()).hexdigest()[:15], pw

async def get_user_info(session, target, nick, pw):
    o = gen_o()
    ck = calc_checksum(f"{nick}|{o}|{pw}|{target}|")
    url = (f"https://api.c2me.cc/b/get_user_info?user={target}"
           f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        async with session.get(url, headers={"User-Agent":"test"}, timeout=15) as r:
            return await r.json(content_type=None)
    except Exception as e:
        return {"error": str(e)}

async def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "baydarknox34"
    print(f"🎯 Hedef: {target}\n")

    # Canlı hesap bul
    accounts = [l.strip() for l in open(ACCOUNTS_FILE)
                if '|' in l and not l.startswith('#')]
    proxies  = [l.strip() for l in open(PROXIES_FILE) if l.strip()]

    print("--- Canlı hesap aranıyor ---")
    my_nick = my_pw = None
    for acc in accounts[:20]:
        nick, pw = acc.split('|')[0], acc.split('|')[1]
        o = gen_o(); ck = calc_checksum(f"{nick}|{o}|{pw}|")
        url = (f"https://api.c2me.cc/b/get_me_bio_with_idle?"
               f"nick={nick}&password={pw}&o={o}&checksum={ck}")
        r = subprocess.run(["curl","-s","--max-time","8","--socks5",SOCKS,url],
                           capture_output=True, text=True)
        if '"nick"' in (r.stdout or ""):
            my_nick, my_pw = nick, pw
            print(f"✅ {nick} CANLI")
            break
    if not my_nick:
        print("❌ Canlı hesap yok"); return

    # Çalışan proxy
    working_proxy = None
    async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=5)) as s:
        for p in proxies[:15]:
            try:
                async with s.get("https://api.ipify.org", proxy=f"http://{p}") as r:
                    if len((await r.text()).strip()) > 5:
                        working_proxy = p; break
            except: continue
    if not working_proxy:
        print("❌ Çalışan proxy yok"); return
    print(f"✅ Proxy: {working_proxy}\n")

    # ═══ 1) FOLLOW ÖNCESİ story çek (kendi hesabımızla, anonim değil) ═══
    print("--- 1) Follow ÖNCESİ story (canlı hesapla) ---")
    connector = ProxyConnector.from_url(f"socks5://{SOCKS}")
    async with aiohttp.ClientSession(connector=connector) as s:
        info = await get_user_info(s, target, my_nick, my_pw)
        print(f"   stories: {info.get('stories', 'YOK')}")
        print(f"   tam body: {str(info)[:200]}")

    # ═══ 2) FOLLOW yap ═══
    print(f"\n--- 2) Follow yapılıyor: {my_nick} → {target} ---")
    o = gen_o(); ck = calc_checksum(f"{target}|{my_nick}|{o}|{my_pw}|")
    url = (f"https://api.c2me.cc/b/follow?follow_nick={target}"
           f"&nick={my_nick}&password={my_pw}&o={o}&checksum={ck}")
    r = subprocess.run(["curl","-s","--max-time","15",
                        "-x", f"http://{working_proxy}", url],
                       capture_output=True, text=True)
    print(f"   follow body: {r.stdout[:300] or 'BOŞ'}")

    # ═══ 3) FOLLOW SONRASI story çek ═══
    print(f"\n--- 3) Follow SONRASI story (canlı hesapla) ---")
    await asyncio.sleep(2)
    async with aiohttp.ClientSession(connector=connector) as s:
        info = await get_user_info(s, target, my_nick, my_pw)
        print(f"   stories: {info.get('stories', 'YOK')}")
        print(f"   tam body: {str(info)[:300]}")

    # ═══ 4) get_user_info alternatif parametreler ═══
    print(f"\n--- 4) Alternatif endpoint denemeleri ---")
    async with aiohttp.ClientSession(connector=connector) as s:
        # nick= yerine
        o = gen_o(); ck = calc_checksum(f"{my_nick}|{o}|{my_pw}|{target}|")
        url = (f"https://api.c2me.cc/b/get_user_info?nick_target={target}"
               f"&nick={my_nick}&password={my_pw}&o={o}&checksum={ck}")
        try:
            async with s.get(url, headers={"User-Agent":"test"}, timeout=15) as rr:
                print(f"   nick_target: {rr.status} {(await rr.text())[:150]}")
        except Exception as e: print(f"   nick_target HATA: {e}")

        # get_stories
        o = gen_o(); ck = calc_checksum(f"{my_nick}|{o}|{my_pw}|{target}|")
        url = (f"https://api.c2me.cc/b/get_stories?user={target}"
               f"&nick={my_nick}&password={my_pw}&o={o}&checksum={ck}")
        try:
            async with s.get(url, headers={"User-Agent":"test"}, timeout=15) as rr:
                print(f"   get_stories: {rr.status} {(await rr.text())[:150]}")
        except Exception as e: print(f"   get_stories HATA: {e}")

if __name__ == "__main__":
    asyncio.run(main())
