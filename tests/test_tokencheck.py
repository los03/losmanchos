"""agent/tokencheck + autopilot venue/token korumalari."""
import agent.client as client
from agent import autopilot, tokencheck


def test_classify():
    assert tokencheck.classify("DeepSeek token geçersiz veya süresi dolmuş (INVALID_TOKEN).") == "invalid"
    assert tokencheck.classify("Oturum oluşturma hatası: x (code=40003)") == "invalid"
    assert tokencheck.classify("Oturum oluşturma ağ hatası: timeout") == "other"


def test_check_invalid_ok_other(monkeypatch):
    class Bad:
        def create_session(self):
            raise client.DeepSeekError("DeepSeek token geçersiz veya süresi dolmuş (INVALID_TOKEN).")

    class Net:
        def create_session(self):
            raise client.DeepSeekError("Oturum oluşturma ağ hatası: x")

    class Good:
        def create_session(self):
            return "sid"

    for cls, want in ((Bad, "invalid"), (Net, "other"), (Good, "ok")):
        monkeypatch.setattr(client, "DeepSeekClient", cls)
        assert tokencheck.check()[0] == want


def test_main_cikis_kodlari(monkeypatch):
    for st, rc in (("ok", 0), ("invalid", 3), ("other", 4)):
        monkeypatch.setattr(tokencheck, "check", lambda st=st: (st, ""))
        assert tokencheck.main() == rc


def test_wrong_venue():
    t = {"text": "ajan:termux: kamerayı aç ve fotoğraf çek"}
    assert autopilot._wrong_venue(t, "actions") is True
    assert autopilot._wrong_venue(t, "termux-host-1") is False
    assert autopilot._wrong_venue({"text": "[analiz] testsiz modül"}, "actions") is False


def test_token_dead():
    assert autopilot._token_dead("❌ Oturum açılamadı: ... (INVALID_TOKEN). state/token")
    assert not autopilot._token_dead("başka hata")
