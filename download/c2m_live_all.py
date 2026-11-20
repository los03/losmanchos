#!/usr/bin/env python3
# C2ME Live All Proxies - Tüm proxy'leri dene, durdurana kadar devam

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

# ─── Renkler ───
class C:
    R = '\033[0;31m'; G = '\033[0;32m'; Y = '\033[1;33m'; B = '\033[0;34m'
    M = '\033[0;35m'; C = '\033[0;36m'; W = '\033[1;37m'; D = '\033[0;90m'
    N = '\033[0m'; BOLD = '\033[1m'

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

def check_proxy(proxy):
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

def print_header():
    print(f"{C.M}{C.BOLD}")
    print("╔══════════════════════════════════════════════════════╗")
    print("║       C2ME LIVE - TÜM PROXY'LER                      ║")
    print("║       Follow + Like (durdurana kadar)                ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{C.N}")

async def main():
    if len(sys.argv) < 2:
        print("Kullanım: python3 c2m_live_all.py <hedef1> [hedef2] ...")
        sys.exit(1)

    targets = sys.argv[1:]

    try:
        with open(PROXIES_FILE) as f:
            proxies = [l.strip() for l in f if l.strip()]
    except:
        print(f"{C.R}❌ {PROXIES_FILE} bulunamadı{C.N}")
        sys.exit(1)

    print_header()
    print(f"{C.C}🎯 Hedefler: {C.W}{', '.join(targets)}{C.N}")
    print(f"{C.C}📦 Proxy: {C.W}{len(proxies)}{C.N}")
    print(f"{C.C}🔄 Sonsuz döngü - Ctrl+C ile durdur{C.N}")
    print("")

    # İstatistikler
    stats = {
        "follow": 0,
        "like": 0,
        "register_fail": 0,
        "proxy_tested": 0,
        "start_time": time.time()
    }

    try:
        round_num = 0
        while True:
            round_num += 1

            # Story'leri çek
            print(f"\n{C.M}{'═'*58}{C.N}")
            print(f"{C.M}🔁 TUR {round_num}{C.N}")
            print(f"{C.M}{'═'*58}{C.N}")

            print(f"\n{C.Y}📸 Story'ler çekiliyor (anon)...{C.N}")
            stories_map = {}
            for target in targets:
                stories = await fetch_stories(target)
                stories_map[target] = stories
                icon = "📷" if stories else "  "
                print(f"   {icon} {C.W}{target}{C.N}: {C.G if stories else C.D}{len(stories)} story{C.N}")

            # Her hedef için tüm proxy'leri dene
            for target_idx, target in enumerate(targets):
                print(f"\n{C.C}[{target_idx+1}/{len(targets)}] 🎯 {C.W}{target}{C.N}")
                stories = stories_map.get(target, [])

                # Her proxy'yi dene
                for proxy_idx, proxy in enumerate(proxies):
                    stats["proxy_tested"] += 1

                    # Progress (her 100'de bir)
                    if (proxy_idx + 1) % 100 == 0:
                        elapsed = time.time() - stats["start_time"]
                        rate = stats["proxy_tested"] / elapsed if elapsed > 0 else 0
                        print(f"   {C.D}... {proxy_idx+1}/{len(proxies)} ({stats['proxy_tested']} toplam, {rate:.1f}/s){C.N}")

                    # Proxy test
                    r = await asyncio.to_thread(check_proxy, proxy)
                    if not r:
                        continue

                    proxy_addr, ip = r
                    print(f"\n   {C.G}✅ Çalışan proxy: {C.W}{proxy_addr}{C.N} {C.D}({ip}){C.N}")

                    # Register + follow
                    result = await try_register_with_proxy(target, proxy_addr)

                    if result:
                        if result.get("follow"):
                            stats["follow"] += 1
                            print(f"      {C.G}✅ {result['user']} → {target} (follow OK){C.N}")
                        else:
                            print(f"      {C.Y}⚠️  {result['user']} → {target} (follow FAIL){C.N}")

                        # Like'ları Tor ile at
                        if stories:
                            for sid in stories:
                                ok = await like_with_tor(sid)
                                if ok:
                                    stats["like"] += 1
                                    print(f"         {C.G}❤️  {sid} OK{C.N}")
                                else:
                                    print(f"         {C.R}❤️  {sid} FAIL{C.N}")
                                await asyncio.sleep(0.5)
                    else:
                        stats["register_fail"] += 1
                        print(f"      {C.R}❌ Register başarısız{C.N}")

            # Tur özeti
            elapsed = time.time() - stats["start_time"]
            print(f"\n{C.M}{'─'*58}{C.N}")
            print(f"{C.M}📊 TUR {round_num} ÖZETİ{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")
            print(f"   {C.G}✅ Follow:      {stats['follow']}{C.N}")
            print(f"   {C.G}❤️  Like:        {stats['like']}{C.N}")
            print(f"   {C.R}❌ Register fail: {stats['register_fail']}{C.N}")
            print(f"   {C.C}📦 Proxy test:  {stats['proxy_tested']}{C.N}")
            print(f"   {C.C}⏱️  Süre:        {int(elapsed//60)}m {int(elapsed%60)}s{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")

            # Kısa bekleme
            await asyncio.sleep(2)

    except KeyboardInterrupt:
        elapsed = time.time() - stats["start_time"]
        print(f"\n\n{C.M}{'═'*58}{C.N}")
        print(f"{C.M}🛑 DURDURULDU{C.N}")
        print(f"{C.M}{'═'*58}{C.N}")
        print(f"   {C.G}✅ Follow:      {stats['follow']}{C.N}")
        print(f"   {C.G}❤️  Like:        {stats['like']}{C.N}")
        print(f"   {C.R}❌ Register fail: {stats['register_fail']}{C.N}")
        print(f"   {C.C}📦 Proxy test:  {stats['proxy_tested']}{C.N}")
        print(f"   {C.C}⏱️  Süre:        {int(elapsed//60)}m {int(elapsed%60)}s{C.N}")
        print(f"{C.M}{'═'*58}{C.N}")
        print(f"\n{C.D}Toplam hesap: {C.W}{sum(1 for _ in open(ACCOUNTS_FILE))}{C.N}")

if __name__ == "__main__":
    asyncio.run(main())
