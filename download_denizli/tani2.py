#!/usr/bin/env python3
import asyncio, aiohttp, random, string, hashlib, secrets
from aiohttp_socks import ProxyConnector
from pathlib import Path

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PROXIES_FILE = HOME / "proxies_all.txt"
PW = "asddsa03"
SOCKS = "127.0.0.1:9052"

def ck(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode(): h=(h*A+ch+OFF)&M
    return str(h)

def go(): return ''.join(random.choices(string.ascii_letters+string.digits,k=32))

async def main():
    # 1) Hesap testi
    accounts = [l.strip() for l in open(ACCOUNTS_FILE)
                if '|' in l and not l.startswith('#')][:20]
    print(f"--- İlk 20 hesap testi (Tor 9052) ---")
    connector = ProxyConnector.from_url(f"socks5://{SOCKS}")
    async with aiohttp.ClientSession(connector=connector,
            timeout=aiohttp.ClientTimeout(total=10)) as s:
        for acc in accounts:
            parts = acc.split('|')
            nick, pw = parts[0], parts[1] if len(parts) > 1 else PW
            o = go(); c = ck(f"{nick}|{o}|{pw}|")
            url = (f"https://api.c2me.cc/b/get_me_bio_with_idle?"
                   f"nick={nick}&password={pw}&o={o}&checksum={c}")
            try:
                async with s.get(url, headers={"User-Agent":"test"}) as r:
                    txt = await r.text()
                    ok = '"nick"' in txt
                    print(f"  {nick}: {'✅ CANLI' if ok else '❌ ÖLÜ'} | {txt[:80]}")
            except Exception as e:
                print(f"  {nick}: HATA {type(e).__name__}: {e}")

    # 2) Proxy /24 dağılımı
    print(f"\n--- Proxy /24 dağılımı ---")
    proxies = [l.strip() for l in open(PROXIES_FILE) if l.strip()]
    from collections import Counter
    ips = Counter()
    async def test(p):
        try:
            async with aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=4)) as s:
                async with s.get("https://api.ipify.org",
                                 proxy=f"http://{p}") as r:
                    return (await r.text()).strip()
        except: return None
    sem = asyncio.Semaphore(50)
    async def one(p):
        async with sem:
            return p, await test(p)
    results = await asyncio.gather(*[one(p) for p in proxies])
    ok_count = 0
    for p, ip in results:
        if ip:
            ok_count += 1
            ips['.'.join(ip.split('.')[:3])] += 1
            print(f"  ✅ {p} → {ip}")
        else:
            print(f"  ❌ {p}")
    print(f"\nToplam çalışan: {ok_count}/{len(proxies)}")
    print(f"Benzersiz /24: {len(ips)}")
    for block, count in ips.most_common():
        print(f"  {block}.x → {count} proxy")

if __name__ == "__main__":
    asyncio.run(main())
