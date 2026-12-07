"""7/24 worker: sınırlı döngü, hata yutmaz-kaydeder, kill switch'e saygılı, durdurulabilir."""
import time, threading
def run(orch, sched=None, interval=1.0, max_iterations=None, stop=None, sleep=time.sleep):
    stop = stop or threading.Event(); i = 0; errors = 0
    while not stop.is_set() and (max_iterations is None or i < max_iterations):
        i += 1
        try:
            if sched and not orch.kill.is_active(): sched.tick()
            did = orch.run_once(); errors = 0
        except Exception as e:  # döngü ölmesin; art arda hatada bekleme artar (üst sınır 60 sn)
            errors += 1; orch.audit.append("worker", "loop.error", {"err": str(e)[:200]}); did = None
        if did is None: sleep(min(interval * (2 ** errors), 60) if errors else interval)
    return i
