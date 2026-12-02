"""Prompt mühendisi: ham isteği düzeltir, kullanıcıya bildirir; kısa/ham/hatada dokunmaz."""
import pytest
from agent import prompt_engineer as PE


class FakeClient:
    def __init__(self, reply): self.reply = reply; self.seen = None
    def complete(self, prompt, system_prompt="", task_type="chat"):
        self.seen = prompt
        yield self.reply


def test_kisa_istek_dokunulmaz():
    c = FakeClient("DEGISMIS")
    out, changed = PE.refine("renk", c)
    assert out == "renk" and changed is False and c.seen is None   # LLM çağrılmadı


def test_ham_prefix_atlar():
    c = FakeClient("DEGISMIS")
    out, changed = PE.refine("!ham komutu aynen çalıştır", c)
    assert out == "ham komutu aynen çalıştır" and changed is False and c.seen is None


def test_slash_komut_atlar():
    c = FakeClient("x")
    out, changed = PE.refine("/help bana yardım et falan", c)
    assert out.startswith("/help") and changed is False


def test_isteg_duzeltilir_ve_bildirilir():
    c = FakeClient("Python ile bir dosya kopyalama scripti yaz: girdi yol, çıktı yol, hata yakala.")
    msgs = []
    out, changed = PE.refine("bana dosya kopyalayan bişey yaz python", c, on_info=msgs.append)
    assert changed is True
    assert "Python" in out
    assert any("İsteğini şöyle işledim" in m for m in msgs)   # kullanıcıya bildirdi


def test_llm_hatasi_ham_dondurur():
    class Boom:
        def complete(self, *a, **k):
            raise OSError("ağ yok")
            yield
    out, changed = PE.refine("uzun bir istek metni burada", Boom())
    assert changed is False and out == "uzun bir istek metni burada"


def test_asiri_sismeyi_reddeder():
    c = FakeClient("X" * 5000)
    out, changed = PE.refine("kısa ama 12+ karakter istek", c)
    assert changed is False and out == "kısa ama 12+ karakter istek"


def test_fark_yoksa_bildirmez():
    raw = "testphp.vulnweb.com adresine bug bounty yap"
    c = FakeClient(raw)
    msgs = []
    out, changed = PE.refine(raw, c, on_info=msgs.append)
    assert changed is False and msgs == []


def test_kapaliysa_atlar():
    c = FakeClient("DEGISMIS")
    out, changed = PE.refine("yeterince uzun bir istek metni", c, enabled=False)
    assert changed is False and c.seen is None
