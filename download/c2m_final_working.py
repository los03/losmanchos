#!/usr/bin/env python3
# C2ME Final Working - objesvrdark + darkgothnox

import asyncio
import aiohttp
import time, secrets, random, string, sys, json, hashlib, subprocess, os
from datetime import datetime
from proxmint.aiohttp import RotatingProxy

ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
SUCCESS_FILE = "/data/data/com.termux/files/home/c2m_success.txt"
PW = "asddsa03"

UA_POOL = [
    'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-S928B; Android 14; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-G991B; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (samsung SM-A546B; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (Xiaomi 2312DRA50G; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (Xiaomi M2101K6G; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (Google Pixel 8; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (Google Pixel 7; Android 13; Scale/2.63)',
    'Connected2/3.394.1822300963 (OnePlus CPH2449; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (HUAWEI ELS-NX9; Android 12; Scale/2.75)',
    'Connected2/3.394.1822300963 (OPPO CPH2451; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (vivo V2225; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (realme RMX3630; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (motorola moto g84 5G; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (samsung SM-F946B; Android 14; Scale/2.50)',
]

class C:
    R = '\033[0;31m'; G = '\033[0;32m'; Y = '\033[1;33m'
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

def random_ua():
    return random.choice(UA_POOL)

def save_account(nick, pw, target, liked):
    with open(ACCOUNTS_FILE, "a") as f:
        f.write(f"{nick}|{pw}\n")
    with open(SUCCESS_FILE, "a") as f:
        f.write(f"{nick}|{pw}|{target}|{liked}|{int(time.time())}\n")

# ─── Story çekme (anon, proxy'siz) ───
async def fetch_stories(target):
    for attempt in range(2):
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
        url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
        try:
            result = await asyncio.to_thread(subprocess.run, [
                "curl", "-s", "--http2", "--max-time", "5", url,
                "-H", f"User-Agent: {random_ua()}",
                "-H", "Accept-Encoding: gzip", "--compressed"
            ], capture_output=True, text=True, timeout=8)
            data = json.loads(result.stdout)
            stories = [s.get("story_id") for s in data.get("stories", [])]
            if stories:
                return stories
        except:
            pass
    return []

# ─── Like (proxy ile) ───
async def like_with_proxy(story_id):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
    url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        proxies = ["176.111.37.5:39811", "190.71.72.85:2525", "38.210.201.144:999", "1.20.101.19:443", "1.20.101.20:8080", "1.20.101.21:80"]
        proxy = random.choice(proxies)
        result = await asyncio.to_thread(subprocess.run, [
            "curl", "-s", "--http2", "--max-time", "12",
            "-x", f"http://{proxy}", "-X", "POST", url,
            "-H", f"User-Agent: {random_ua()}",
            "-H", "content-length: 0",
            "-H", "Accept-Encoding: gzip", "--compressed"
        ], capture_output=True, text=True, timeout=15)
        if "err_ip_limit_reached" in result.stdout:
            return "IP_LIMIT"
        return '"status": "OK"' in result.stdout
    except:
        return False

# ─── Follow (proxy ile hesap aç) ───
async def try_follow(session, target):
    TS = int(time.time() * 1000) + random.randint(0, 9999)
    U = f"user{TS}"
    E = f"test{TS}@test.com"
    D = secrets.token_hex(8)
    O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    ua = random_ua()
    headers = {'User-Agent': ua}
    url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"

    try:
        timeout = aiohttp.ClientTimeout(total=8, connect=3)
        async with session.post(url, headers=headers, timeout=timeout) as r:
            text = await r.text()
            if '"status": "OK"' not in text:
                return None

            O2 = gen_o()
            CK2 = calc_checksum(f"{target}|{U}|{O2}|{PW}|")
            f_url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
            follow_ok = False
            try:
                async with session.get(f_url, headers={'User-Agent': random_ua()}, timeout=timeout) as fr:
                    f_text = await fr.text()
                    follow_ok = ('"status": "OK"' in f_text or 'already_following' in f_text)
            except:
                pass

            return {"user": U, "follow": follow_ok, "ua": ua.split('(')[1].split(';')[0] if '(' in ua else '?'}
    except:
        return None

