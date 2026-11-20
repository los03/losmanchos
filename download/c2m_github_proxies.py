#!/usr/bin/env python3
# GitHub proxy listesi + story çek + follow + like

import asyncio
import aiohttp
import time, secrets, random, string, sys, json, hashlib, subprocess

ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
PROXIES_FILE = "/data/data/com.termux/files/home/working_proxies.txt"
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

def load_proxies():
    try:
        with open(PROXIES_FILE) as f:
            return [l.strip() for l in f if l.strip()]
    except:
        return []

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

async def try_register(session, target, proxy):
    TS = int(time.time() * 1000) + random.randint(0, 9999)
    U = f"user{TS}"
    E = f"test{TS}@test.com"
    D = secrets.token_hex(8)
    O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    headers = {'User-Agent': UA}

    url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"

    try:
        async with session.post(url, headers=headers, proxy=f"http://{proxy}", timeout=15) as r:
            text = await r.text()
            if '"status": "OK"' not in text:
                return None

            # Follow
            O2 = gen_o()
            CK2 = calc_checksum(f"{target}|{U}|{O2}|{PW}|")
            f_url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
            follow_ok = False
            try:
                async with session.get(f_url, headers=headers, proxy=f"http://{proxy}", timeout=15) as fr:
                    f_text = await fr.text()
                    follow_ok = ('"status": "OK"' in f_text or 'already_following' in f_text)
            except:
                pass

            with open(ACCOUNTS_FILE, "a") as f:
                f.write(f"{U}|{PW}\n")

            return {"user": U, "follow": follow_ok}
    except:
        return None

async def main():
    if len(sys.argv) < 2:
        print("Kullanım: python3 c2m_github_proxies.py <hedef1> [hedef2] ...")
        sys.exit(1)

    targets = sys.argv[1:]
    proxies = load_proxies()

    if not proxies:
        print("❌ working_proxies.txt boş")
        print("Önce: python3 ~/proxy_updater.py && python3 ~/proxy_check.py")
        sys.exit(1)

    print("=" * 54)
    print(f"C2ME GitHub Proxies")
    print(f"Hedefler: {', '.join(targets)}")
    print(f"Proxy sayısı: {len(proxies)}")
    print("Durdurmak icin: Ctrl+C")
    print("=" * 54)

    headers = {'User-Agent': UA}
    total_success = 0
    total_likes = 0
    round_num = 0

    try:
        while True:
            round_num += 1
            print("")
            print("=" * 54)
            print(f"TUR {round_num}")
            print("=" * 54)

            # Story'leri çek
            print("Story'ler cekiliyor (anon)...")
            stories_map = {}
            for target in targets:
                stories = await fetch_stories(target)
                stories_map[target] = stories
                print(f"   {target}: {len(stories)} story")

            print("")
            print("Hesaplar aciliyor (github proxy)...")

            round_success = 0
            round_likes = 0

            # Her hedef için farklı proxy
            for idx, target in enumerate(targets):
                print("")
                print(f"[{idx+1}/{len(targets)}] {target}")

                result = None
                async with aiohttp.ClientSession() as session:
                    for attempt in range(5):
                        proxy = random.choice(proxies)
                        print(f"   Deneme {attempt+1}/5 (proxy: {proxy})...")
                        result = await try_register(session, target, proxy)
                        if result:
                            break
                        await asyncio.sleep(1)

                if result:
                    if result.get("follow"):
                        round_success += 1
                        print(f"   Hesap: {result['user']}")
                        print(f"   Follow: OK")
                    else:
                        print(f"   Hesap: {result['user']}")
                        print(f"   Follow: FAIL")

                    # Like
                    stories = stories_map.get(target, [])
                    if stories:
                        print(f"   Likeler Tor ile atiliyor ({len(stories)})...")
                        for sid in stories:
                            ok = await like_with_tor(sid)
                            if ok:
                                round_likes += 1
                                total_likes += 1
                                print(f"      {sid} OK")
                            else:
                                print(f"      {sid} FAIL")
                            await asyncio.sleep(1)
                else:
                    print(f"   5 proxy denendi, basarisiz")

            total_success += round_success

            print("")
            print("-" * 54)
            print(f"TUR {round_num} OZETI")
            print(f"   Follow: {round_success}/{len(targets)}")
            print(f"   Like:   {round_likes}")
            print(f"   TOPLAM: {total_success} follow, {total_likes} like")
            print("-" * 54)

            await asyncio.sleep(3)

    except KeyboardInterrupt:
        print("")
        print("Durduruldu")
        print(f"TOPLAM: {total_success} follow, {total_likes} like")

if __name__ == "__main__":
    asyncio.run(main())
