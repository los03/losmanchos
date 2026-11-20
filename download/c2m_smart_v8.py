#!/usr/bin/env python3
# C2ME Smart v8 - Açılışta mod seçimi + hızlı story

import asyncio
import aiohttp
import time, secrets, random, string, sys, json, hashlib, subprocess, os
from datetime import datetime
from proxmint.aiohttp import RotatingProxy

ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
SUCCESS_FILE = "/data/data/com.termux/files/home/c2m_success.txt"
BLACKLIST_FILE = "/data/data/com.termux/files/home/c2m_blacklist.txt"
WORKING_PROXIES_FILE = "/data/data/com.termux/files/home/c2m_working_proxies.txt"
STATS_FILE = "/data/data/com.termux/files/home/c2m_stats.json"
PW = "asddsa03"
TOR_PROXY = "127.0.0.1:9052"
BLACKLIST_TTL = 3600
PROXY_WORKING_TTL = 86400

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

# ─── Kara liste ───
def load_blacklist():
    if not os.path.exists(BLACKLIST_FILE):
        return {}
    result = {}
    try:
        with open(BLACKLIST_FILE) as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 2:
                    ip, ts = parts
                    if time.time() - float(ts) < BLACKLIST_TTL:
                        result[ip] = float(ts)
    except:
        pass
    return result

def save_blacklist(bl):
    with open(BLACKLIST_FILE, 'w') as f:
        for ip, ts in bl.items():
            f.write(f"{ip}|{ts}\n")

# ─── Başarılı proxy havuzu ───
def load_working_proxies():
    if not os.path.exists(WORKING_PROXIES_FILE):
        return {}
    result = {}
    try:
        with open(WORKING_PROXIES_FILE) as f:
            for line in f:
                parts = line.strip().split('|')
                if len(parts) == 3:
                    proxy, ts, success = parts
                    if time.time() - float(ts) < PROXY_WORKING_TTL:
                        result[proxy] = {"ts": float(ts), "success": int(success)}
    except:
        pass
    return result

def save_working_proxies(wp):
    with open(WORKING_PROXIES_FILE, 'w') as f:
        for proxy, data in wp.items():
            f.write(f"{proxy}|{data['ts']}|{data['success']}\n")

# ─── Stats ───
def load_stats():
    if os.path.exists(STATS_FILE):
        try:
            with open(STATS_FILE) as f:
                return json.load(f)
        except:
            pass
    return {"total_follow": 0, "total_like": 0, "total_fail": 0, "total_tur": 0, "total_accounts": 0}

def save_stats(stats):
    with open(STATS_FILE, 'w') as f:
        json.dump(stats, f, indent=2)

# ─── Zaman stratejisi ───
def get_sleep_mode():
    hour = datetime.now().hour
    if 0 <= hour < 6:
        return {"name": "🌙 GECE", "sleep": 5.0, "icon": "🌙"}
    elif 6 <= hour < 18:
        return {"name": "☀️ GÜNDÜZ", "sleep": 2.0, "icon": "☀️"}
    else:
        return {"name": "🌆 AKŞAM", "sleep": 0.5, "icon": "🌆"}

# ─── Helpers ───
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

# ─── Hesap kaydet ───
def save_account(nick, pw, target, stories_liked, mode):
    with open(ACCOUNTS_FILE, "a") as f:
        f.write(f"{nick}|{pw}\n")
    with open(SUCCESS_FILE, "a") as f:
        f.write(f"{nick}|{pw}|{target}|{stories_liked}|{mode}|{int(time.time())}\n")

# ─── Story çekme (PROXY'SİZ, HIZLI) ───
async def fetch_stories(target):
    # 2 farklı anon ile dene (proxy YOK)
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

# ─── Like (Tor) ───
async def like_with_tor(story_id):
    anon_nick, anon_pw = gen_anon()
    o = gen_o()
    ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
    url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
    try:
        # Çalışan proxy'lerden rastgele seç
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

# ─── Follow (proxy) ───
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

