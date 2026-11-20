#!/usr/bin/env python3
# Proxy test edilirken çalışanı hemen kullan

import asyncio
import aiohttp
import requests
import concurrent.futures
import time, secrets, random, string, sys, json, hashlib, subprocess

ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
PROXIES_FILE = "/data/data/com.termux/files/home/proxies_all.txt"
UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
PW = "asddsa03"
TOR_PROXY = "127.0.0.1:9052"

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

async def fetch_stories(target):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
    url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        result = await asyncio.to_thread(subprocess.run, [
            "curl", "-s", "--http2", "--max-time", "15", url,
            "-H", f"User-Agent: {UA}",
            "-H", "Accept-Encoding: gzip", "--compressed"
        ], capture_output=True, text=True, timeout=20)
        data = json.loads(result.stdout)
        return [s.get("story_id") for s in data.get("stories", [])]
    except:
        return []

async def like_with_tor(story_id):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
    url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        result = await asyncio.to_thread(subprocess.run, [
            "curl", "-s", "--http2", "--max-time", "30",
            "--socks5", TOR_PROXY, "-X", "POST", url,
            "-H", f"User-Agent: {UA}",
            "-H", "content-length: 0",
            "-H", "Accept-Encoding: gzip", "--compressed"
        ], capture_output=True, text=True, timeout=35)
        return '"status": "OK"' in result.stdout
    except:
        return False

async def try_register_with_proxy(target, proxy):
    """Tek proxy ile register + follow dene."""
    TS = int(time.time() * 1000) + random.randint(0, 9999)
    U = f"user{TS}"
    E = f"test{TS}@test.com"
    D = secrets.token_hex(8)
    O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    headers = {'User-Agent': UA}

    url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"

    try:
        async with aiohttp.ClientSession() as session:
            async with session.post(url, headers=headers, proxy=f"http://{proxy}", timeout=10) as r:
                text = await r.text()
                if '"status": "OK"' not in text:
                    return None

                # Follow
                O2 = gen_o()
                CK2 = calc_checksum(f"{target}|{U}|{O2}|{PW}|")
                f_url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
                follow_ok = False
                try:
                    async with session.get(f_url, headers=headers, proxy=f"http://{proxy}", timeout=10) as fr:
                        f_text = await fr.text()
                        follow_ok = ('"status": "OK"' in f_text or 'already_following' in f_text)
                except:
                    pass

                with open(ACCOUNTS_FILE, "a") as f:
                    f.write(f"{U}|{PW}\n")

                return {"user": U, "follow": follow_ok}
    except:
        return None

async def process_proxy(proxy, target, stories):
    """Çalışan proxy ile hemen register + follow + like yap."""
    result = await try_register_with_proxy(target, proxy)

    if result:
        if result.get("follow"):
            print(f"      ✅ {result['user']} → {target} (follow OK)")
        else:
            print(f"      ⚠️  {result['user']} → {target} (follow FAIL)")

        # Like'ları Tor ile at
        if stories:
            for sid in stories:
                ok = await like_with_tor(sid)
                if ok:
                    print(f"         ❤️  {sid} OK")
                else:
                    print(f"         ❤️  {sid} FAIL")
                await asyncio.sleep(0.5)
        return True
    return False

def check_proxy(proxy):
    """Proxy çalışıyor mu?"""
    try:
        r = requests.get('https://api.ipify.org',
            proxies={'http': f'http://{proxy}', 'https': f'http://{proxy}'},
            timeout=4)
        ip = r.text.strip()
        if ip and len(ip) > 5:
            return (proxy, ip)
    except:
        pass
    return None

async def main():
    if len(sys.argv) < 2:
        print("Kullanım: python3 c2m_live.py <hedef1> [hedef2] ...")
        sys.exit(1)

    targets = sys.argv[1:]

    try:
        with open(PROXIES_FILE) as f:
            proxies = [l.strip() for l in f if l.strip()]
    except:
        print(f"❌ {PROXIES_FILE} bulunamadı")
        print("Önce: python3 ~/proxy_updater.py")
        sys.exit(1)

    print("=" * 60)
    print(f"C2ME Live Proxy Test + Register")
    print(f"Hedefler: {', '.join(targets)}")
    print(f"Proxy: {len(proxies)}")
    print("=" * 60)

    # Story'leri çek
    print("\n📸 Story'ler çekiliyor...")
    stories_map = {}
    for target in targets:
        stories = await fetch_stories(target)
        stories_map[target] = stories
        print(f"   {target}: {len(stories)} story")

    print("\n🔍 Proxy'ler test ediliyor...")
    print("   (Çalışan proxy bulununca hemen register+follow+like yapılır)")
    print("")

    # Her hedef için sırayla proxy dene
    for target_idx, target in enumerate(targets):
        print(f"\n[{target_idx+1}/{len(targets)}] 🎯 {target}")

        stories = stories_map.get(target, [])
        if stories:
            print(f"   {len(stories)} story var")
        else:
            print(f"   Story yok (sadece follow)")

        # Proxy'leri test et, çalışanı hemen kullan
        found = False
        start_time = time.time()
        tested = 0

        with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
            futures = {ex.submit(check_proxy, p): p for p in proxies}
            for future in concurrent.futures.as_completed(futures):
                tested += 1
                r = future.result()

                if r:
                    proxy, ip = r
                    print(f"\n   ✅ Çalışan proxy: {proxy} ({ip})")

                    # Hemen dene
                    success = await process_proxy(proxy, target, stories)

                    if success:
                        found = True
                        # Kalan future'ları iptal et
                        for f in futures:
                            f.cancel()
                        break

                # Her 200'de bir progress
                if tested % 200 == 0:
                    elapsed = time.time() - start_time
                    print(f"   ... {tested}/{len(proxies)} test edildi ({elapsed:.0f}s)")

        if not found:
            print(f"\n   ❌ {tested} proxy denendi, hiçbiri işe yaramadı")

    print("\n" + "=" * 60)
    print("✅ Bitti")
    print("=" * 60)

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n\nDurduruldu")

