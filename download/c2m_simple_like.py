#!/usr/bin/env python3
# C2ME Simple Like - curl ile, DNS sorunsuz

import asyncio
import subprocess
import time, secrets, random, string, sys, json, hashlib

class C:
    R='\033[0;31m'; G='\033[0;32m'; Y='\033[1;33m'; M='\033[0;35m'
    C='\033[0;36m'; W='\033[1;37m'; D='\033[0;90m'; N='\033[0m'; BOLD='\033[1m'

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
    for _ in range(2):
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{target}|")
        url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
        try:
            result = await asyncio.to_thread(subprocess.run, [
                "curl", "-s", "--http2", "--max-time", "5", url,
                "-H", "User-Agent: Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)",
                "-H", "Accept-Encoding: gzip", "--compressed"
            ], capture_output=True, text=True, timeout=8)
            data = json.loads(result.stdout)
            stories = [s.get("story_id") for s in data.get("stories", [])]
            if stories:
                return stories
        except:
            pass
    return []

async def like_story(story_id, sem):
    async with sem:
        anon_nick, anon_pw = gen_anon()
        o = gen_o()
        ck = calc_checksum(f"{anon_nick}|{o}|{anon_pw}|{story_id}|")
        url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={anon_nick}&password={anon_pw}&o={o}&checksum={ck}"
        try:
            result = await asyncio.to_thread(subprocess.run, [
                "curl", "-s", "--http2", "--max-time", "10", "-X", "POST", url,
                "-H", "User-Agent: Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)",
                "-H", "content-length: 0",
                "-H", "Accept-Encoding: gzip", "--compressed"
            ], capture_output=True, text=True, timeout=15)
            if "err_ip_limit_reached" in result.stdout:
                return "IP_LIMIT"
            return '"status": "OK"' in result.stdout
        except:
            return False

async def main():
    PARALLEL = 3
    REPEAT = 10
    targets = []

    args = sys.argv[1:]
    i = 0
    while i < len(args):
        if args[i] == '-p' and i + 1 < len(args):
            PARALLEL = int(args[i + 1])
            i += 2
        elif args[i] == '-r' and i + 1 < len(args):
            REPEAT = int(args[i + 1])
            i += 2
        else:
            targets.append(args[i])
            i += 1

    if not targets:
        print("Kullanım: python3 c2m_simple_like.py [-p PARALLEL] [-r REPEAT] <hedef1> ...")
        sys.exit(1)

    print(f"{C.M}{C.BOLD}")
    print("╔══════════════════════════════════════════════════════╗")
    print("║       C2ME SIMPLE LIKE - CURL                        ║")
    print("╚══════════════════════════════════════════════════════╝")
    print(f"{C.N}")
    print(f"{C.C}🎯 Hedefler: {C.W}{', '.join(targets)}{C.N}")
    print(f"{C.C}🔄 Her hedef için {REPEAT} like{C.N}")
    print(f"{C.C}⚡ Paralel: {C.W}{PARALLEL}{C.N}")
    print(f"{C.C}🔄 Ctrl+C ile durdur{C.N}\n")

    start_time = time.time()
    total_like = 0
    total_fail = 0
    total_ip_limit = 0

    print(f"{C.Y}📸 Story'ler çekiliyor...{C.N}")
    stories_map = {}
    for target in targets:
        stories = await fetch_stories(target)
        stories_map[target] = stories
        status = f"{C.G}{len(stories)} story{C.N}" if stories else f"{C.D}story yok{C.N}"
        print(f"   {target}: {status}")

    print(f"\n{C.Y}❤️  Like'lar atılıyor (curl)...{C.N}")

    sem = asyncio.Semaphore(PARALLEL)
    tasks = []

    for target in targets:
        stories = stories_map.get(target, [])
        if not stories:
            continue
        for i in range(REPEAT):
            sid = stories[i % len(stories)]
            tasks.append(like_story(sid, sem))

    results = await asyncio.gather(*tasks, return_exceptions=True)

    for r in results:
        if r is True:
            total_like += 1
        elif r == "IP_LIMIT":
            total_ip_limit += 1
        else:
            total_fail += 1

    elapsed = time.time() - start_time
    print(f"\n{C.M}{'─'*58}{C.N}")
    print(f"{C.M}📊 SONUÇ{C.N}")
    print(f"{C.M}{'─'*58}{C.N}")
    print(f"   {C.G}✅ Like: {total_like}{C.N}")
    print(f"   {C.Y}⚠️  IP limiti: {total_ip_limit}{C.N}")
    print(f"   {C.R}❌ Fail: {total_fail}{C.N}")
    print(f"   {C.C}⏱️  Süre: {int(elapsed//60)}m {int(elapsed%60)}s{C.N}")
    if elapsed > 0:
        print(f"   {C.C}🚀 Hız: {total_like / elapsed:.1f} like/s{C.N}")
    print(f"{C.M}{'─'*58}{C.N}")

if __name__ == "__main__":
    asyncio.run(main())
