#!/usr/bin/env python3
"""ProxyScrape API'den proxy topla + test + /24 dedupe"""
import asyncio, aiohttp, re
from pathlib import Path
from collections import defaultdict

HOME = Path("/data/data/com.termux/files/home")
OUT = HOME / "proxies_all.txt"

SOURCES = [
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=elite",
]

async def fetch_source(session, url):
    try:
        async with session.get(url, timeout=30) as r:
            txt = await r.text()
            matches = re.findall(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}\b', txt)
            print(f"  📥 {url[:50]}... → {len(matches)} proxy")
            return set(matches)
    except Exception as e:
        print(f"  ❌ {url[:50]}... → {type(e).__name__}")
        return set()

async def test_proxy(proxy, timeout=5):
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=timeout)) as s:
            async with s.get("https://api.ipify.org",
                             proxy=f"http://{proxy}") as r:
                ip = (await r.text()).strip()
                if ip and len(ip) > 5:
                    return proxy, ip
    except: pass
    return None

async def main():
    print("📥 Proxy listeleri indiriliyor...\n")
    all_proxies = set()
    async with aiohttp.ClientSession() as s:
        results = await asyncio.gather(*[fetch_source(s, u) for u in SOURCES])
        for r in results:
            all_proxies.update(r)

    print(f"\n✅ Toplam {len(all_proxies)} benzersiz proxy")
    if not all_proxies:
        print("❌ Proxy gelmedi"); return

    print(f"\n🔍 Test ediliyor (200 paralel, 5s timeout)...")
    sem = asyncio.Semaphore(200)
    done = 0
    total = len(all_proxies)
    working = []

    async def one(p):
        nonlocal done
        async with sem:
            r = await test_proxy(p)
            done += 1
            if done % 100 == 0:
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

    # Eski çalışanı koru
    old = set()
    if OUT.exists():
        old = {l.strip() for l in open(OUT) if l.strip()}
    print(f"📋 Önceki listede: {len(old)} proxy")

    # Birleştir
    all_unique = {proxy for proxy, ip in unique} | old
    with open(OUT, 'w') as f:
        for p in sorted(all_unique):
            f.write(f"{p}\n")
    print(f"💾 {OUT}'ye {len(all_unique)} proxy kaydedildi")

    print(f"\n📋 İlk 15:")
    for proxy, ip in unique[:15]:
        print(f"   {proxy} → {ip}")

if __name__ == "__main__":
    asyncio.run(main())
