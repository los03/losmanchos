import json
from agent import learn
from agent.learn import Learner, bm25, parse_json


class FakeClient:
    """Prompt içeriğine göre kurgulu cevap verir; çağrıları kaydeder."""
    def __init__(self, critic_ready=(False, True)):
        self.calls, self.critic = [], list(critic_ready)

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        self.calls.append(prompt)
        if "soracağın sorular" in prompt:
            yield json.dumps(["IDOR nedir ve nasıl doğrulanır?", "JWT alg none nasıl çalışır?"])
        elif "SORU:" in prompt:
            yield "## Kavram\n" + "Nesne erişim kontrolü eksik olunca başka kullanıcının kaydı okunur. " * 3
        elif "ELEŞTİRMEN" in prompt:
            ready = self.critic.pop(0) if self.critic else True
            yield json.dumps({"ready": ready, "gaps": [] if ready else ["Yetki modeli nasıl bozulur?"],
                              "cheapest_test": "Başka kullanıcının id'siyle aynı isteği at"})
        elif "geriye bak" in prompt:
            yield json.dumps([{"principle": "Sunucu yetkiyi istemci id'sinden çıkarıyorsa ardışık id denemesi ilk testtir",
                               "when": "REST API'de sayısal nesne id'si varken", "evidence": "adım 3", "confidence": 0.7}])
        else:
            yield ""


def mk(tmp_path, **kw):
    return Learner(FakeClient(**kw), base=tmp_path, search=lambda q: [("Başlık", "http://x/y")],
                   fetch=lambda u: "kaynak metin " * 40)


def test_parse_json_ve_bm25():
    assert parse_json('açıklama ```json\n{"a": [1,2]}\n``` son') == {"a": [1, 2]}
    assert parse_json("json yok") is None
    docs = [(0, "jwt imza doğrulama"), (1, "idor ardışık id yetki"), (2, "kedi köpek")]
    assert bm25("idor yetki kontrolü", docs)[0][1] == 1


def test_prepare_ders_yazar_kapi_tekrar_calistirir(tmp_path):
    L = mk(tmp_path, critic_ready=(False, True))
    ctx = L.prepare("bug bounty: REST API'de yetki açığı ara")
    notes = list((tmp_path / "knowledge").glob("*.md"))
    assert len(notes) >= 2 and "Kaynaklar" in notes[0].read_text(encoding="utf-8")
    assert "ÖĞRENDİKLERİM" in ctx and "EN UCUZ TEST" in ctx
    # eleştirmen ilk turda reddetti -> eksik soru için ikinci tur çalıştı
    assert sum("ELEŞTİRMEN" in c for c in L.client.calls) == 2
    assert any("Yetki modeli" in n.read_text(encoding="utf-8") for n in (tmp_path / "knowledge").glob("*.md"))


def test_taze_not_tekrar_calisilmaz(tmp_path):
    L = mk(tmp_path)
    L.study_one("IDOR nedir ve nasıl doğrulanır?")
    n = sum("SORU:" in c for c in L.client.calls)
    L.study_one("IDOR nedir ve nasıl doğrulanır?")
    assert sum("SORU:" in c for c in L.client.calls) == n


def test_ders_ilke_olarak_saklanir_ve_geri_gelir(tmp_path):
    L = mk(tmp_path)
    assert len(L.learn_from("REST API id testi", report="rapor")) == 1
    assert L.learn_from("REST API id testi", report="rapor") == []  # tekrar yazılmaz
    rec = L.recall("API'de sayısal id ile yetki testi")
    assert rec and "ardışık id" in rec[0]["principle"]
    assert "GEÇMİŞ DERSLER" in L.prepare("API'de sayısal id ile yetki testi")


def test_kapsam(tmp_path):
    L = mk(tmp_path)
    ok, msg = L.check_scope("example.com sitesinde xss tara")
    assert not ok and "state/scope.md" in msg
    (tmp_path / "scope.md").write_text("# program\n*.example.com\n", encoding="utf-8")
    assert L.check_scope("api.example.com xss tara")[0]
    assert L.check_scope("demo.testfire.net sql injection dene")[0]      # alıştırma sitesi
    assert L.check_scope("loop.py dosyasını düzelt")[0]                   # ofansif değil
    assert L.check_scope("app.apk dosyasını tara")[0]                     # dosya adı hedef sayılmaz
    assert not L.check_scope("evil.org pentest yap")[0]


def test_kapali_ve_cokme_toleransi(tmp_path, monkeypatch):
    monkeypatch.setattr(learn, "ENABLED", False)
    assert mk(tmp_path).prepare("herhangi") == ""

    class Boom:
        def complete(self, *a, **k):
            raise RuntimeError("ağ yok")
    monkeypatch.setattr(learn, "ENABLED", True)
    L = Learner(Boom(), base=tmp_path, search=lambda q: [], fetch=lambda u: "")
    assert L.prepare("görev") == ""          # çökmez, görevi kilitlemez
    assert L.learn_from("görev") == []
