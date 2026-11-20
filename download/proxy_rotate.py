from proxyspin import ProxyPool
from proxyspin.requests_adapter import RotatingSession

# Proxy dosyasından havuz oluştur
pool = ProxyPool.from_file("proxies.txt")
session = RotatingSession(pool)

# Her istek farklı proxy üzerinden gider
print(session.get("https://api.ipify.org").text)
