"""Oturum özetleme: eşikte özetler, belleğe yazar, yeni oturum açar."""
from agent.compaction import Compactor, summarize_history


class FakeClient:
    def __init__(self, reply="- kullanıcı testphp taradı\n- SQLi bulundu"):
        self.reply = reply; self.session_id = "eski"; self.new_sessions = 0
    def complete(self, prompt, system_prompt="", task_type="chat"):
        yield self.reply
    def create_session(self):
        self.session_id = "yeni"; self.new_sessions += 1; return self.session_id


class FakeMemory:
    def __init__(self): self.facts = []
    def add_fact(self, t): self.facts.append(t)


def test_esikte_tetiklenir():
    c = Compactor(threshold=3)
    assert c.tick() is False
    assert c.tick() is False
    assert c.tick() is True      # 3. turda


def test_compact_ozetler_bellek_ve_yeni_oturum():
    c = Compactor(threshold=3)
    cl, mem = FakeClient(), FakeMemory()
    out = c.compact(cl, mem, "Kullanıcı: tara\nAsistan: taradım")
    assert "SQLi" in out
    assert any("OTURUM ÖZETİ" in f for f in mem.facts)
    assert cl.session_id == "yeni" and cl.new_sessions == 1
    assert c.turns == 0          # sayaç sıfırlandı


def test_bos_gecmis_ozet_yok():
    c = Compactor()
    cl, mem = FakeClient(), FakeMemory()
    assert c.compact(cl, mem, "") == "" and mem.facts == []


def test_json_ozet_reddedilir():
    c = Compactor()
    cl = FakeClient(reply='{"domain": "x", "steps": []}')
    mem = FakeMemory()
    assert c.compact(cl, mem, "bir şeyler") == "" and mem.facts == []


def test_summarize_hata_bos_doner():
    class Boom:
        def complete(self, *a, **k):
            raise OSError("ağ")
            yield
    assert summarize_history(Boom(), "x") == ""


def test_should_compact_butce_asiminda():
    c = Compactor(threshold=100, char_budget=50)   # tur eşiği yüksek
    assert c.should_compact("x" * 60) is True       # bütçe aşıldı -> sıkıştır
    c2 = Compactor(threshold=100, char_budget=50)
    assert c2.should_compact("kısa") is False        # ne tur ne bütçe


def test_should_compact_tur_esiginde():
    c = Compactor(threshold=3, char_budget=99999)   # min 3'e zorlanır
    assert c.should_compact("x") is False
    assert c.should_compact("x") is False
    assert c.should_compact("x") is True             # 3. turda
