#!/usr/bin/env python3
# C2ME Final v2 - Her hedef için 3 deneme

import asyncio
import aiohttp
import time, secrets, random, string, sys, json
from proxmint.aiohttp import RotatingProxy

ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
SUCCESS_FILE = "/data/data/com.termux/files/home/c2m_success.txt"
UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
PW = "asddsa03"

def calc_checksum(s):
    A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
    sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=32))

async def try_target(session, target):
    """Bir hedef için tek deneme."""
    TS = int(time.time() * 1000) + random.randint(0, 9999)
    U = f"user{TS}"
    E = f"test{TS}@test.com"
    D = secrets.token_hex(8)
    O = gen_o()
    CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")
    headers = {'User-Agent': UA}

    url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"

    try:
        async with session.post(url, headers=headers, timeout=25) as r:
            text = await r.text()

            if '"status": "OK"' not in text:
                return None

            # Follow
            O2 = gen_o()
            CK2 = calc_checksum(f"{target}|{U}|{O2}|{PW}|")
            f_url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
            follow_ok = False
            try:
                async with session.get(f_url, headers=headers, timeout=20) as fr:
                    f_text = await fr.text()
                    follow_ok = ('"status": "OK"' in f_text or 'already_following' in f_text)
            except:
                pass

            # Story'ler
            stories = []
            O3 = gen_o()
            CK3 = calc_checksum(f"48328|{O3}|{PW}|{target}|")
            u_url = f"https://api.c2me.cc/b/get_user_info?user={target}&nick=48328&password={PW}&o={O3}&checksum={CK3}"
            try:
                async with session.get(u_url, headers=headers, timeout=15) as ur:
                    u_text = await ur.text()
                    try:
                        data = json.loads(u_text)
                        for s in data.get("stories", []):
                            stories.append(s.get("story_id"))
                    except:
                        pass
            except:
                pass

            # Like
            liked = 0
            for story_id in stories:
                O4 = gen_o()
                CK4 = calc_checksum(f"{U}|{O4}|{PW}|{story_id}|")
                l_url = f"https://api.c2me.cc/b/like_story?story_id={story_id}&nick={U}&password={PW}&o={O4}&checksum={CK4}"
                try:
                    async with session.post(l_url, headers=headers, timeout=15) as lr:
                        l_text = await lr.text()
                        if '"status": "OK"' in l_text:
                            liked += 1
                except:
                    pass
                await asyncio.sleep(0.5)

            # Kaydet
            with open(ACCOUNTS_FILE, "a") as f:
                f.write(f"{U}|{PW}\n")
            with open(SUCCESS_FILE, "a") as f:
                f.write(f"{U}|{PW}|{target}|{liked}\n")

            return {
                "user": U, "follow": follow_ok,
                "stories": len(stories), "liked": liked
            }

    except Exception as e:
        return None

async def main():
    if len(sys.argv) < 2:
        print("Kullanım: python3 c2m_final_v2.py <hedef1> [hedef2] ...")
        sys.exit(1)

    targets = sys.argv[1:]
    MAX_RETRY = 3

    print(f"════════════════════════════════════════════════════")
    print(f"🎯 Hedefler: {', '.join(targets)}")
    print(f"🔄 Her hedef için max {MAX_RETRY} deneme")
    print(f"════════════════════════════════════════════════════\n")

    headers = {'User-Agent': UA}
    success = 0
    fail = 0
    total_likes = 0

    async with aiohttp.ClientSession(middlewares=(RotatingProxy(),)) as session:
        for idx, target in enumerate(targets):
            print(f"\n[{idx+1}/{len(targets)}] 🎯 {target}")
            result = None

            for attempt in range(1, MAX_RETRY + 1):
                print(f"   🔄 Deneme {attempt}/{MAX_RETRY}...")
                result = await try_target(session, target)
                if result:
                    break
                await asyncio.sleep(2)

            if result:
                success += 1
                f_icon = "✅" if result["follow"] else "⚠️"
                print(f"   👤 Hesap: {result['user']}")
                print(f"   {f_icon} Follow: {'OK' if result['follow'] else 'FAIL'}")
                print(f"   📸 Story: {result['stories']} | ❤️  Like: {result['liked']}")
                total_likes += result["liked"]
            else:
                fail += 1
                print(f"   ❌ {MAX_RETRY} denemede başarısız")

            await asyncio.sleep(2)

    print("\n════════════════════════════════════════════════════")
    print("📊 SONUÇ")
    print("════════════════════════════════════════════════════")
    print(f"   ✅ Başarılı:      {success}")
    print(f"   ❌ Başarısız:     {fail}")
    print(f"   ❤️  Toplam like:  {total_likes}")
    print(f"   📈 Toplam hedef:  {len(targets)}")
    print("════════════════════════════════════════════════════")

if __name__ == "__main__":
    asyncio.run(main())
