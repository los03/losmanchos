#!/usr/bin/env python3
"""Ücretsiz proxy listelerinden canlı proxy topla"""
import asyncio, aiohttp, re
from pathlib import Path

HOME = Path("/data/data/com.termux/files/home")
OUT = HOME / "proxies_new.txt"

# Ücretsiz proxy kaynakları
SOURCES = [
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
    "https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt",
]

async def fetch_source(session, url):
    try:
        async with session.get(url, timeout=15) as r:
            txt = await r.text()
            # IP:PORT formatı
            matches = re.findall(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}\b', txt)
            return set(matches)
    except:
        return set()

async def test_proxy(proxy):
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=4)) as s:
            async with s.get("https://api.ipify.org",
                             proxy=f"http://{proxy}") as r:
                ip = (await r.text()).strip()
                if ip and len(ip) > 5:
                    return proxy, ip
    except: pass
    return None

async def main():
    print("📥 Proxy listeleri indiriliyor...")
    all_proxies = set()
    async with aiohttp.ClientSession() as s:
        results = await asyncio.gather(*[fetch_source(s, u) for u in SOURCES])
        for r in results:
            all_proxies.update(r)
    print(f"✅ {len(all_proxies)} benzersiz proxy bulundu")

    print(f"🔍 Test ediliyor (100 paralel)...")
    sem = asyncio.Semaphore(100)
    working = []
    done = 0
    total = len(all_proxies)

    async def one(p):
        nonlocal done
        async with sem:
            r = await test_proxy(p)
            done += 1
            if done % 200 == 0:
                print(f"   {done}/{total}, {len(working)} çalışıyor", end='\r')
            return r

    results = await asyncio.gather(*[one(p) for p in all_proxies])
    working = [r for r in results if r]
    print(f"\n✅ {len(working)}/{total} çalışıyor")

    # /24 dedupe
    by_block = {}
    for proxy, ip in working:
        block = '.'.join(ip.split('.')[:3])
        if block not in by_block:
            by_block[block] = (proxy, ip)
    unique = list(by_block.values())
    print(f"🎯 {len(unique)} benzersiz /24 blok")

    with open(OUT, 'w') as f:
        for proxy, ip in unique:
            f.write(f"{proxy}\n")
    print(f"💾 {OUT}'ye kaydedildi")

if __name__ == "__main__":
    asyncio.run(main())
