"""Beyin sohbeti -> GitHub Actions yönlendirmesi (kullanıcı: 'tüm istekler Actions'ta çalışsın')."""
import json
import base64
import pathlib

import pytest

from agent import actions_ask


class _Resp:
    def __init__(self, status, payload=None, text=""):
        self.status_code = status
        self._payload = payload
        self.text = text

    def json(self):
        return self._payload


class _FakeClient:
    """httpx.Client yerine: post/get çağrılarını kaydeder, hazır yanıt döner."""
    def __init__(self, post=None, get=None, log=None):
        self._post = post
        self._get = get
        self.log = log if log is not None else []

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def post(self, url, json=None):
        self.log.append(("POST", url, json))
        return self._post

    def get(self, url, params=None):
        self.log.append(("GET", url, params))
        return self._get


def test_enabled_token_ve_bayrak(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.delenv("LOS_ASK_ACTIONS", raising=False)
    assert actions_ask.enabled() is False          # açık opt-in: main() dışında KAPALI (hijyen)
    monkeypatch.setenv("LOS_ASK_ACTIONS", "1")
    assert actions_ask.enabled() is True           # sunucu main()'de bunu set eder
    monkeypatch.setenv("LOS_ASK_ACTIONS", "0")
    assert actions_ask.enabled() is False          # açıkça kapatıldı
    monkeypatch.setenv("LOS_ASK_ACTIONS", "1")
    monkeypatch.setattr(actions_ask, "_token", lambda: "")
    assert actions_ask.enabled() is False          # token yoksa dispatch edilemez


def test_dispatch_dogru_url_ve_payload(monkeypatch):
    log = []
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "_client",
                        lambda *a, **k: _FakeClient(post=_Resp(204), log=log))
    ok, err = actions_ask.dispatch("merhaba", "abc123", ref="claude/continue")
    assert ok and err == ""
    method, url, body = log[0]
    assert method == "POST" and url.endswith("/actions/workflows/ask.yml/dispatches")
    assert body["ref"] == "claude/continue"
    assert body["inputs"] == {"q": "merhaba", "id": "abc123"}


def test_dispatch_hata_metni(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "_client",
                        lambda *a, **k: _FakeClient(post=_Resp(403, text="forbidden")))
    ok, err = actions_ask.dispatch("x", "id1")
    assert ok is False and "403" in err


def test_fetch_result_base64_cozer(monkeypatch):
    payload = {"content": base64.b64encode(
        json.dumps({"text": "cevap"}).encode()).decode()}
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "_client",
                        lambda *a, **k: _FakeClient(get=_Resp(200, payload)))
    assert actions_ask.fetch_result("id1") == {"text": "cevap"}


def test_fetch_result_yoksa_none(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "_client",
                        lambda *a, **k: _FakeClient(get=_Resp(404)))
    assert actions_ask.fetch_result("id1") is None


def test_run_token_yoksa_fail(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "")
    outs = list(actions_ask.run("soru"))
    assert outs[-1][0] == "fail" and "token" in outs[-1][1].lower()


def test_run_dispatch_basarisiz_fail(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "dispatch", lambda q, aid, ref=None: (False, "HTTP 403"))
    outs = list(actions_ask.run("soru"))
    assert outs[-1][0] == "fail" and "dispatch" in outs[-1][1]


def test_run_basari_ok_yaniti(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "dispatch", lambda q, aid, ref=None: (True, ""))
    monkeypatch.setattr(actions_ask, "fetch_result", lambda aid: {"text": "Actions cevabı"})
    monkeypatch.setattr(actions_ask.time, "sleep", lambda *_: None)
    kinds = [(k, v) for k, v in actions_ask.run("soru", timeout=30, poll=0.01)]
    assert ("ok", "Actions cevabı") in kinds
    assert any(k == "s" for k, _ in kinds)         # çalışırken durum satırı da yollar


def test_run_zaman_asiminda_fail(monkeypatch):
    monkeypatch.setattr(actions_ask, "_token", lambda: "tok")
    monkeypatch.setattr(actions_ask, "dispatch", lambda q, aid, ref=None: (True, ""))
    monkeypatch.setattr(actions_ask, "fetch_result", lambda aid: None)   # hiç gelmez
    monkeypatch.setattr(actions_ask.time, "sleep", lambda *_: None)
    outs = list(actions_ask.run("soru", timeout=0.0, poll=0.01))
    assert outs[-1][0] == "fail" and "zaman aşımı" in outs[-1][1]


