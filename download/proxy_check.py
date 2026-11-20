import requests
import concurrent.futures
import time
import sys

with open("/data/data/com.termux/files/home/proxies_all.txt") as f:
    proxies = [l.strip() for l in f if l.strip()]

total = len(proxies)
print(f"Test edilecek: {total} proxy")
print("")

def check(proxy):
    try:
        r = requests.get('https://api.ipify.org',
            proxies={'http': f'http://{proxy}', 'https': f'http://{proxy}'},
            timeout=4)
        ip = r.text.strip()
        if ip and len(ip) > 5:
            return (proxy, ip)
    except:
        pass
    return None

# Progress bar
def progress_bar(done, total, width=40):
    percent = done / total
    filled = int(width * percent)
    bar = "█" * filled + "░" * (width - filled)
    elapsed = time.time() - start_time
    if done > 0:
        eta = (elapsed / done) * (total - done)
        eta_str = f"{int(eta//60)}m {int(eta%60)}s"
    else:
        eta_str = "?"
    sys.stdout.write(f"\r  [{bar}] {done}/{total} ({percent*100:.1f}%) | {eta_str} kaldi")
    sys.stdout.flush()

# Paralel test
results = []
start_time = time.time()
done = 0
last_update = 0

with concurrent.futures.ThreadPoolExecutor(max_workers=50) as ex:
    futures = {ex.submit(check, p): p for p in proxies}
    for future in concurrent.futures.as_completed(futures):
        done += 1
        r = future.result()
        if r:
            results.append(r)
            # Bulunan proxy'yi hemen göster
            sys.stdout.write(f"\r{' '*80}\r")
            print(f"  ✅ {r[0]} → {r[1]} (toplam: {len(results)})")
            sys.stdout.write(f"\r  [{('█'*int(40*done/total))}{('░'*(40-int(40*done/total)))}] {done}/{total} ({done/total*100:.1f}%)")
            sys.stdout.flush()
        else:
            # Her 50'de bir güncelle
            if done - last_update >= 50 or done == total:
                last_update = done
                progress_bar(done, total)

print("")
print("")
print(f"✅ Çalışan proxy: {len(results)}")
print("")

with open("/data/data/com.termux/files/home/working_proxies.txt", "w") as f:
    for proxy, ip in results:
        f.write(f"{proxy}\n")

print(f"💾 working_proxies.txt kaydedildi ({len(results)} proxy)")
