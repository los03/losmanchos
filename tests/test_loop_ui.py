"""loop_ui birim testleri: /komut arayüz işleyicisi (_handle_ui_command).

Deterministik dallar: /preflight (LLM'siz), ekran temizleme (""), LLM kod yolu
(komut→executor), LLM açıklama yolu."""
import pytest
from agent.loop import AgentLoop


class FakeClient:
    def __init__(self, reply=""):
        self.reply = reply; self.session_id = "fake"
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield self.reply


@pytest.fixture
def loop(tmp_path, monkeypatch):
    import config
    for n in ("state", "work", "base"):
        (tmp_path / n).mkdir()
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)
    lp = AgentLoop(FakeClient())
    lp.compactor.threshold = 9999
    return lp


def test_preflight_komutu(loop):
    out = loop._handle_ui_command("/preflight")
    assert "halind" in out.lower() or "kontrol" in out.lower()   # preflight çıktısı


def test_ekran_temizle(loop):
    assert loop._handle_ui_command("sohbeti temizle") == ""      # temizleme dalı


def test_llm_kod_yolu_komut_calistirir(loop):
    loop.client = FakeClient("```bash\necho merhaba\n```")
    out = loop._handle_ui_command("arka planı değiştir")
    assert "uygulandi" in out.lower() or "başarısız" in out.lower() or "basarisiz" in out.lower()


def test_llm_aciklama_yolu(loop):
    loop.client = FakeClient("Bu istek şu an yapılamıyor, alternatif öneriyorum.")
    out = loop._handle_ui_command("imkansız bir şey yap")
    assert out and isinstance(out, str) and "yapılamıyor" in out


def test_llm_hatasi_zarif(loop):
    class Boom:
        session_id = "x"
        def complete(self, *a, **k):
            raise RuntimeError("ağ yok")
            yield  # pragma: no cover
    loop.client = Boom()
    out = loop._handle_ui_command("bir şey")
    assert "hata" in out.lower()
