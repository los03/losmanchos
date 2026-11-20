#!/usr/bin/env python3
"""C2ME Follow + Like - DÜZELTİLMİŞ (canlı hesapla story, doğru sıra)"""
import asyncio, aiohttp, time, secrets, random, string, sys, json, hashlib, subprocess, socket
from pathlib import Path
from aiohttp_socks import ProxyConnector

HOME = Path("/data/data/com.termux/files/home")
ACCOUNTS_FILE = HOME / "c2m_accounts.txt"
PROXIES_FILE  = HOME / "proxies_all.txt"
PW = "asddsa03"

SOCKS_PORTS   = ["127.0.0.1:9052", "127.0.0.1:9062", "127.0.0.1:9072", "127.0.0.1:9082"]
TOR_CTRL_PORT = 9053
TARGET_SUCCESS = 3
LIKE_CONCURRENCY = 3

UA_POOL = [
    'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)',
    'Connected2/3.394.1822300963 (samsung SM-S928B; Android 14; Scale/2.00)',
    'Connected2/3.394.1822300963 (Xiaomi 2312DRA50G; Android 14; Scale/2.75)',
    'Connected2/3.394.1822300963 (Google Pixel 8; Android 14; Scale/2.63)',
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

def gen_o(): return ''.join(random.choices(string.ascii_letters+string.digits, k=32))
def random_ua(): return random.choice(UA_POOL)
def random_socks(): return random.choice(SOCKS_PORTS)

# ─── Session pool ───
_sessions = {}
async def get_socks_session(socks):
    if socks not in _sessions or _sessions[socks].closed:
        connector = ProxyConnector.from_url(f"socks5://{socks}", limit=50)
        _sessions[socks] = aiohttp.ClientSession(
            connector=connector, timeout=aiohttp.ClientTimeout(total=20))
    return _sessions[socks]

async def close_all():
    for s in _sessions.values():
        if not s.closed: await s.close()

# ─── Tor ───
def tor_alive(port=None):
    p = port or SOCKS_PORTS[0]
    try:
        r = subprocess.run(["curl","-s","--max-time","5","--socks5",p,
                            "https://api.ipify.org"],
                           capture_output=True, text=True, timeout=8)
        return r.returncode==0 and len(r.stdout.strip())>5
    except: return False

def start_tor():
    try:
        subprocess.Popen(["tor","--SocksPort","9052","--SocksPort","9062",
                          "--SocksPort","9072","--SocksPort","9082",
                          "--ControlPort",str(TOR_CTRL_PORT)],
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    except: return False
    for _ in range(30):
        time.sleep(1)
        if tor_alive(): return True
    return False

def ensure_tor():
    if tor_alive(): return True
    print(f"{C.Y}🔧 Tor başlatılıyor...{C.N}")
    if start_tor(): print(f"{C.G}✅ Tor hazır{C.N}"); return True
    print(f"{C.R}❌ Tor başlatılamadı{C.N}"); return False

def tor_newnym():
    try:
        s=socket.socket(); s.settimeout(5)
        s.connect(('127.0.0.1',TOR_CTRL_PORT))
        s.send(b'AUTHENTICATE\r\nSIGNAL NEWNYM\r\nQUIT\r\n'); s.close()
        return True
    except: return False

# ─── Hesap cache ───
_account_cache = {}

async def test_account(nick, pw, socks):
    if nick in _account_cache: return _account_cache[nick]
    o=gen_o(); ck=calc_checksum(f"{nick}|{o}|{pw}|")
    url=(f"https://api.c2me.cc/b/get_me_bio_with_idle?"
         f"nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        s = await get_socks_session(socks)
        async with s.get(url, headers={"User-Agent":random_ua()}) as r:
            txt = await r.text()
            ok = '"nick"' in txt
    except: ok = False
    _account_cache[nick]=ok
    return ok

# ─── Story çekme (CANLI HESAPLA!) ───
async def fetch_stories(target, nick, pw, socks):
    o=gen_o(); ck=calc_checksum(f"{nick}|{o}|{pw}|{target}|")
    url=(f"https://api.c2me.cc/b/get_user_info?user={target}"
         f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        s = await get_socks_session(socks)
        async with s.get(url, headers={"User-Agent":random_ua()}) as r:
            data = await r.json(content_type=None)
            return [str(x.get("story_id")) for x in data.get("stories",[])]
    except Exception as e:
        print(f"   {C.D}story err: {e}{C.N}")
        return []

# ─── Follow (err_already_following = BAŞARI) ───
async def follow(nick, pw, target, proxy):
    o=gen_o(); ck=calc_checksum(f"{target}|{nick}|{o}|{pw}|")
    url=(f"https://api.c2me.cc/b/follow?follow_nick={target}"
         f"&nick={nick}&password={pw}&o={o}&checksum={ck}")
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=15)) as s:
            async with s.get(url, proxy=f"http://{proxy}",
                             headers={"User-Agent":random_ua()}) as r:
                txt = await r.text()
                if '"status": "OK"' in txt:
                    return "ok"
                if 'already_following' in txt:
                    return "already"
                if 'err_authentication' in txt or 'err_invalid' in txt:
                    return "auth_fail"
                if 'err_ip_limit' in txt:
                    return "ip_limit"
                return f"fail:{txt[:60]}"
    except Exception as e:
        return f"err:{type(e).__name__}"

# ─── Like ───
async def like_story(story_id, socks, max_retries=3):
    for attempt in range(max_retries):
        # Like hâlâ anonim (like spam için) — ama artık story_id VAR
        anon_pw = secrets.token_hex(20)
        anon_nick = "anon-" + hashlib.sha256(anon_pw.encode()).hexdigest()[:15]
        o=gen_o(); ck=calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
        url=(f"https://api.c2me.cc/b/like_story?story_id={story_id}"
             f"&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}")
        try:
            s = await get_socks_session(socks)
            async with s.post(url,
                              headers={"User-Agent":random_ua()}) as r:
                txt = await r.text()
            if '"status": "OK"' in txt: return True
            if 'already_liked' in txt: return True
            if 'err_ip_limit_reached' in txt or 'err_authentication' in txt:
                tor_newnym(); await asyncio.sleep(2); continue
            return False
        except Exception as e:
            return False
    return False

async def like_all(story_ids, socks):
    sem = asyncio.Semaphore(LIKE_CONCURRENCY)
    async def one(sid):
        async with sem:
            return sid, await like_story(sid, socks)
    return await asyncio.gather(*[one(s) for s in story_ids])

# ─── Proxy test ───
async def check_proxy(proxy):
    try:
        async with aiohttp.ClientSession(
                timeout=aiohttp.ClientTimeout(total=4)) as s:
            async with s.get("https://api.ipify.org",
                             proxy=f"http://{proxy}",
                             headers={"User-Agent":random_ua()}) as r:
                ip=(await r.text()).strip()
                return (proxy, ip) if ip and len(ip)>5 else None
    except: return None

async def test_proxies(proxies):
    sem = asyncio.Semaphore(50)
    async def one(p):
        async with sem: return await check_proxy(p)
    res = await asyncio.gather(*[one(p) for p in proxies])
    return [r for r in res if r]

# ─── Ana ───
async def main():
    if len(sys.argv) < 2:
        print(f"{C.Y}Kullanım: python3 c2me_hizli.py <hedef1> [hedef2]...{C.N}"); sys.exit(1)
    targets = sys.argv[1:]

    if not ensure_tor():
        print(f"{C.R}❌ Tor yok{C.N}"); sys.exit(1)

    try:
        all_accounts=[l.strip() for l in open(ACCOUNTS_FILE)
                      if '|' in l and not l.startswith('#')]
        proxies=[l.strip() for l in open(PROXIES_FILE) if l.strip()]
    except Exception as e:
        print(f"{C.R}❌ Dosya: {e}{C.N}"); sys.exit(1)

    random.shuffle(all_accounts)
    account_idx = 0

    print(f"\n{C.M}{C.BOLD}╔════════════════════════════════════════════╗")
    print(f"║  C2ME Follow + Like (DÜZELTİLMİŞ)         ║")
    print(f"╚════════════════════════════════════════════╝{C.N}")
    print(f"{C.C}🎯 {', '.join(targets)}{C.N}")
    print(f"{C.C}📦 Proxy: {len(proxies)} | 👤 Hesap: {len(all_accounts)}{C.N}\n")

    stats={"follow_ok":0,"follow_already":0,"like":0,"like_fail":0,
           "follow_fail":0,"proxy_ok":0,"account_dead":0}
    start=time.time()

    try:
        round_num = 0
        while True:
            round_num += 1
            print(f"\n{C.M}{'═'*52}{C.N}")
            print(f"{C.M}🔁 TUR {round_num}{C.N}")
            print(f"{C.M}{'═'*52}{C.N}")

            # Proxy'leri test et
            print(f"\n{C.Y}📦 Proxy test...{C.N}")
            working_proxies = await test_proxies(proxies)
            stats["proxy_ok"] = len(working_proxies)
            print(f"{C.G}✅ {len(working_proxies)}/{len(proxies)} çalışıyor{C.N}")

            if not working_proxies:
                print(f"{C.R}❌ Çalışan proxy yok, 10s bekle{C.N}")
                await asyncio.sleep(10); continue

            for idx, target in enumerate(targets):
                print(f"\n{C.C}[{idx+1}/{len(targets)}] 🎯 {C.W}{target}{C.N}")
                target_success = 0

                for proxy_addr, ip in working_proxies:
                    if target_success >= TARGET_SUCCESS: break

                    # 1) Canlı hesap bul
                    account = account_pw = None
                    socks_for_acc = None
                    for _ in range(min(30, len(all_accounts))):
                        if account_idx >= len(all_accounts): account_idx = 0
                        cand = all_accounts[account_idx]; account_idx += 1
                        parts = cand.split('|')
                        if len(parts) < 2: continue
                        nick, pw = parts[0], parts[1]
                        socks_for_acc = SOCKS_PORTS[account_idx % len(SOCKS_PORTS)]
                        if await test_account(nick, pw, socks_for_acc):
                            account, account_pw = nick, pw
                            break
                        stats["account_dead"] += 1

                    if not account:
                        print(f"   {C.R}❌ Canlı hesap yok{C.N}")
                        continue

                    print(f"   {C.G}✅ {proxy_addr}{C.N} {C.D}({ip}){C.N} [{C.W}{account}{C.N}]")

                    # 2) Follow
                    f_result = await follow(account, account_pw, target, proxy_addr)
                    if f_result == "ok":
                        stats["follow_ok"] += 1
                        print(f"      {C.G}✅ Follow OK{C.N}")
                    elif f_result == "already":
                        stats["follow_already"] += 1
                        print(f"      {C.Y}ℹ️  Zaten takip ediyor{C.N}")
                    else:
                        stats["follow_fail"] += 1
                        print(f"      {C.R}❌ Follow fail: {f_result}{C.N}")
                        continue

                    # 3) Story çek — CANLI HESAPLA, follow'dan SONRA
                    stories = await fetch_stories(target, account, account_pw, socks_for_acc)
                    if not stories:
                        print(f"      {C.D}📷 story yok{C.N}")
                        target_success += 1  # follow başarılı sayılır
                        print(f"      {C.G}🎯 {target}: {target_success}/{TARGET_SUCCESS}{C.N}")
                        continue

                    print(f"      {C.C}📷 {len(stories)} story bulundu{C.N}")

                    # 4) Like'lar (paralel, farklı Tor portları)
                    like_socks = SOCKS_PORTS[target_success % len(SOCKS_PORTS)]
                    results = await like_all(stories, like_socks)
                    ok_count = sum(1 for _, ok in results if ok)
                    stats["like"] += ok_count
                    stats["like_fail"] += (len(results) - ok_count)
                    for sid, ok in results:
                        if ok: print(f"         {C.G}❤️  {sid}{C.N}")
                        else:  print(f"         {C.R}❤️  {sid} FAIL{C.N}")

                    target_success += 1
                    print(f"      {C.G}🎯 {target}: {target_success}/{TARGET_SUCCESS}{C.N}")

                elapsed = time.time() - start
                print(f"\n{C.M}{'─'*52}{C.N}")
                print(f"   {C.G}✅ Follow: {stats['follow_ok']} (+{stats['follow_already']} zaten)"
                      f"  ❤️ Like: {stats['like']}  ❌ Fail: {stats['follow_fail']}+{stats['like_fail']}{C.N}")
                print(f"   {C.C}📦 Proxy: {stats['proxy_ok']}  👤 Ölü: {stats['account_dead']}"
                      f"  ⏱️ {int(elapsed//60)}m{int(elapsed%60)}s{C.N}")
                print(f"{C.M}{'─'*52}{C.N}")

            await asyncio.sleep(2)

    except KeyboardInterrupt:
        elapsed = time.time() - start
        print(f"\n\n{C.M}{'═'*52}{C.N}🛑 DURDURULDU")
        print(f"   ✅ Follow: {stats['follow_ok']} (+{stats['follow_already']} zaten)")
        print(f"   ❤️ Like: {stats['like']}  ❌ Fail: {stats['follow_fail']}+{stats['like_fail']}")
        print(f"   👤 Ölü hesap: {stats['account_dead']}  📦 Proxy: {stats['proxy_ok']}")
        print(f"   ⏱️ {int(elapsed//60)}m{int(elapsed%60)}s{C.N}")
    finally:
        await close_all()

if __name__ == "__main__":
    asyncio.run(main())
