import requests
import concurrent.futures
import time, secrets, random, string

# Birden fazla kaynaktan proxy topla
proxy_sources = [
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
    "https://raw.githubusercontent.com/clarketm/proxy-list/master/proxy-list-raw.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/http.txt",
    "https://api.proxyscrape.com/v2/?request=getproxies&protocol=http&timeout=5000&country=all&ssl=all&anonymity=all"
]

proxies_list = []
for url in proxy_sources:
    try:
        r = requests.get(url, timeout=5)
        proxies_list.extend(r.text.strip().split('\n')[:10])
    except:
        pass

proxies_list = list(set(proxies_list))[:30]
print(f"Toplam proxy: {len(proxies_list)}")

# C2ME register bilgileri
TS = int(time.time())
U = f"user{TS}"
E = f"test{TS}@test.com"
D = secrets.token_hex(8)
PW = "asddsa03"
O = ''.join(random.choices(string.ascii_letters + string.digits, k=32))

A = 0x1003F; OFF = 0x93; M = (1 << 60) - 1
sb = '15CSD8J1B15A41MAS7D10UPM3G1T5'
s = f"{D}|{E}|{O}|{PW}|{U}|"
h = 0x1865
for ch in (s + sb).encode('utf-8'):
    h = (h * A + ch + OFF) & M
CK = str(h)

def test_proxy(proxy):
    proxy = proxy.strip()
    if not proxy or ':' not in proxy:
        return None
    try:
        proxies = {'http': f'http://{proxy}', 'https': f'http://{proxy}'}
        # Önce IP test
        ip_r = requests.get('https://api.ipify.org', proxies=proxies, timeout=5)
        ip = ip_r.text.strip()
        if not ip:
            return None
        # Register
        r = requests.post(
            f"https://api.c2me.cc/b/register?password={PW}&device_id={D}&checksum={CK}&email={E}&username={U}&o={O}",
            headers={'User-Agent': 'Connected2/3.394.1822300963 (samsung SM-S931B; Android 17; Scale/2.00)'},
            proxies=proxies, timeout=10
        )
        return (proxy, ip, r.text)
    except:
        return None

with concurrent.futures.ThreadPoolExecutor(max_workers=20) as executor:
    results = [r for r in executor.map(test_proxy, proxies_list) if r]

print(f"Çalışan proxy: {len(results)}")
print("")

for proxy, ip, result in results:
    if '"status": "OK"' in result:
        print(f"✅✅✅ {proxy} (IP: {ip}): {result}")
        print(f"\nHesap: {U}")
        print(f"Şifre: {PW}")
        break
    else:
        print(f"⚠️  {proxy} (IP: {ip}): {result[:80]}")
