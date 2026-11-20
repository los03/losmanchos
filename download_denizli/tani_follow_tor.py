#!/usr/bin/env python3
"""Follow Tor üzerinden çalışır mı?"""
import asyncio, aiohttp, random, string, hashlib, sys
from aiohttp_socks import ProxyConnector
from pathlib import Path

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PW = "asddsa03"
SOCKS = "127.0.0.1:9052"

def ck(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
    return str(h)

def go(): return ''.join(random.choices(string.ascii_letters+string.digits,k=32))

async def main():
    target = sys.argv[1] if len(sys.argv) > 1 else "baydarknox34"

    # Canlı hesap bul (ilk 10'dan)
    accounts = [l.strip() for l in open(ACCOUNTS_FILE)
                if '|' in l and not l.startswith('#')][:10]
    connector = ProxyConnector.from_url(f"socks5://{SOCKS}")
    async with aiohttp.ClientSession(connector=connector,
            timeout=aiohttp.ClientTimeout(total=15)) as s:
        nick = pw = None
        for acc in accounts:
            parts = acc.split('|')
            n, p = parts[0], parts[1] if len(parts) > 1 else PW
            o = go(); c = ck(f"{n}|{o}|{p}|")
            url = (f"https://api.c2me.cc/b/get_me_bio_with_idle?"
                   f"nick={n}&password={p}&o={o}&checksum={c}")
            try:
                async with s.get(url, headers={"User-Agent":"test"}) as r:
                    if '"nick"' in await r.text():
                        nick, pw = n, p
                        print(f"✅ Canlı hesap: {nick}")
                        break
            except: pass

        if not nick:
            print("❌ Canlı hesap yok"); return

        # Follow Tor üzerinden
        print(f"\n--- Follow testi: {nick} → {target} (Tor 9052) ---")
        o = go(); c = ck(f"{target}|{nick}|{o}|{pw}|")
        url = (f"https://api.c2me.cc/b/follow?follow_nick={target}"
               f"&nick={nick}&password={pw}&o={o}&checksum={c}")
        try:
            async with s.get(url, headers={"User-Agent":"test"}) as r:
                txt = await r.text()
                print(f"Status: {r.status}")
                print(f"Body: {txt[:300]}")
        except Exception as e:
            print(f"HATA: {type(e).__name__}: {e}")

if __name__ == "__main__":
    asyncio.run(main())
