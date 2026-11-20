#!/usr/bin/env python3
"""Farklı kaynaklardan ücretsiz proxy çek"""

import requests
from pathlib import Path

HOME = Path("/data/data/com.termux/files/home")
OUT = HOME / "proxies_new.txt"

SOURCES = [
    # (url, format)
    ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt", "http"),
    ("https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt", "http"),
    ("https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/hookzof/socks5_list/master/proxy.txt", "socks5"),
    ("https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/http.txt", "http"),
    ("https://raw.githubusercontent.com/ShiftyTR/Proxy-List/master/socks5.txt", "socks5"),
    ("https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt", "http"),
    ("https://raw.githubusercontent.com/roosterkid/openproxylist/main/HTTPS_RAW.txt", "http"),
    ("https://raw.githubusercontent.com/roosterkid/openproxylist/main/SOCKS5_RAW.txt", "socks5"),
    ("https://api.proxyscrape.com/v2/?request=displayproxies&protocol=http&timeout=10000&country=all&ssl=all&anonymity=elite", "http"),
    ("https://api.proxyscrape.com/v2/?request=displayproxies&protocol=socks5&timeout=10000&country=all&ssl=all&anonymity=elite", "socks5"),
]

def fetch(url):
    try:
        r = requests.get(url, timeout=15, headers={'User-Agent': 'Mozilla/5.0'})
        return [l.strip() for l in r.text.split('\n') if ':' in l and len(l.strip()) > 5]
    except Exception as e:
        print(f"  ❌ {url[:60]}: {e}")
        return []

def main():
    all_proxies = set()
    for url, proto in SOURCES:
        print(f"📥 {url[:70]}...")
        proxies = fetch(url)
        print(f"   {len(proxies)} proxy")
        for p in proxies:
            p = p.strip()
            if p.startswith('http://') or p.startswith('socks'):
                p = p.split('://')[1]
            all_proxies.add(p)
    
    with open(OUT, 'w') as f:
        f.write('\n'.join(sorted(all_proxies)) + '\n')
    
    print(f"\n✅ {len(all_proxies)} benzersiz proxy → {OUT}")

if __name__ == "__main__":
    main()
