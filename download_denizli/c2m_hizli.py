#!/usr/bin/env python3
"""C2ME v4.1 - Hibrit: Follow=Tor, Like=Proxy (optimize)"""
import asyncio, aiohttp, time, secrets, random, string, sys
import hashlib, subprocess, socket
from pathlib import Path
from collections import defaultdict
from aiohttp_socks import ProxyConnector

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PROXIES_FILE = HOME / "proxies_all.txt"
PW = "asddsa03"

SOCKS = "127.0.0.1:9052"
TARGET_SUCCESS = 3
ACCOUNT_CACHE_TTL = 600
MAX_LIKES_PER_PROXY = 3      # 4 → 3 (daha güvenli)
MAX_PER_24 = 2               # aynı /24'ten en fazla 2
LIKE_CONCURRENCY = 3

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

def calc_checksum(s):
    A=0x1003F; OFF=0x93; M=(1<<60)-1
    sb='15CSD8J1B15A41MAS7D10UPM3G1T5'; h=0x1865
    for ch in (s+sb).encode('utf-8'):
        h=(h*A+ch+OFF)&M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters+string.digits, k=32))

def gen_anon():
    n = secrets.randbits(200) or 1
    chars = "0123456789abcdefghijklmnopqrstuv"
    pw = ""
    while n > 0:
        pw = chars[n % 32] + pw
        n //= 32
    nick = "anon-" + hashlib.sha256(pw.encode()).hexdigest()[:15]
    return nick, pw

def random_ua(): return random.choice(UA_POOL)

# --- Tor ---
def tor_alive():
    try:
        r = subprocess.run(
            ["curl","-s","--max-time","5","--socks5",SOCKS,"https://api.ipify.org"],
            capture_output=True, text=True, timeout=8)
        return r.returncode == 0 and len(r.stdout.strip()) > 5
    except: return False

def setup_tor():
    if tor_alive():
        print(f"{C.G}✅ Tor çalışıyor{C.N}"); return True
    print(f"{C.Y}🔧 Tor başlatılıyor...{C.N}")
    try:
        subprocess.Popen(
            ["tor","--SocksPort","9052","--ControlPort","9053",
             "--CookieAuthentication","0","--DataDirectory","/tmp/tor_data"],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
            start_new_session=True)
    except Exception as e:
        print(f"{C.R}❌ Tor: {e}{C.N}"); return False
    for i in range(40):
        time.sleep(1)
        if tor_alive():
            print(f"{C.G}✅ Tor hazır{C.N}"); return True
    return False

_tor_session = None
async def get_tor_session():
    global _tor_session
    if _tor_session is None or _tor_session.closed:
        connector = ProxyConnector.from_url(f"socks5://{SOCKS}", limit=30)
        _tor_session = aiohttp.ClientSession(
            connector=connector,
            timeout=aiohttp.ClientTimeout(total=20))
    return _tor_session

# --- Proxy pool ---
class ProxyPool:
    def __init__(self):
        self.proxies = []
        self.counts = defaultdict(int)
    def load(self, results):
        self.proxies = results
        self.counts.clear()
    def pick(self):
        available = [(p, ip) for p, ip in self.proxies
                     if self.counts[(p, ip)] < MAX_LIKES_PER_PROXY]
        if not available: return None
        # Rastgele seç (sıralı değil, çeşitlilik için)
        return random.choice(available)
    def record(self, key): self.counts[key] += 1
    def mark_dead(self, key): self.counts[key] = MAX_LIKES_PER_PROXY
    def reset(self): self.counts.clear()
    def stats(self):
        used = sum(1 for k in self.counts if self.counts[k] > 0)
        return len(self.proxies), used

proxy_pool = ProxyPool()

# --- Hesap cache ---
_account_cache = {}

