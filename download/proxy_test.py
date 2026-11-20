import requests
import concurrent.futures

# Proxy listesi
proxies_list = requests.get(
    "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=all"
).text.strip().split('\n')[:20]

# C2ME register bilgileri
import time, secrets, random, string, hashlib

TS = int(time.time())
U = f"user{TS}"
E = f"test{TS}@test.com"
D = secrets.token_hex(8)
PW = "asddsa03"
O = ''.join(random.choices(string.ascii_letters + string.digits, k=32))

# Checksum
A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = f"{D}|{E}|{O}|{PW}|{U}|"
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
CK = str(h)

print(f"Hesap: {U}")
print(f"Proxy sayısı: {len(proxies_list)}")
print("")

def test_proxy(proxy):
    try:
        proxies = {'http': f'http://{proxy}', 'https': f'http://{proxy}'}
        r = requests.post(
            f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}",
            headers={'User-Agent': 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'},
            proxies=proxies, timeout=8
        )
        return proxy, r.text
    except:
        return proxy, None

with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
    results = list(executor.map(test_proxy, proxies_list))

for proxy, result in results:
    if result and '"status": "OK"' in result:
        print(f"✅ {proxy}: {result}")
    elif result:
        print(f"⚠️  {proxy}: {result[:50]}")
