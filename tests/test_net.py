"""İnternet kopması yönetimi: hata tanıma + bekle-yeniden dene.
Kapı tools/net.py yamasında test_net.py'yi değil ama güvenli; burada mantık testi."""
import tools.net as net


def test_net_hatasi_taninir():
    assert net.looks_like_net_error("[Errno 104] Connection reset by peer")
    assert net.looks_like_net_error("No address associated with hostname")
    assert net.looks_like_net_error("Max retries exceeded")
    # kota/yetki ağ hatası DEĞİL -> beklememeli
    assert not net.looks_like_net_error("401 Unauthorized")
    assert not net.looks_like_net_error("İçerik çok uzun")


def test_wait_online_gelince_doner(monkeypatch):
    calls = {"n": 0}
    def fake_online(timeout=3):
        calls["n"] += 1
        return calls["n"] >= 3      # 3. denemede gelir
    monkeypatch.setattr(net, "is_online", fake_online)
    monkeypatch.setattr(net.__dict__["time"] if "time" in net.__dict__ else __import__("time"), "sleep", lambda s: None)
    import time as _t; monkeypatch.setattr(_t, "sleep", lambda s: None)
    msgs = []
    assert net.wait_online(max_wait=60, on_status=msgs.append) is True
    assert any("bekleniyor" in m for m in msgs)


def test_wait_online_gelmezse_false(monkeypatch):
    monkeypatch.setattr(net, "is_online", lambda timeout=3: False)
    import time as _t; monkeypatch.setattr(_t, "sleep", lambda s: None)
    assert net.wait_online(max_wait=5) is False


def test_method_ask_net_kopunca_bekler(monkeypatch):
    """_ask ağ hatası alınca wait_online çağırır, gelince yeniden dener."""
    from agent.method import MethodRunner
    import tools.net as _net

    class FlakyClient:
        def __init__(self): self.n = 0
        def complete(self, prompt, task_type="chat"):
            self.n += 1
            if self.n == 1:
                raise OSError("[Errno 104] Connection reset by peer")
            yield "CEVAP"

    monkeypatch.setattr(_net, "is_online", lambda timeout=3: False)   # kopuk görün
    monkeypatch.setattr(_net, "wait_online", lambda max_wait=120, on_status=None: True)
    r = MethodRunner(client=FlakyClient(), expertise={"steps": []}, task="t")
    assert r._ask("soru") == "CEVAP"     # bekledi ve yeniden deneyip aldı
