"""Redis YALNIZ uyandırma sinyali: worker boşta uyumak yerine bekler, yeni görevde anında uyanır.
Doğruluk kaynağı DB'dir (Redis düşerse sistem çalışmaya devam eder, sadece yoklama aralığına döner)."""
class RedisSignal:
    def __init__(self, client, key="aegis:wake"): self.r, self.key = client, key
    def notify(self):
        try: self.r.lpush(self.key, "1"); self.r.ltrim(self.key, 0, 99)
        except Exception: pass
    def wait(self, timeout):
        self.r.blpop(self.key, timeout=max(1, int(timeout)))