def test_webterm_yerel_once_ihtiyacta_actionsa_tirmanir(monkeypatch):
    """Yerel-önce: yerel sonuç 'Actions'ta çalıştır' İHTİYACI verirse Actions'a tırman."""
    from agent import webterm, actions_ask as AA
    monkeypatch.setattr(AA, "enabled", lambda: True)
    monkeypatch.setattr(AA, "run", lambda q, **k: iter([("s", "çalışıyor"), ("ok", "A yanıtı")]))

    def fake_local(term, execute, q, node=""):
        yield "s", "yerel adım"
        yield "t", "İHTİYAÇ: bu görev tarayıcı gerektiriyor → GitHub Actions'ta çalıştır"
    monkeypatch.setattr(webterm, "_agent_ask", fake_local)
    outs = list(webterm.agent_ask(None, None, "uçuş fiyatı bul", viewer=False))
    assert ("s", "yerel adım") in outs              # önce yerel adımlar görünür
    assert ("t", "A yanıtı") in outs                # İHTİYAÇ -> Actions sonucu 't'
    assert ("s", "çalışıyor") in outs


def test_webterm_yerel_once_ihtiyac_yoksa_yerel_kalir(monkeypatch):
    """Yerel sonuç yeterliyse (İHTİYAÇ yok) Actions'a GİTMEZ — hızlı kalır."""
    from agent import webterm, actions_ask as AA
    monkeypatch.setattr(AA, "enabled", lambda: True)
    cagrildi = {"actions": False}

    def fake_run(q, **k):
        cagrildi["actions"] = True
        yield "ok", "A"
    monkeypatch.setattr(AA, "run", fake_run)

    def fake_local(term, execute, q, node=""):
        yield "t", "en ucuz uçuş: 950 TL"
    monkeypatch.setattr(webterm, "_agent_ask", fake_local)
    outs = list(webterm.agent_ask(None, None, "listele", viewer=False))
    assert ("t", "en ucuz uçuş: 950 TL") in outs and cagrildi["actions"] is False


def test_webterm_slash_komut_yerelde_kalir(monkeypatch):
    from agent import webterm, actions_ask as AA
    monkeypatch.setattr(AA, "enabled", lambda: True)
    called = {"local": False}

    def fake_local(term, execute, q, node=""):
        called["local"] = True
        yield "t", "yerel"
    monkeypatch.setattr(webterm, "_agent_ask", fake_local)
    list(webterm.agent_ask(None, None, "/durum", viewer=False))
    assert called["local"] is True                  # '/komut' Actions'a GİTMEZ


def test_webterm_actions_fail_yerele_duser(monkeypatch):
    from agent import webterm, actions_ask as AA
    monkeypatch.setattr(AA, "enabled", lambda: True)
    monkeypatch.setattr(AA, "run", lambda q, **k: iter([("fail", "token yok")]))
    hit = {"local": False}

    def fake_local(term, execute, q, node=""):
        hit["local"] = True
        yield "t", "yerel cevap"
    monkeypatch.setattr(webterm, "_agent_ask", fake_local)
    outs = list(webterm.agent_ask(None, None, "soru", viewer=False))
    assert hit["local"] is True and ("t", "yerel cevap") in outs


def test_ask_once_bos_soru(monkeypatch, tmp_path):
    import scripts.ask_once as A
    out = tmp_path / "ans.json"
    monkeypatch.setenv("Q", "")
    monkeypatch.setenv("LOS_ASK_OUT", str(out))
    A.main()
    assert json.loads(out.read_text(encoding="utf-8"))["text"] == "(boş soru)"


def test_ask_once_ajan_yaniti(monkeypatch, tmp_path):
    import scripts.ask_once as A
    out = tmp_path / "ans.json"
    monkeypatch.setenv("Q", "merhaba")
    monkeypatch.setenv("LOS_ASK_OUT", str(out))
    monkeypatch.setattr(A, "ask", lambda q: "selam, buradayım")
    A.main()
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["text"] == "selam, buradayım" and data["q"] == "merhaba"


def test_ask_workflow_yapisi():
    wf = pathlib.Path(".github/workflows/ask.yml").read_text(encoding="utf-8")
    assert "name: ask" in wf and "workflow_dispatch:" in wf
    assert "q:" in wf and "id:" in wf
    assert "scripts.ask_once" in wf
    assert "ask-results" in wf and "live/ask/$AID.json" in wf
    # yerelde LLM yokken Actions sırları: DEEPSEEK + EVREN
    assert "DEEPSEEK_TOKEN" in wf and "LOS_OPENAI_API_KEY" in wf
    # Actions'ta (x86) DeepSeek PoW cozucusu kurulmali — yoksa 'deepseek-pow kurulu degil'
    # hatasiyla LLM bos yanit verir (gercek kosu bulgusu). otopilot/eval ile ayni.
    assert "deepseek-pow" in wf
    # DeepSeek PoW cokerse EVREN PoW'suz YEDEK devreye girsin (bos yanit yerine cevap)
    assert "LOS_FALLBACK_BASE_URL" in wf and "LOS_FALLBACK_MODEL" in wf
    # JS/dinamik/bot-korumali sayfalar (ucus vb.) icin gercek tarayici: kind=browser calissin
    assert "playwright" in wf and "playwright install chromium" in wf
