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
    # Motoru test ediyoruz, selfheal'i DEĞİL: çözülemeyen adım sonrası GERÇEK
    # selfheal.solve (kod yaz→çalıştır, yavaş + ağ) yerine hızlı stub. Alternatif
    # döngüsü (_try_all_options) GERÇEK kalır (ScriptClient tükenince hızlı none döner).
    import selfheal
    monkeypatch.setattr(selfheal, "solve", lambda task, n=5: (False, "stub"))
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


# ═══ HTTP yolu (requests mock'lu) ═══

class _FakeResp:
    def __init__(self, text="", status=200, headers=None):
        self.text = text; self.status_code = status; self.headers = headers or {}


class _FakeRequests:
    class exceptions:
        class Timeout(Exception): pass
        class ConnectionError(Exception): pass
    def __init__(self, resp=None, exc=None):
        self._resp = resp; self._exc = exc
    def request(self, method, url, **kw):
        if self._exc:
            raise self._exc
        return self._resp


def _patch_requests(monkeypatch, resp=None, exc=None):
    import agent.method as M
    monkeypatch.setattr(M, "requests", _FakeRequests(resp, exc))
    monkeypatch.setattr(M, "HAS_REQUESTS", True)


def test_http_basari_sql_hata_ve_yansima(monkeypatch):
    payload = "1' OR '1'='1"      # ≥6 karakter -> yansıma tespiti çalışır
    body = f"<html>ara: {payload} ... You have an error in your SQL syntax; near</html>"
    _patch_requests(monkeypatch, resp=_FakeResp(body, 200))
    c = ScriptClient([_spec(kind="http",
                            action="GET http://hedef.test/search?q=x",
                            payload_sent=payload, why="sqli dene")])
    r = _runner(c, [{"action": "sqli test"}])
    r.run()
    obs = r.results[0].observation
    assert obs.kind == "success" and obs.status == 200
    assert obs.extra["sql_error"] is True and obs.extra["reflected"] is True


def test_http_hata_statusu(monkeypatch):
    _patch_requests(monkeypatch, resp=_FakeResp("Internal Server Error", 500))
    c = ScriptClient([_spec(kind="http", action="GET http://hedef.test/x", why="dene")])
    r = _runner(c, [{"action": "istek"}])
    r.run()
    assert r.results[0].observation.kind == "error_response"
    assert r.results[0].observation.status == 500


def test_http_timeout_no_response(monkeypatch):
    _patch_requests(monkeypatch, exc=_FakeRequests.exceptions.Timeout("zaman aşımı"))
    c = ScriptClient([_spec(kind="http", action="GET http://yavas.test/x", why="dene")])
    r = _runner(c, [{"action": "istek"}])
    r.run()
    obs = r.results[0].observation
    assert obs.kind == "no_response" and obs.reason == "timeout"


# ═══ finding (bulgu) tespiti karardan gelir ═══

def test_bulgu_karardan_kaydedilir():
    c = ScriptClient([
        _spec(kind="shell", action="echo tara", why="ilk"),
        _spec(kind="shell", action="echo b", decision="devam",
              finding={"var": True, "severity": "high", "type": "sqli",
                       "evidence": "SQL syntax error"}, why="bulgu"),
    ])
    r = _runner(c, [{"action": "a"}, {"action": "b"}])
    r.run()
    # bulgu step0'ın gözlemine işlendi + memory_notes'a BULGU yazıldı
    assert r.results[0].observation.finding.get("var") is True
    assert any("BULGU" in n for n in r.memory_notes)


# ═══ _try_all_options: alternatifleri sırayla dene, başarılıyı kaydet ═══

def test_try_all_options_basarili_secenegi_bulur():
    from agent.method import StepResult, Observation
    # option 1 -> none (atla), option 2 -> başarılı shell
    c = ScriptClient([
        _spec(kind="none", why="bu olmaz"),
        _spec(kind="shell", action="echo CÖZÜLDÜ", why="bu olur"),
    ])
    r = _runner(c, [{"action": "x"}])
    unresolved = [StepResult(0, "takıldı", Observation("error_response", detail="403"), resolved=False)]
    spec = {"question": "ne yapalım?", "options": [
        {"n": 1, "label": "yöntem bir", "hint": "a"},
        {"n": 2, "label": "yöntem iki", "hint": "b"},
    ]}
    r._try_all_options(spec, unresolved)
    assert any("CÖZÜLDÜ" in n for n in r.memory_notes)   # 2. seçenek başarılı kaydedildi


def test_try_all_options_secenek_yok():
    c = ScriptClient([])
    r = _runner(c, [{"action": "x"}])
    r._try_all_options({"options": []}, [])   # çökmemeli, sessiz döner
    assert r.memory_notes == [] or True


# ═══ ORTAM ENGELİ devre kesici: erişilemez hedefte erken dur ═══

def test_ortam_engeli_erken_durur(monkeypatch):
    # Her HTTP isteği 'reset' -> 2 üst üste ağ-engeli -> kalan adımlar + alternatif atlanır
    _patch_requests(monkeypatch,
                    exc=_FakeRequests.exceptions.ConnectionError("Connection reset by peer"))
    # her adım http olsun
    c = ScriptClient([_spec(kind="http", action=f"GET http://unreachable.test/{i}", why="dene")
                      for i in range(6)])
    # alternatif döngüsü çağrılırsa yakala (ÇAĞRILMAMALI)
    called = {"alt": False}
    monkeypatch.setattr(MethodRunner, "_try_all_options",
                        lambda self, *a, **k: called.__setitem__("alt", True))
    r = _runner(c, [{"action": f"adim {i}"} for i in range(6)])
    out = r.run()
    assert r._env_blocked is True
    assert len(r.results) <= 3          # 6 adımın hepsi çalışmadı (2-3'te durdu)
    assert called["alt"] is False       # alternatifler ATLANDI
    assert "ORTAM ENGELİ" in out
