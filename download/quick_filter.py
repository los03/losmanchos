#!/usr/bin/env python3
"""Hizli proxy filtresi - hizli + anonim proxy sec"""

import concurrent.futures
import requests
import time
from pathlib import Path
from collections import defaultdict

HOME = Path("/data/data/com.termux/files/home")
IN_FILE = HOME / "proxies_new.txt"
OUT_FILE = HOME / "smart_proxies.txt"

UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'

def check_proxy(proxy):
    try:
        start = time.time()
        r = requests.get(
            'https://api.ipify.org',
            proxies={'http': f'http://{proxy}', 'https': f'http://{proxy}'},
            timeout=4,
            headers={'User-Agent': UA}
        )
        elapsed = time.time() - start
        ip = r.text.strip()
        if ip and len(ip) > 7 and elapsed < 1.5:
            return {'proxy': proxy, 'ip': ip, 'speed': elapsed}
    except:
        pass
    return None

def main():
    with open(IN_FILE) as f:
        proxies = [l.strip() for l in f if l.strip()]

    print(f"Toplam: {len(proxies)} proxy")
    print("Test ediliyor (max 1.5s hiz)...\n")

    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=200) as ex:
        futures = {ex.submit(check_proxy, p): p for p in proxies}
        done = 0
        for fut in concurrent.futures.as_completed(futures):
            done += 1
            if done % 500 == 0:
                print(f"  {done}/{len(proxies)}, {len(results)} calisiyor", end='\r')
            r = fut.result()
            if r:
                results.append(r)

    print(f"\nOK {len(results)}/{len(proxies)} calisiyor (<1.5s)")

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

    print(f"Benzersiz /24: {len(by_block)}")
    print(f"Akilli secim: {len(smart)} proxy -> {OUT_FILE}\n")

    for r in smart[:15]:
        print(f"  {r['proxy']:25s} {r['ip']:15s} {r['speed']:.2f}s")

if __name__ == "__main__":
    main()
