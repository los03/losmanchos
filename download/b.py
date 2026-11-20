#!/usr/bin/env python3
"""
C2ME Follow + Like (Hepsi Bir Arada)
- Proxy test + filtre (hizli + /24 blok)
- Hesap test (me)
- Follow + Like
- Tor + newnym otomatik
"""

import asyncio
import aiohttp
import requests
import concurrent.futures
import time, secrets, random, string, sys, json, hashlib, subprocess, socket
from pathlib import Path
from collections import defaultdict

# --- Ayarlar ---
HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PROXIES_FILE = HOME / "proxies_new.txt"
GOOD_PROXIES_FILE = HOME / "good_proxies.txt"
PW = "asddsa03"
TOR_SOCKS = "127.0.0.1:9052"
TOR_CTRL_PORT = 9053
TARGET_SUCCESS = 3
PROXY_SPEED_MAX = 3.0  # saniye

UA_POOL = [
    'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-S928B; Android 14; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-G991B; Android 13; Scale/2.75)',
    'Connected2/3.394.1822300963 (samsung SM-A546B; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (Xiaomi 2312DRA50G; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (Google Pixel 8; Android 14; Scale/2.63)',
    'Connected2/3.394.1822300963 (OnePlus CPH2449; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (HUAWEI ELS-NX9; Android 12; Scale/2.75)',
]

class C:
    R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; C='\033[0;36m'
    M='\033[0;35m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

# --- Yardimcilar ---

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

# --- Tor ---

def tor_alive():
    try:
        r = subprocess.run(
            ["curl", "-s", "--max-time", "5", "--socks5", TOR_SOCKS, "https://api.ipify.org"],
            capture_output=True, text=True, timeout=8
        )
        return r.returncode == 0 and len(r.stdout.strip()) > 5
    except:
        return False

def start_tor():
    try:
        subprocess.Popen(
            ["tor", "--SocksPort", TOR_SOCKS.split(":")[1],
             "--ControlPort", str(TOR_CTRL_PORT)],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True
        )
    except:
        return False
    for i in range(30):
        time.sleep(1)
        if tor_alive():
            return True
    return False

def ensure_tor():
    if tor_alive():
        print(f"{C.G}✅ Tor zaten calisiyor{C.N}")
        return True
    print(f"{C.Y}🔧 Tor baslatiliyor...{C.N}")
    if start_tor():
        print(f"{C.G}✅ Tor hazir{C.N}")
        return True
    print(f"{C.R}❌ Tor baslatilamadi{C.N}")
    return False

def tor_newnym():
    try:
        s = socket.socket()
        s.settimeout(5)
        s.connect(('127.0.0.1', TOR_CTRL_PORT))
        s.send(b'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT\r\n')
        s.close()
        time.sleep(3)
        return True
    except:
        return False

# --- Proxy test ---

def check_proxy(proxy):
    try:
        start = time.time()
        r = requests.get(
            'http://httpbin.org/ip',
            proxies={'http': f'http://{proxy}', 'https': f'http://{proxy}'},
            timeout=4,
            headers={'User-Agent': random_ua()}
        )
        elapsed = time.time() - start
        ip = r.text.strip()
        if ip and len(ip) > 7 and elapsed < PROXY_SPEED_MAX:
            return {'proxy': proxy, 'ip': ip, 'speed': elapsed}
    except:
        pass
    return None

def test_proxies_parallel(proxies, max_workers=300):
    """Tum proxy'leri paralel test et, hizli olanlari dondur"""
    results = []
    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as ex:
        futures = {ex.submit(check_proxy, p): p for p in proxies}
        done = 0
        for fut in concurrent.futures.as_completed(futures):
            done += 1
            if done % 500 == 0:
                print(f"  {done}/{len(proxies)}, {len(results)} calisiyor", end='\r')
            r = fut.result()
            if r:
                results.append(r)
    print()
    return results

def filter_by_block(results):
    """Ayni /24 blogundan sadece 1 tane al"""
    by_block = defaultdict(list)
    for r in results:
        block = '.'.join(r['ip'].split('.')[:3])
        by_block[block].append(r)

    smart = []
    for block, items in by_block.items():
        items.sort(key=lambda x: x['speed'])
        smart.append(items[0])

    smart.sort(key=lambda x: x['speed'])
    return smart

# --- Hesap test ---

