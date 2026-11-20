#!/usr/bin/env python3
"""Sadece proxy test - hizli ve etkili"""

import concurrent.futures
import requests
import time
import sys
from pathlib import Path
from collections import defaultdict

HOME = Path("/data/data/com.termux/files/home")
IN_FILE = HOME / "proxies_new.txt"
OUT_FILE = HOME / "good_proxies.txt"

UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

def check_proxy(proxy):
    """Proxy test - 2 asamali (hiz + IP)"""
    try:
        # Hizli on test: bağlanti kurulabiliyor mu?
        start = time.time()
        r = requests.get(
            'http://httpbin.org/ip',  # Daha hizli endpoint
            proxies={'http': f'http://{proxy}', 'https': f'http://{proxy}'},
            timeout=3,
            headers={'User-Agent': UA}
        )
        elapsed = time.time() - start
        if elapsed > 3.0:
            return None
        # JSON parse
        data = r.json()
        ip = data.get('origin', '').split(',')[0].strip()
        if ip and len(ip) > 7:
            return {'proxy': proxy, 'ip': ip, 'speed': elapsed}
    except:
        pass
    return None

def main():
    with open(IN_FILE) as f:
        proxies = [l.strip() for l in f if l.strip()]

    print(f"Toplam: {len(proxies)} proxy")
    print("Test ediliyor (max 3s, 300 thread)...\n")

    results = []
    start = time.time()
    with concurrent.futures.ThreadPoolExecutor(max_workers=300) as ex:
        futures = {ex.submit(check_proxy, p): p for p in proxies}
        done = 0
        for fut in concurrent.futures.as_completed(futures):
            done += 1
            if done % 500 == 0:
                elapsed = time.time() - start
                print(f"  {done}/{len(proxies)}, {len(results)} calisiyor, {elapsed:.0f}s", end='\r')
            r = fut.result()
            if r:
                results.append(r)

    elapsed = time.time() - start
    print(f"\n✅ {len(results)}/{len(proxies)} calisiyor ({elapsed:.0f}s)")

    # /24 blok filtresi
    by_block = defaultdict(list)
    for r in results:
        block = '.'.join(r['ip'].split('.')[:3])
        by_block[block].append(r)

    smart = []
    for block, items in by_block.items():
        items.sort(key=lambda x: x['speed'])
        smart.append(items[0])

    smart.sort(key=lambda x: x['speed'])

    with open(OUT_FILE, 'w') as f:
        for r in smart:
            f.write(f"{r['proxy']}\n")

    print(f"\n🎯 {len(smart)} akilli proxy -> {OUT_FILE}")
    print(f"📊 Benzersiz /24: {len(by_block)}\n")

    print("Ilk 20:")
    for r in smart[:20]:
        print(f"  {r['proxy']:25s} {r['ip']:15s} {r['speed']:.2f}s")

if __name__ == "__main__":
    main()
