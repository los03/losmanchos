import asyncio
import aiohttp
import time, secrets, random, string
from proxmint.aiohttp import RotatingProxy

TARGET = "kpekegtmen"
PW = "asddsa03"
MAX = 20
ACCOUNTS_FILE = "/data/data/com.termux/files/home/c2m_accounts.txt"

def calc_checksum(s):
    A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
    sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
    h = 0x1865
    for ch in (s + sb).encode('utf-8'):
        h = (h * A + ch + OFF) & M
    return str(h)

def gen_o():
    return ''.join(random.choices(string.ascii_letters + string.digits, k=32))

async def main():
    headers = {'User-Agent': 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'}

    success = 0
    failed = 0

    async with aiohttp.ClientSession(middlewares=(RotatingProxy(),)) as session:
        for i in range(MAX):
            TS = int(time.time() * 1000)
            U = f"user{TS}"
            E = f"test{TS}@test.com"
            D = secrets.token_hex(8)
            O = gen_o()
            CK = calc_checksum(f"{D}|{E}|{O}|{PW}|{U}|")

            url = f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}"

            try:
                async with session.post(url, headers=headers, timeout=20) as r:
                    text = await r.text()

                    if '"status": "OK"' in text:
                        # Follow
                        O2 = gen_o()
                        CK2 = calc_checksum(f"{TARGET}|{U}|{O2}|{PW}|")
                        f_url = f"https://api.c2me.cc/b/follow?follow_nick={TARGET}&nick={U}&password={PW}&o={O2}&checksum={CK2}"
                        async with session.get(f_url, headers=headers, timeout=20) as fr:
                            f_text = await fr.text()

                        if '"status": "OK"' in f_text or 'already_following' in f_text:
                            success += 1
                            print(f"✅ [{i+1}/{MAX}] {U} → {TARGET}")
                            with open(ACCOUNTS_FILE, "a") as f:
                                f.write(f"{U}|{PW}\n")
                        else:
                            failed += 1
                            print(f"⚠️  [{i+1}/{MAX}] {U} register OK ama follow: {f_text}")
                    else:
                        failed += 1
                        print(f"❌ [{i+1}/{MAX}] {text}")
            except Exception as e:
                failed += 1
                print(f"❌ [{i+1}/{MAX}] Hata: {str(e)[:60]}")

            await asyncio.sleep(2)

    print("")
    print("════════════════════════════════════════")
    print(f"📊 SONUÇ")
    print(f"   ✅ Başarılı:  {success}")
    print(f"   ❌ Başarısız: {failed}")
    print(f"   📈 Toplam:    {MAX}")
    print("════════════════════════════════════════")

asyncio.run(main())
