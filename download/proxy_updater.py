import requests

# Çoklu GitHub kaynakları
sources = [
    "https://raw.githubusercontent.com/proxifly/free-proxy-list/main/proxies/all/data.txt",
    "https://cdn.jsdelivr.net/gh/proxyscrape/free-proxy-list@main/proxies/all/data.txt",
    "https://raw.githubusercontent.com/monosans/proxy-list/main/proxies/all.txt",
    "https://raw.githubusercontent.com/TheSpeedX/PROXY-List/master/http.txt",
]

all_proxies = set()
for url in sources:
    try:
        print(f"Çekiliyor: {url.split('/')[-3]}")
        r = requests.get(url, timeout=15)
        for line in r.text.splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                if "://" in line:
                    proto, addr = line.split("://", 1)
                    if proto == "http":
                        all_proxies.add(addr)
                else:
                    all_proxies.add(line)
    except Exception as e:
        print(f"  Hata: {e}")

with open("/data/data/com.termux/files/home/proxies_all.txt", "w") as f:
    for p in sorted(all_proxies):
        f.write(p + "\n")

print(f"\n✅ Toplam {len(all_proxies)} proxy kaydedildi")