def test_account(nick):
    o = gen_o()
    ck = calc_checksum(f"{nick}|{o}|{PW}|")
    url = f"https://api.c2me.cc/b/get_me_bio_with_idle?nick={nick}&password={PW}&o={o}&checksum={ck}"
    try:
        r = subprocess.run(
            ["curl", "-s", "--max-time", "6", url, "-H", f"User-Agent: {random_ua()}"],
            capture_output=True, text=True, timeout=10
        )
        return '"nick"' in r.stdout
    except:
        return False

# --- Story cekme ---

async def fetch_stories(target):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
    url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        result = await asyncio.to_thread(subprocess.run, [
            "curl", "-s", "--max-time", "10", "--socks5", TOR_SOCKS, url,
            "-H", f"User-Agent: {random_ua()}",
            "-H", "Accept-Encoding: gzip", "--compressed"
        ], capture_output=True, text=True, timeout=15)
        data = json.loads(result.stdout)
        return [s.get("story_id") for s in data.get("stories", [])]
    except:
        return []

# --- Like (newnym retry) ---

async def like_story(story_id, max_retries=3):
    for attempt in range(max_retries):
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
        url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
        try:
            result = await asyncio.to_thread(subprocess.run, [
                "curl", "-s", "--max-time", "15", "--socks5", TOR_SOCKS,
                "-X", "POST", url,
                "-H", f"User-Agent: {random_ua()}",
                "-H", "content-length: 0",
                "-H", "Accept-Encoding: gzip", "--compressed"
            ], capture_output=True, text=True, timeout=20)
            stdout = result.stdout
            if '"status": "OK"' in stdout:
                return True
            if 'err_ip_limit_reached' in stdout or 'err_authentication' in stdout:
                print(f"         {C.Y}⚠️  deneme {attempt+1} → newnym{C.N}")
                tor_newnym()
                await asyncio.sleep(2)
                continue
            return False
        except:
            return False
    return False

# --- Follow (proxy uzerinden) ---

async def follow(nick, target, proxy):
    ua = random_ua()
    o = gen_o()
    ck = calc_checksum(f"{target}|{nick}|{o}|{PW}|")
    url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={nick}&password={PW}&o={o}&checksum={ck}"
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url, headers={'User-Agent': ua},
                                   proxy=f"http://{proxy}", timeout=10) as r:
                text = await r.text()
                return '"status": "OK"' in text or 'already_following' in text
    except:
        return False

# --- Ana ---

