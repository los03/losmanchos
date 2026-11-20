#!/usr/bin/env python3
# C2ME Final - Hesap aç + Follow + Like

import asyncio
import aiohttp
import time, secrets, random, string, sys, json
from proxmint.aiohttp import RotatingProxy

# ─── Ayarlar ───
ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"
SUCCESS_FILE = "/data/data/com.termux/files/home/c2m_success.txt"
UA = 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'
PW = "asddsa03"

# ─── Yardımcılar ───
def calc_checksum(s):
    A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
    sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=32))

def parse_checksum(parts):
    return calc_checksum("|".join(parts) + "|")

# ─── Tek hesap işlemi ───
async def process_target(session, target, idx, total):
    """Bir hedef için hesap aç, follow et, story'leri beğen."""
    TS = int(time.time() * 1000) + idx
    U = f"user{TS}"
    E = f"test{TS}@test.com"
    D = secrets.token_hex(8)
    O = gen_o()
    CK = parse_checksum([D, E, O, PW, U])

    url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"
    headers = {'User-Agent': UA}

    try:
        async with session.post(url, headers=headers, timeout=25) as r:
            text = await r.text()

            if '"status": "OK"' not in text:
                return {"target": target, "status": "register_fail", "msg": text}

            # Follow
            O2 = gen_o()
            CK2 = parse_checksum([target, U, O2, PW])
            f_url = f"https://api.c2me.cc/b/follow?follow_nick={target}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
            follow_ok = False
            try:
                async with session.get(f_url, headers=headers, timeout=20) as fr:
                    f_text = await fr.text()
                    follow_ok = ('"status": "OK"' in f_text or 'already_following' in f_text)
            except:
                pass

            # Story'leri çek (get_user_info)
            stories = []
            O3 = gen_o()
            CK3 = parse_checksum(["48328", O3, PW, target])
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

            # Like'ları at
            liked = 0
            for story_id in stories:
                O4 = gen_o()
                CK4 = parse_checksum([U, O4, PW, str(story_id)])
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
                "target": target, "user": U, "follow": follow_ok,
                "stories": len(stories), "liked": liked, "status": "ok"
            }

    except Exception as e:
        return {"target": target, "status": "error", "msg": str(e)[:80]}

# ─── Ana akış ───
async def main():
    if len(sys.argv) < 2:
        print("Kullanım: python3 c2m_final.py <hedef1> [hedef2] [hedef3] ...")
        print("Örnek:   python3 c2m_final.py kpekegtmen ouraborusss")
        sys.exit(1)

    targets = sys.argv[1:]
    total_attempts = len(targets)

    print(f"════════════════════════════════════════════════════")
    print(f"🎯 Hedefler: {', '.join(targets)}")
    print(f"📊 Toplam deneme: {total_attempts}")
    print(f"════════════════════════════════════════════════════\n")

    headers = {'User-Agent': UA}

    async with aiohttp.ClientSession(middlewares=(RotatingProxy(),)) as session:
        success = 0
        register_fail = 0
        follow_fail = 0
        total_likes = 0

        for idx, target in enumerate(targets):
            print(f"\n[{idx+1}/{total_attempts}] 🎯 {target}")
            res = await process_target(session, target, idx, total_attempts)

            if res.get("status") == "ok":
                success += 1
                f_icon = "✅" if res["follow"] else "⚠️"
                print(f"   👤 Hesap: {res['user']}")
                print(f"   {f_icon} Follow: {'OK' if res['follow'] else 'FAIL'}")
                print(f"   📸 Story: {res['stories']} bulundu")
                print(f"   ❤️  Like: {res['liked']}/{res['stories']}")
                total_likes += res["liked"]
                if not res["follow"]:
                    follow_fail += 1
            elif res.get("status") == "register_fail":
                register_fail += 1
                print(f"   ❌ Register başarısız")
            else:
                register_fail += 1
                print(f"   ❌ Hata: {res.get('msg', '?')}")

            await asyncio.sleep(2)

    # ─── Özet ───
    print("\n════════════════════════════════════════════════════")
    print("📊 SONUÇ")
    print("════════════════════════════════════════════════════")
    print(f"   ✅ Başarılı:       {success}")
    print(f"   ❌ Register fail:  {register_fail}")
    print(f"   ⚠️  Follow fail:   {follow_fail}")
    print(f"   ❤️  Toplam like:   {total_likes}")
    print(f"   📈 Toplam hedef:   {total_attempts}")
    print("════════════════════════════════════════════════════")

if __name__ == "__main__":
    asyncio.run(main())
