#!/usr/bin/env python3
"""Proxy topla: curl ile indir, Python ile test et"""
import asyncio, aiohttp, re, subprocess
from pathlib import Path
from collections import defaultdict

HOME = Path("/data/data/com.termux/files/home")
OUT = HOME / "proxies_all.txt"

SOURCES = [
    "https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=all",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/protocols/http/data.txt",
]

def fetch_with_curl(url):
    try:
        r = subprocess.run(
            ["curl","-s","--max-time","30",url],
            capture_output=True, text=True, timeout=35)
        if r.returncode == 0 and r.stdout:
            matches = re.findall(r'\b\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3}:\d{2,5}\b', r.stdout)
            print(f"  📥 {url[:55]}... → {len(matches)} proxy")
            return set(matches)
        else:
            print(f"  ⚠️  {url[:55]}... → boş (rc={r.returncode})")
            return set()
    except Exception as e:
        print(f"  ❌ {url[:55]}... → {type(e).__name__}")
        return set()

async def test_proxy(proxy):
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=5)) as s:
            async with s.get("https://api.ipify.org",
                             proxy=f"http://{proxy}") as r:
                ip = (await r.text()).strip()
                if ip and len(ip) > 5:
                    return proxy, ip
    except: pass
    return None

async def main():
    print("📥 Proxy listeleri indiriliyor (curl)...\n")
    all_proxies = set()
    for url in SOURCES:
        all_proxies.update(fetch_with_curl(url))
        await asyncio.sleep(0.5)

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

    with open(OUT, 'w') as f:
        for proxy, ip in unique:
            f.write(f"{proxy}\n")
    print(f"💾 {OUT}'ye {len(unique)} proxy kaydedildi")

    print(f"\n📋 İlk 10:")
    for proxy, ip in unique[:10]:
        print(f"   {proxy} → {ip}")

if __name__ == "__main__":
    asyncio.run(main())