async def main():
    if len(sys.argv) < 2:
        print(f"{C.Y}Kullanim: python3 b.py <hedef1> [hedef2] ...{C.N}")
        print(f"{C.Y}Ornek:    python3 b.py objkpkegtmn{C.N}")
        sys.exit(1)

    targets = sys.argv[1:]

    # Tor kontrol
    if not ensure_tor():
        print(f"{C.R}❌ Tor yok, cikiliyor.{C.N}")
        sys.exit(1)

    # Hesaplari yukle
    try:
        with open(ACCOUNTS_FILE) as f:
            all_accounts = [l.strip() for l in f if '|' in l and not l.startswith('#')]
    except:
        print(f"{C.R}❌ {ACCOUNTS_FILE} yok.{C.N}")
        sys.exit(1)

    if not all_accounts:
        print(f"{C.R}❌ Hesap listesi bos.{C.N}")
        sys.exit(1)

    random.shuffle(all_accounts)
    account_idx = 0

    # Proxy'leri yukle
    try:
        with open(PROXIES_FILE) as f:
            proxies = [l.strip() for l in f if l.strip()]
    except:
        print(f"{C.R}❌ {PROXIES_FILE} yok.{C.N}")
        sys.exit(1)

    print(f"{C.M}{C.BOLD}")
    print("╔══════════════════════════════════════════════════════╗")
    print("║       C2ME Follow + Like (Hepsi Bir Arada)          ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{C.N}")
    print(f"{C.C}🎯 Hedefler:  {C.W}{', '.join(targets)}{C.N}")
    print(f"{C.C}📦 Proxy:     {C.W}{len(proxies)}{C.N}")
    print(f"{C.C}👤 Hesap:     {C.W}{len(all_accounts)}{C.N}")
    print(f"{C.C}🔄 Ctrl+C ile durdur{C.N}\n")

    # --- PROXY TEST ---
    print(f"{C.Y}📦 Proxy'ler test ediliyor (max {PROXY_SPEED_MAX}s, {len(proxies)} adet)...{C.N}")
    start = time.time()
    raw_results = test_proxies_parallel(proxies, max_workers=300)
    print(f"✅ {len(raw_results)}/{len(proxies)} calisiyor ({int(time.time()-start)}s)")

    if not raw_results:
        print(f"{C.R}❌ Hicbir proxy calismiyor.{C.N}")
        sys.exit(1)

    smart_proxies = filter_by_block(raw_results)
    print(f"🎯 {len(smart_proxies)} akilli proxy (benzersiz /24)\n")

    # Calisanlari kaydet
    with open(GOOD_PROXIES_FILE, 'w') as f:
        for r in smart_proxies:
            f.write(f"{r['proxy']}\n")
    print(f"💾 {GOOD_PROXIES_FILE}'ye kaydedildi\n")

    # --- STORY'LERI CEK ---
    print(f"{C.Y}📸 Story'ler cekiliyor...{C.N}")
    stories_map = {}
    for target in targets:
        stories = await fetch_stories(target)
        stories_map[target] = stories
        icon = "📷" if stories else "  "
        print(f"   {icon} {C.W}{target}{C.N}: {len(stories)} story")

    # --- ISLEM ---
    stats = {"follow": 0, "like": 0, "fail": 0, "account_dead": 0}
    start_time = time.time()

    try:
        for idx, target in enumerate(targets):
            print(f"\n{C.C}[{idx+1}/{len(targets)}] 🎯 {C.W}{target}{C.N}")
            stories = stories_map.get(target, [])
            target_success = 0

            for pdata in smart_proxies:
                if target_success >= TARGET_SUCCESS:
                    break

                proxy_addr = pdata['proxy']
                ip = pdata['ip']

                # Calisan hesap bul
                account = None
                for _ in range(min(20, len(all_accounts))):
                    if account_idx >= len(all_accounts):
                        account_idx = 0
                    candidate = all_accounts[account_idx]
                    account_idx += 1
                    nick = candidate.split('|')[0]
                    if test_account(nick):
                        account = nick
                        break
                    stats["account_dead"] += 1

                if not account:
                    continue

                print(f"   {C.G}✅ {proxy_addr}{C.N} {C.D}({ip}){C.N} [hesap: {C.W}{account}{C.N}]")

                ok = await follow(account, target, proxy_addr)
                if not ok:
                    stats["fail"] += 1
                    print(f"      {C.R}❌ Follow fail{C.N}")
                    continue

                stats["follow"] += 1
                print(f"      {C.G}✅ Follow OK{C.N}")

                if stories:
                    for sid in stories:
                        like_ok = await like_story(sid)
                        if like_ok:
                            stats["like"] += 1
                            print(f"         {C.G}❤️  {sid} OK{C.N}")
                        else:
                            print(f"         {C.R}❤️  {sid} FAIL{C.N}")
                        await asyncio.sleep(0.3)

                target_success += 1
                print(f"      {C.G}🎯 {target}: {target_success}/{TARGET_SUCCESS}{C.N}")

            elapsed = time.time() - start_time
            print(f"\n{C.M}{'─'*58}{C.N}")
            print(f"   {C.G}✅ Follow: {stats['follow']}  ❤️  Like: {stats['like']}  ❌ Fail: {stats['fail']}{C.N}")
            print(f"   {C.C}👤 Olu hesap: {stats['account_dead']}  ⏱️  {int(elapsed//60)}m {int(elapsed%60)}s{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")

    except KeyboardInterrupt:
        pass

    elapsed = time.time() - start_time
    print(f"\n\n{C.M}{'═'*58}{C.N}")
    print(f"{C.M}🛑 BITTI{C.N}")
    print(f"{C.M}{'═'*58}{C.N}")
    print(f"   ✅ Follow: {stats['follow']}")
    print(f"   ❤️  Like: {stats['like']}")
    print(f"   ❌ Fail: {stats['fail']}")
    print(f"   👤 Olu hesap: {stats['account_dead']}")
    print(f"   ⏱️  {int(elapsed//60)}m {int(elapsed%60)}s")
    print(f"{C.M}{'═'*58}{C.N}")

if __name__ == "__main__":
    asyncio.run(main())
