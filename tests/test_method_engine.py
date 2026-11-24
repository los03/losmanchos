"""MethodRunner MOTORU uçtan uca entegrasyon (FakeClient, ağ yok).

Çekirdek observe→decide döngüsünü GERÇEKTEN çalıştırır: LLM yanıtı (JSON action
spec) → _parse_action → _execute (shell echo / file write, yerel güvenli) → gözlem
→ karar. Scripted client sırayla yanıt verir; LLM çağrı SAYISINI da doğrular
(next_spec tekrar-kullanımı token tasarrufu)."""
import json
import pytest
from agent.method import MethodRunner


class ScriptClient:
    """complete() sırayla verilen JSON yanıtları döndürür; prompt'ları sayar."""
    def __init__(self, responses):
        self.responses = list(responses)
        self.calls = []

    def complete(self, prompt, task_type="chat"):
        self.calls.append(prompt)
        r = self.responses.pop(0) if self.responses else '{"kind":"none","why":"bitti"}'
        yield r


@pytest.fixture(autouse=True)
def env(tmp_path, monkeypatch):
    import config, importlib
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    return tmp_path


def _runner(client, steps, task="bir görev"):
    return MethodRunner(client=client, expertise={"domain": "yazilim", "steps": steps},
                        task=task, learn_key=task)


def _spec(**kw):
    return json.dumps(kw)


# ─── tek adım başarı ───

def test_tek_adim_shell_basari():
    c = ScriptClient([_spec(kind="shell", action="echo BULUNDU", why="keşif")])
    r = _runner(c, [{"action": "keşif yap", "observe": "çıktı"}])
    rep = r.run()
    assert len(r.results) == 1 and r.results[0].resolved is True
    assert r.results[0].exec_kind == "shell" and r.results[0].exec_command == "echo BULUNDU"
    assert "TAMAMLANDI" in rep
    assert len(c.calls) == 1          # tek adım -> tek LLM çağrısı (karar sorulmaz)


# ─── observe→decide zinciri (2 adım) ───

def test_iki_adim_zincir_ve_cagri_sayisi():
    c = ScriptClient([
        _spec(kind="shell", action="echo A", why="ilk"),                 # _initial_plan
        _spec(kind="shell", action="echo B", decision="devam", why="sonraki"),  # karar=step1
    ])
    r = _runner(c, [{"action": "adim a"}, {"action": "adim b"}])
    r.run()
    assert [x.exec_command for x in r.results] == ["echo A", "echo B"]
    assert all(x.resolved for x in r.results)
    # 2 adım ama 2 LLM çağrısı (karar, step1'in next_spec'i oldu — 3. çağrı YOK)
    assert len(c.calls) == 2


# ─── 'dur' kararı erken durdurur ───

def test_dur_karari_erken_durdurur():
    c = ScriptClient([
        _spec(kind="shell", action="echo A"),
        _spec(kind="none", decision="dur", why="yeter"),
    ])
    r = _runner(c, [{"action": "a"}, {"action": "b"}])
    r.run()
    assert len(r.results) == 1        # 2. adım hiç çalışmadı
    assert r.results[0].exec_command == "echo A"


# ─── file write eylemi ───

def test_file_write(env):
    hedef = env / "cikti.txt"
    c = ScriptClient([_spec(kind="file", action=f"write {hedef}\nmerhaba dünya", why="yaz")])
    r = _runner(c, [{"action": "dosya yaz"}])
    r.run()
    assert r.results[0].resolved is True
    assert hedef.read_text(encoding="utf-8") == "merhaba dünya"


# ─── none / parse hatası -> skipped (selfheal'e düşmeden) ───

def test_none_eylem_skip():
    c = ScriptClient([_spec(kind="none", why="yapamıyorum")])
    r = _runner(c, [{"action": "x"}])
    rep = r.run()
    assert r.results[0].observation.kind == "skipped"
    assert "YAPILAMADI" in rep or "KISMEN" in rep


def test_bozuk_json_skip():
    c = ScriptClient(["bu geçerli json değil, düz metin"])
    r = _runner(c, [{"action": "x"}])
    r.run()
    assert r.results[0].observation.kind == "skipped"


# ─── güvenlik zemini: yıkıcı komut motor içinde engellenir ───

def test_yikici_komut_engellenir(monkeypatch):
    c = ScriptClient([_spec(kind="shell", action="rm -rf /", why="kötü")])
    r = _runner(c, [{"action": "tehlikeli"}])
    # çözülemeyen adım sonrası ağır fallback'leri (propose_options/selfheal) devre dışı
    # bırak — burada test edilen şey güvenlik zemininin komutu ENGELLEMESİ.
    monkeypatch.setattr(r, "_try_all_options", lambda *a, **k: None)
    import selfheal
    monkeypatch.setattr(selfheal, "solve", lambda task, n=5: (False, "stub"))
    r.run()
    obs = r.results[0].observation
    assert obs.kind == "error_response" and obs.extra.get("blocked") is True


# ─── boş metodoloji ───

def test_security_alani_selfheal_atlar(monkeypatch):
    """REGRESYON: domain='security' iken selfheal ÇALIŞMAMALI. Eskiden run()
    self.expertise (yok) okuyordu -> _dom hep '' -> selfheal her zaman çalışıyordu.
    Artık self.exp okunuyor, atlama çalışıyor."""
    c = ScriptClient([_spec(kind="shell", action="cat /yok_olan_dosya_xyz", why="dene")])
    r = MethodRunner(client=c, expertise={"domain": "security", "steps": [{"action": "tara"}]},
                     task="güvenlik testi", learn_key="güvenlik testi")
    monkeypatch.setattr(r, "_try_all_options", lambda *a, **k: None)
    import selfheal
    cagrildi = {"n": 0}
    monkeypatch.setattr(selfheal, "solve", lambda task, n=5: cagrildi.__setitem__("n", cagrildi["n"] + 1) or (False, "x"))
    r.run()
    assert cagrildi["n"] == 0          # security -> selfheal atlandı


def test_bos_metodoloji_uyari():
    c = ScriptClient([])
    r = _runner(c, [])
    assert "bos" in r.run().lower() or "boş" in r.run().lower()


# ─── öğrenme halkası motordan geçince strateji kaydeder ───

def test_motor_strateji_ogrenir(env):
    c = ScriptClient([_spec(kind="shell", action="echo df-benzeri", why="k")])
    r = _runner(c, [{"action": "disk"}], task="disk kullanımını raporla")
    r.run()
    from agent.strategy_memory import get_strategy
    saved = get_strategy().data["strategies"]
    assert saved and "echo df-benzeri" in saved[0]["commands"]
    assert saved[0]["task"] == "disk kullanımını raporla"    # TEMİZ learn_key