async def main():
    targets = ["objesvrdark", "darkgothnox"]
    MAX_RETRY = 5
    TARGET_SUCCESS = 3

    print(f"{C.M}{C.BOLD}")
    print("╔══════════════════════════════════════════════════════╗")
    print("║       C2ME FINAL WORKING                             ║")
    print("║       objesvrdark + darkgothnox                      ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{C.N}")
    print(f"{C.C}🎯 Hedefler: {C.W}{', '.join(targets)}{C.N}")
    print(f"{C.C}🔄 Her hedef için {TARGET_SUCCESS} başarılı{C.N}")
    print(f"{C.C}❤️  Like: proxy ile{C.N}")
    print(f"{C.C}👤 Follow: proxy ile hesap açma{C.N}")
    print(f"{C.C}🔄 Ctrl+C ile durdur{C.N}")
    print("")

    stats = {"follow": 0, "like": 0, "fail": 0, "ua_used": set()}
    start_time = time.time()

    try:
        round_num = 0
        while True:
            round_num += 1
            print(f"\n{C.M}{'═'*58}{C.N}")
            print(f"{C.M}🔁 TUR {round_num}{C.N}")
            print(f"{C.M}{'═'*58}{C.N}")

            # Story'leri çek
            print(f"\n{C.Y}📸 Story'ler çekiliyor...{C.N}")
            stories_map = {}
            for target in targets:
                stories = await fetch_stories(target)
                stories_map[target] = stories
                icon = "📷" if stories else "  "
                status = f"{C.G}{len(stories)} story{C.N}" if stories else f"{C.D}story yok{C.N}"
                print(f"   {icon} {C.W}{target}{C.N}: {status}")

            # Her hedef için
            for idx, target in enumerate(targets):
                stories = stories_map.get(target, [])
                print(f"\n{C.C}[{idx+1}/{len(targets)}] 🎯 {C.W}{target}{C.N} {C.D}({len(stories)} story){C.N}")

                target_success = 0
                target_attempt = 0

                async with aiohttp.ClientSession(middlewares=(RotatingProxy(),)) as session:
                    while target_success < TARGET_SUCCESS and target_attempt < MAX_RETRY * 4:
                        target_attempt += 1

                        result = await try_follow(session, target)

                        if result:
                            if result.get("follow"):
                                target_success += 1
                                stats["follow"] += 1
                                stats["ua_used"].add(result["ua"])
                                print(f"      {C.G}✅ {result['user']}{C.N} {C.D}[{result['ua']}]{C.N}")
                                print(f"      🎯 {target}: {target_success}/{TARGET_SUCCESS}")

                                # Like
                                liked = 0
                                if stories:
                                    for sid in stories:
                                        ok = await like_with_proxy(sid)
                                        if ok == "IP_LIMIT":
                                            print(f"         {C.Y}⚠️  IP limiti{C.N}")
                                            break
                                        elif ok:
                                            liked += 1
                                            stats["like"] += 1
                                            print(f"         {C.G}❤️  {sid} OK{C.N}")
                                        else:
                                            print(f"         {C.R}❤️  {sid} FAIL{C.N}")
                                        await asyncio.sleep(0.5)

                                save_account(result["user"], PW, target, liked)
                            else:
                                print(f"      {C.Y}⚠️  {result['user']} follow FAIL{C.N}")
                        else:
                            stats["fail"] += 1

                        await asyncio.sleep(0.3)

            # Tur özeti
            elapsed = time.time() - start_time
            print(f"\n{C.M}{'─'*58}{C.N}")
            print(f"{C.M}📊 TUR {round_num} ÖZETİ{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")
            print(f"   {C.G}✅ Follow: {stats['follow']}  ❤️  Like: {stats['like']}  ❌ Fail: {stats['fail']}{C.N}")
            print(f"   {C.C}📱 UA: {len(stats['ua_used'])}  ⏱️  {int(elapsed//60)}m {int(elapsed%60)}s{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")

            await asyncio.sleep(2)

    except KeyboardInterrupt:
        elapsed = time.time() - start_time
        print(f"\n\n{C.M}{'═'*58}{C.N}")
        print(f"{C.M}🛑 DURDURULDU{C.N}")
        print(f"{C.M}{'═'*58}{C.N}")
        print(f"   ✅ Follow: {stats['follow']}")
        print(f"   ❤️  Like: {stats['like']}")
        print(f"   ❌ Fail: {stats['fail']}")
        print(f"   📱 UA: {len(stats['ua_used'])}")
        print(f"   ⏱️  {int(elapsed//60)}m {int(elapsed%60)}s")
        print(f"{C.M}{'═'*58}{C.N}")

if __name__ == "__main__":
    asyncio.run(main())