async def test_account(nick, pw):
    now = time.time()
    if nick in _account_cache:
        ok, ts = _account_cache[nick]
        ttl = ACCOUNT_CACHE_TTL if ok else 3600
        if now - ts < ttl: return ok
    o = gen_o()
    ck = calc_checksum(f"{nick}|{o}|{pw}|")
    url = (f"https://api.c2me.cc/b/get_me_bio_with_idle?"
           f"nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        session = await get_tor_session()
        async with session.get(url, headers={"User-Agent":random_ua()}) as r:
            txt = await r.text()
            ok = '"nick"' in txt
    except: ok = False
    _account_cache[nick] = (ok, now)
    return ok

async def register_account():
    TS = int(time.time()*1000) + random.randint(0, 9999)
    U = f"user{TS}"; E = f"test{TS}@test.com"
    D = secrets.token_hex(8); O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    url = (f"https://api.c2me.cc/b/register?password={PW}"
           f"&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}")
    try:
        session = await get_tor_session()
        async with session.post(url, headers={"User-Agent":random_ua()}) as r:
            if '"status": "OK"' in await r.text(): return U, PW
    except: pass
    return None

async def fetch_stories(target, nick, pw):
    o = gen_o()
    ck = calc_checksum(f"{nick}|{o}|{pw}|{target}|")
    url = (f"https://api.c2me.cc/b/get_user_info?user={target}"
           f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        session = await get_tor_session()
        async with session.get(url, headers={"User-Agent":random_ua()}) as r:
            data = await r.json(content_type=None)
            return [str(x.get("story_id")) for x in data.get("stories", [])]
    except: return []

async def follow(nick, pw, target):
    o = gen_o()
    ck = calc_checksum(f"{target}|{nick}|{o}|{pw}|")
    url = (f"https://api.c2me.cc/b/follow?follow_nick={target}"
           f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        session = await get_tor_session()
        async with session.get(url, headers={"User-Agent":random_ua()}) as r:
            txt = await r.text()
            if '"status": "OK"' in txt: return "ok"
            if 'already_following' in txt: return "already"
            if 'err_authentication' in txt: return "auth_fail"
            return f"fail:{txt[:50]}"
    except Exception as e:
        return f"err:{type(e).__name__}"

# --- LIKE (Proxy) ---
async def like_story(story_id, max_retries=2):
    for attempt in range(max_retries):
        pick = proxy_pool.pick()
        if not pick: return False
        proxy, ip = pick
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
        url = (f"https://api.c2me.cc/b/like_story?story_id={story_id}"
               f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
        try:
            async with aiohttp.ClientSession(
                    timeout=aiohttp.ClientTimeout(total=10)) as s:
                async with s.post(url, proxy=f"http://{proxy}",
                        headers={"User-Agent":random_ua()}) as r:
                    txt = await r.text()
            if '"status": "OK"' in txt:
                proxy_pool.record((proxy, ip))
                return True
            if 'already_liked' in txt:
                proxy_pool.record((proxy, ip))
                return True
            if 'err_ip_limit_reached' in txt:
                proxy_pool.mark_dead((proxy, ip))
                continue
            return False
        except:
            proxy_pool.mark_dead((proxy, ip))
            return False
    return False

async def like_all(story_ids):
    sem = asyncio.Semaphore(LIKE_CONCURRENCY)
    ok = fail = 0
    async def one(sid):
        nonlocal ok, fail
        async with sem:
            if await like_story(sid): ok += 1
            else: fail += 1
    await asyncio.gather(*[one(s) for s in story_ids])
    return ok, fail

# --- Proxy test ---
async def check_proxy(proxy):
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=5)) as s:
            async with s.get("https://api.ipify.org",
                             proxy=f"http://{proxy}") as r:
                ip = (await r.text()).strip()
                if ip and len(ip) > 5: return proxy, ip
    except: pass
    return None

async def test_proxies(proxies):
    sem = asyncio.Semaphore(150)
    done = 0; total = len(proxies)
    async def one(p):
        nonlocal done
        async with sem:
            r = await check_proxy(p)
            done += 1
            if done % 10 == 0:
                print(f"   {done}/{total}", end='\r', flush=True)
            return r
    results = await asyncio.gather(*[one(p) for p in proxies])
    return [r for r in results if r]

def filter_by_block(results):
    """/24 dedupe ama her /24'ten MAX_PER_24 tane al"""
    by_block = defaultdict(list)
    for proxy, ip in results:
        block = '.'.join(ip.split('.')[:3])
        by_block[block].append((proxy, ip))
    filtered = []
    for items in by_block.values():
        random.shuffle(items)
        filtered.extend(items[:MAX_PER_24])
    random.shuffle(filtered)
    return filtered

# --- Hesap havuzu ---
class AccountPool:
    def __init__(self, accounts):
        self.accounts = accounts[:]
        random.shuffle(self.accounts)
        self.idx = 0
        self.register_lock = asyncio.Lock()
        self.register_cooldown = 0

    def next_from_file(self):
        for _ in range(len(self.accounts)):
            if self.idx >= len(self.accounts): self.idx = 0
            cand = self.accounts[self.idx]; self.idx += 1
            parts = cand.split('|')
            if len(parts) >= 2: return parts[0], parts[1]
        return None

    async def get_live(self):
        for _ in range(min(30, len(self.accounts))):
            cand = self.next_from_file()
            if not cand: break
            nick, pw = cand
            if await test_account(nick, pw): return nick, pw
        if time.time() < self.register_cooldown: return None
        async with self.register_lock:
            for _ in range(3):
                res = await register_account()
                if res:
                    nick, pw = res
                    if await test_account(nick, pw):
                        with open(ACCOUNTS_FILE, "a") as f:
                            f.write(f"{nick}|{pw}\n")
                        print(f"      {C.G}🆕 Yeni hesap: {nick}{C.N}")
                        return nick, pw
                await asyncio.sleep(2)
            self.register_cooldown = time.time() + 60
        return None

# --- Ana ---
async def main():
    if len(sys.argv) < 2:
        print(f"{C.Y}Kullanım: python3 c2m_hizli.py <hedef>{C.N}"); sys.exit(1)
    targets = sys.argv[1:]

    if not setup_tor(): sys.exit(1)

    try:
        all_accounts = [l.strip() for l in open(ACCOUNTS_FILE)
                        if '|' in l and not l.startswith('#')]
        all_proxies = [l.strip() for l in open(PROXIES_FILE) if l.strip()]
    except Exception as e:
        print(f"{C.R}❌ Dosya: {e}{C.N}"); sys.exit(1)

    account_pool = AccountPool(all_accounts)

    print(f"\n{C.M}{C.BOLD}╔══════════════════════════════════════════╗")
    print(f"║  C2ME v4.1 (Optimize)                    ║")
    print(f"╚══════════════════════════════════════════╝{C.N}")
    print(f"{C.C}🎯 {', '.join(targets)}{C.N}")
    print(f"{C.C}👤 Hesap: {len(all_accounts)} | 📦 Proxy: {len(all_proxies)}{C.N}")
    print(f"{C.C}⚡ Like eşz.: {LIKE_CONCURRENCY} | 📏 Proxy limit: {MAX_LIKES_PER_PROXY} | /24: {MAX_PER_24}{C.N}\n")

    stats = {"follow_new":0, "follow_already":0, "follow_fail":0,
             "like_ok":0, "like_fail":0, "account_dead":0, "proxy_ok":0}
    start = time.time()

    try:
        round_num = 0
        while True:
            round_num += 1
            print(f"\n{C.M}{'═'*54}{C.N}")
            print(f"{C.M}🔁 TUR {round_num}{C.N}")
            print(f"{C.M}{'═'*54}{C.N}")

            print(f"\n{C.Y}📦 Proxy test...{C.N}")
            raw = await test_proxies(all_proxies)
            smart = filter_by_block(raw)
            stats["proxy_ok"] = len(smart)
            proxy_pool.load(smart)
            print(f"\n{C.G}✅ {len(smart)}/{len(all_proxies)} benzersiz /24 (×{MAX_PER_24}){C.N}")

            if not smart:
                print(f"{C.R}❌ Proxy yok, 10s{C.N}")
                await asyncio.sleep(10); continue

            for idx, target in enumerate(targets):
                print(f"\n{C.C}[{idx+1}/{len(targets)}] 🎯 {C.W}{target}{C.N}")
                target_success = 0
                attempts = 0

                while target_success < TARGET_SUCCESS and attempts < TARGET_SUCCESS * 20:
                    attempts += 1
                    # Proxy havuzu tükendiyse erken çık
                    if proxy_pool.pick() is None:
                        print(f"   {C.Y}⚠️  Proxy havuzu tükendi{C.N}")
                        break

                    acc = await account_pool.get_live()
                    if not acc:
                        print(f"   {C.R}❌ Hesap yok{C.N}")
                        await asyncio.sleep(5); continue
                    nick, pw = acc

                    fres = await follow(nick, pw, target)
                    if fres == "ok":
                        stats["follow_new"] += 1
                        print(f"   {C.G}✅ [{C.W}{nick}{C.N}] follow OK{C.N}")
                    elif fres == "already":
                        stats["follow_already"] += 1
                        print(f"   {C.Y}ℹ️  [{C.W}{nick}{C.N}] zaten takip{C.N}")
                    elif fres == "auth_fail":
                        stats["account_dead"] += 1; continue
                    else:
                        stats["follow_fail"] += 1
                        print(f"   {C.R}❌ [{C.W}{nick}{C.N}] {fres}{C.N}")
                        continue

                    stories = await fetch_stories(target, nick, pw)
                    if not stories:
                        print(f"      {C.D}📷 story yok{C.N}")
                        target_success += 1
                        print(f"      {C.G}🎯 {target_success}/{TARGET_SUCCESS}{C.N}")
                        continue

                    print(f"      {C.C}📷 {len(stories)} story, like (proxy)...{C.N}")
                    ok, fail = await like_all(stories)
                    stats["like_ok"] += ok
                    stats["like_fail"] += fail
                    print(f"      {C.G}❤️  {ok} OK{C.N}  {C.R}{fail} FAIL{C.N}")
                    target_success += 1
                    print(f"      {C.G}🎯 {target_success}/{TARGET_SUCCESS}{C.N}")

                elapsed = time.time() - start
                total_p, used_p = proxy_pool.stats()
                print(f"\n{C.M}{'─'*54}{C.N}")
                print(f"   {C.G}Follow: {stats['follow_new']}{C.N} (+{stats['follow_already']} zaten)"
                      f" | {C.G}Like: {stats['like_ok']}{C.N} | {C.R}Fail: {stats['follow_fail']+stats['like_fail']}{C.N}")
                print(f"   {C.C}Proxy: {stats['proxy_ok']} ({used_p} kullanıldı) | Ölü: {stats['account_dead']}"
                      f" | {int(elapsed//60)}m{int(elapsed%60)}s{C.N}")
                print(f"{C.M}{'─'*54}{C.N}")

            await asyncio.sleep(2)

    except KeyboardInterrupt:
        elapsed = time.time() - start
        print(f"\n\n{C.M}{'═'*54}{C.N}🛑 DURDURULDU")
        print(f"   ✅ Follow: {stats['follow_new']} (+{stats['follow_already']} zaten)")
        print(f"   ❤️  Like: {stats['like_ok']}  ❌ Fail: {stats['follow_fail']+stats['like_fail']}")
        print(f"   📦 Proxy: {stats['proxy_ok']}  👤 Ölü: {stats['account_dead']}")
        print(f"   ⏱️  {int(elapsed//60)}m{int(elapsed%60)}s{C.N}")
    finally:
        if _tor_session and not _tor_session.closed:
            await _tor_session.close()

if __name__ == "__main__":
    asyncio.run(main())
