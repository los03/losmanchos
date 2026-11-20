#!/usr/bin/env python3
# C2ME - proxmint ile anlik proxy rotasyonu (duzeltilmis)

import asyncio
import aiohttp
import time, secrets, random, string, sys, json, hashlib, subprocess
import os

from proxmint.aiohttp import RotatingProxy

HOME = os.path.expanduser("~")
ACCOUNTS_FILE = f"{HOME}/c2m_accounts.txt"
TOR_PROXY = "127.0.0.1:9052"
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
    R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; B='\033[0;34m'
    M='\033[0;35m'; C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'
    N='\033[0m'; BOLD='\033[1m'

def calc_checksum(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'
    h=0x1865
    for ch in (s+sb).encode('utf-8'):
        h=(h*A+ch+OFF)&M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters+string.digits, k=32))

def gen_anon():
    pw = secrets.token_hex(20)
    nick = "anon-"+hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

def random_ua():
    return random.choice(UA_POOL)

async def fetch_stories(session, target):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
    url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        async with session.get(url, headers={'User-Agent': random_ua()}, timeout=12) as r:
            data = await r.json(content_type=None)
            return [s.get("story_id") for s in data.get("stories", [])]
    except Exception:
        return []

async def like_with_tor(story_id):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
    url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        result = await asyncio.to_thread(subprocess.run, [
            "curl","-s","--http2","--max-time","15","--socks5",TOR_PROXY,
            "-X","POST",url,
            "-H",f"User-Agent: {random_ua()}",
            "-H","content-length: 0","--compressed"
        ], capture_output=True, text=True, timeout=20)
        return '"status": "OK"' in result.stdout
    except Exception:
        return False

async def try_register(session, target):
    TS = int(time.time()*1000)+random.randint(0,9999)
    U = f"user{TS}"
    E = f"test{TS}@test.com"
    D = secrets.token_hex(8)
    O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    ua = random_ua()

    url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"

    try:
        async with session.post(url, headers={'User-Agent': ua}, timeout=12) as r:
            text = await r.text()
            if '"status": "OK"' not in text:
                # C2ME'nin ne dedigini gormek icin
                if text.strip():
                    print(f"      {C.D}[register cevap] {text[:120]}{C.N}")
                return None

            O2 = gen_o()
            CK2 = calc_checksum(f"{target}|{U}|{O2}|{PW}|")
            f_url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
            follow_ok = False
            f_text = ""
            try:
                async with session.get(f_url, headers={'User-Agent': random_ua()}, timeout=12) as fr:
                    f_text = await fr.text()
                    follow_ok = ('"status": "OK"' in f_text or 'already_following' in f_text)
            except Exception:
                pass

            if not follow_ok:
                print(f"      {C.D}[follow cevap] {f_text[:120]}{C.N}")

            with open(ACCOUNTS_FILE,"a") as f:
                f.write(f"{U}|{PW}\n")

            return {"user":U, "follow":follow_ok,
                    "ua":ua.split('(')[1].split(';')[0] if '(' in ua else '?'}
    except Exception as e:
        print(f"      {C.D}[istek hatasi] {type(e).__name__}: {str(e)[:80]}{C.N}")
        return None

async def main():
    if len(sys.argv) < 2:
        print("Kullanim: python3 b2.py <hedef1> [hedef2] ...")
        sys.exit(1)

    targets = sys.argv[1:]

    print(f"{C.M}{C.BOLD}")
    print("+======================================================+")
    print("|       C2ME - PROXMINT ROTATION (anlik proxy)         |")
    print("+======================================================+")
    print(f"{C.N}")
    print(f"{C.C}Hedefler: {C.W}{', '.join(targets)}{C.N}")
    print(f"{C.C}UA pool: {C.W}{len(UA_POOL)}{C.N}")
    print(f"{C.C}Ctrl+C ile durdur{C.N}\n")

    stats = {"follow":0,"like":0,"fail":0,"ua_used":set(),"account_dead":0}
    TARGET_SUCCESS = 3
    start_time = time.time()

    # DUZELTME: pool_size yok, sort ile en hizli proxy'ler oncelikli
    proxy_mw = RotatingProxy(sort="latency")

    async with aiohttp.ClientSession(middlewares=(proxy_mw,)) as session:
        try:
            round_num = 0
            while True:
                round_num += 1
                print(f"\n{C.M}{'='*58}{C.N}")
                print(f"{C.M}TUR {round_num}{C.N}")
                print(f"{C.M}{'='*58}{C.N}")

                print(f"\n{C.Y}Story'ler cekiliyor...{C.N}")
                stories_map = {}
                for target in targets:
                    stories = await fetch_stories(session, target)
                    stories_map[target] = stories
                    icon = "[*]" if stories else "[ ]"
                    print(f"   {icon} {C.W}{target}{C.N}: {C.G if stories else C.D}{len(stories)} story{C.N}")

                for target_idx, target in enumerate(targets):
                    print(f"\n{C.C}[{target_idx+1}/{len(targets)}] {C.W}{target}{C.N}")
                    stories = stories_map.get(target, [])
                    target_success = 0

                    for attempt in range(60):
                        if target_success >= TARGET_SUCCESS:
                            break

                        result = await try_register(session, target)

                        if result:
                            if result.get("follow"):
                                stats["follow"] += 1
                                stats["ua_used"].add(result["ua"])
                                target_success += 1
                                print(f"   {C.G}OK {result['user']} follow OK{C.N} "
                                      f"{C.D}[UA: {result['ua']}]{C.N} "
                                      f"{C.G}({target_success}/{TARGET_SUCCESS}){C.N}")

                                if stories:
                                    for sid in stories:
                                        ok = await like_with_tor(sid)
                                        if ok:
                                            stats["like"] += 1
                                            print(f"      {C.G}LIKE {sid} OK{C.N}")
                                        else:
                                            print(f"      {C.R}LIKE {sid} FAIL{C.N}")
                                        await asyncio.sleep(0.2)
                            else:
                                print(f"   {C.Y}UYARI {result['user']} register OK ama follow FAIL{C.N}")
                        else:
                            stats["fail"] += 1
                            print(f"   {C.R}FAIL register (proxy degisiyor...){C.N}")

                    elapsed = time.time()-start_time
                    print(f"\n   {C.G}Follow: {stats['follow']}  "
                          f"Like: {stats['like']}  "
                          f"Fail: {stats['fail']}{C.N}")
                    print(f"   {C.C}UA: {len(stats['ua_used'])}  "
                          f"Sure: {int(elapsed//60)}m {int(elapsed%60)}s{C.N}")

                await asyncio.sleep(1)

        except KeyboardInterrupt:
            pass

    elapsed = time.time()-start_time
    print(f"\n\n{C.M}{'='*58}{C.N}")
    print(f"   Follow: {stats['follow']}")
    print(f"   Like: {stats['like']}")
    print(f"   Fail: {stats['fail']}")
    print(f"   Olu hesap: {stats['account_dead']}")
    print(f"   Sure: {int(elapsed//60)}m {int(elapsed%60)}s")
    print(f"{C.M}{'='*58}{C.N}")

if __name__ == "__main__":
    asyncio.run(main())