# ─── Açılış menüsü ───
def show_menu():
    print(f"{C.M}{C.BOLD}")
    print("╔══════════════════════════════════════════════════════╗")
    print("║       C2ME SMART v8 - MOD SEÇİMİ                     ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{C.N}")
    print(f"{C.C}Ne yapmak istersin?{C.N}")
    print(f"  {C.G}1{C.N}) Sadece takip et")
    print(f"  {C.G}2{C.N}) Sadece story beğen")
    print(f"  {C.G}3{C.N}) Hem takip et hem story beğen")
    print(f"  {C.G}4{C.N}) Çıkış")
    print("")
    while True:
        choice = input(f"{C.W}Seçim (1-4): {C.N}").strip()
        if choice in ['1', '2', '3', '4']:
            return choice
        print(f"{C.R}Geçersiz seçim!{C.N}")

# ─── Ana ───
async def main():
    if len(sys.argv) < 2:
        print(f"{C.R}Kullanım: python3 c2m_smart_v8.py <hedef1> [hedef2] ...{C.N}")
        sys.exit(1)

    targets = sys.argv[1:]
    mode = show_menu()

    if mode == '4':
        print(f"{C.M}👋 Çıkış{C.N}")
        return

    mode_names = {'1': '👤 Sadece Takip', '2': '❤️  Sadece Like', '3': '👤+❤️  Takip + Like'}
    mode_name = mode_names[mode]

    MAX_RETRY = 5
    TARGET_SUCCESS = 3

    blacklist = load_blacklist()
    working_proxies = load_working_proxies()
    stats = load_stats()
    time_mode = get_sleep_mode()

    print(f"\n{C.M}{C.BOLD}")
    print("╔══════════════════════════════════════════════════════╗")
    print(f"║       C2ME SMART v8 - {mode_name:<29}║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{C.N}")
    print(f"{C.C}🎯 Hedefler: {C.W}{', '.join(targets)}{C.N}")
    print(f"{C.C}🔄 Her hedef için {TARGET_SUCCESS} başarılı{C.N}")
    print(f"{C.C}🚫 Kara liste: {C.W}{len(blacklist)}{C.N} proxy")
    print(f"{C.C}⭐ Başarılı proxy: {C.W}{len(working_proxies)}{C.N}")
    print(f"{C.C}⏰ Mod: {time_mode['icon']} {C.W}{time_mode['name']}{C.N}")
    print(f"{C.C}📊 Toplam: {C.W}{stats['total_follow']} follow, {stats['total_like']} like, {stats['total_accounts']} hesap{C.N}")
    print(f"{C.C}🔄 Ctrl+C ile durdur{C.N}")
    print("")

    round_stats = {"follow": 0, "like": 0, "fail": 0, "ua_used": set()}
    start_time = time.time()
    consecutive_fails = 0

    try:
        round_num = 0
        while True:
            round_num += 1
            time_mode = get_sleep_mode()
            print(f"\n{C.M}{'═'*58}{C.N}")
            print(f"{C.M}🔁 TUR {round_num} {time_mode['icon']} {time_mode['name']}{C.N}")
            print(f"{C.M}{'═'*58}{C.N}")

            # Story'leri çek (sadece like modlarında)
            stories_map = {}
            if mode in ['2', '3']:
                print(f"\n{C.Y}📸 Story'ler çekiliyor (proxy'siz, hızlı)...{C.N}")
                for target in targets:
                    stories = await fetch_stories(target)
                    stories_map[target] = stories
                    icon = "📷" if stories else "  "
                    status = f"{C.G}{len(stories)} story{C.N}" if stories else f"{C.D}story yok{C.N}"
                    print(f"   {icon} {C.W}{target}{C.N}: {status}")
            else:
                for target in targets:
                    stories_map[target] = []

            # Kara liste temizle
            blacklist = {k: v for k, v in blacklist.items() if time.time() - v < BLACKLIST_TTL}

            # Her hedef için
            for idx, target in enumerate(targets):
                stories = stories_map.get(target, [])
                max_success = TARGET_SUCCESS

                if mode == '1':
                    print(f"\n{C.C}[{idx+1}/{len(targets)}] 👤 {C.W}{target}{C.N} {C.D}(sadece takip){C.N}")
                elif mode == '2':
                    if not stories:
                        print(f"\n{C.C}[{idx+1}/{len(targets)}] ❤️  {C.W}{target}{C.N} {C.D}(story yok, atlanıyor){C.N}")
                        continue
                    print(f"\n{C.C}[{idx+1}/{len(targets)}] ❤️  {C.W}{target}{C.N} {C.D}({len(stories)} story){C.N}")
                else:
                    print(f"\n{C.C}[{idx+1}/{len(targets)}] 👤+❤️  {C.W}{target}{C.N} {C.D}({len(stories)} story){C.N}")

                target_success = 0
                target_attempt = 0

                # Sadece like modunda: Tor ile direkt like (hesap açma)
                if mode == '2':
                    print(f"   {C.D}Tor ile like'lar atılıyor...{C.N}")
                    for sid in stories:
                        ok = await like_with_tor(sid)
                        if ok:
                            round_stats["like"] += 1
                            stats["total_like"] += 1
                            print(f"      {C.G}❤️  {sid} OK{C.N}")
                        else:
                            print(f"      {C.R}❤️  {sid} FAIL{C.N}")
                        await asyncio.sleep(0.5)
                    save_stats(stats)
                    continue

                # Takip modları: hesap aç
                async with aiohttp.ClientSession(middlewares=(RotatingProxy(),)) as session:
                    while target_success < max_success and target_attempt < MAX_RETRY * 4:
                        target_attempt += 1

                        result = await try_follow(session, target)

                        if result:
                            consecutive_fails = 0
                            if result.get("follow"):
                                target_success += 1
                                round_stats["follow"] += 1
                                stats["total_follow"] += 1
                                stats["total_accounts"] += 1
                                round_stats["ua_used"].add(result["ua"])
                                print(f"      {C.G}✅ {result['user']}{C.N} {C.D}[{result['ua']}]{C.N}")
                                print(f"      🎯 {target}: {target_success}/{max_success}")

                                # Like (mode 3)
                                liked = 0
                                if mode == '3' and stories:
                                    for sid in stories:
                                        ok = await like_with_tor(sid)
                                        if ok:
                                            liked += 1
                                            round_stats["like"] += 1
                                            stats["total_like"] += 1
                                            print(f"         {C.G}❤️  {sid} OK{C.N}")
                                        else:
                                            print(f"         {C.R}❤️  {sid} FAIL{C.N}")
                                        await asyncio.sleep(0.3)

                                save_account(result["user"], PW, target, liked, mode)
                                save_stats(stats)
                            else:
                                print(f"      {C.Y}⚠️  {result['user']} follow FAIL{C.N}")
                        else:
                            round_stats["fail"] += 1
                            stats["total_fail"] += 1
                            consecutive_fails += 1

                            if consecutive_fails >= 5:
                                print(f"      {C.Y}⚠️  5 başarısız, sonraki hedefe{C.N}")
                                break

                        await asyncio.sleep(time_mode["sleep"] * 0.3)

            # Tur özeti
            elapsed = time.time() - start_time
            stats["total_tur"] = round_num
            save_stats(stats)

            print(f"\n{C.M}{'─'*58}{C.N}")
            print(f"{C.M}📊 TUR {round_num} ÖZETİ{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")
            print(f"   {C.G}✅ Follow: {round_stats['follow']}  ❤️  Like: {round_stats['like']}  ❌ Fail: {round_stats['fail']}{C.N}")
            print(f"   {C.M}📈 TOPLAM: {stats['total_follow']} follow, {stats['total_like']} like, {stats['total_accounts']} hesap{C.N}")
            print(f"{C.M}{'─'*58}{C.N}")

            await asyncio.sleep(time_mode["sleep"])

    except KeyboardInterrupt:
        elapsed = time.time() - start_time
        stats["total_tur"] = round_num
        save_stats(stats)
        print(f"\n\n{C.M}{'═'*58}{C.N}")
        print(f"{C.M}🛑 DURDURULDU{C.N}")
        print(f"{C.M}{'═'*58}{C.N}")
        print(f"   ✅ Follow: {stats['total_follow']}")
        print(f"   ❤️  Like: {stats['total_like']}")
        print(f"   ❌ Fail: {stats['total_fail']}")
        print(f"   👤 Hesap: {stats['total_accounts']}")
        print(f"   ⏱️  {int(elapsed//60)}m {int(elapsed%60)}s")
        print(f"{C.M}{'═'*58}{C.N}")

if __name__ == "__main__":
    asyncio.run(main())
