"""losmanchos.main akış kilidi (bölme refaktöründen önce yazıldı): açılış, -c, REPL, hata yolları."""
import contextlib
import sys

import pytest

import losmanchos
from agent.client import DeepSeekError


class _Split:
    def __init__(self):
        self.msgs = []

    def __getattr__(self, k):
        return lambda m="", *a, **k2: self.msgs.append((k, str(m)))


class _Mem:
    def prune(self):
        return 0


class _Loop:
    def __init__(self, client, **kw):
        self.runs, self.raises, self.result = [], [], "SONUC"
        self.memory = _Mem()
        self._chat_printed = False
        _Loop.last = self

    def run(self, text):
        self.runs.append(text)
        if self.raises:
            e = self.raises.pop(0)
            if e:
                raise e
        return self.result

    def _get_history(self):
        return []


class _Client:
    def __init__(self, sid="s1"):
        self.session_id = sid
        self.created = 0

    def create_session(self):
        self.created += 1
        self.session_id = "yeni"


@pytest.fixture
def H(monkeypatch):
    h = type("H", (), {})()
    h.calls, h.inputs, h.split, h.client = [], [], _Split(), _Client()
    rec = lambda name: (lambda *a, **k: h.calls.append((name, a, k)))
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update"])
    monkeypatch.setattr(losmanchos, "_self_update", lambda *a, **k: h.calls.append(("update", a, k)))
    monkeypatch.setattr(losmanchos, "setup_logging", lambda: None)
    monkeypatch.setattr(losmanchos, "make_client", lambda *a, **k: h.client)
    monkeypatch.setattr(losmanchos, "AgentLoop", _Loop)
    monkeypatch.setattr(losmanchos, "get_split", lambda: h.split)
    for n in ("banner", "menu", "done_divider", "info", "error"):
        monkeypatch.setattr(losmanchos.render, n, rec(n))
    monkeypatch.setattr(losmanchos, "_restore_tty", lambda: None)
    monkeypatch.setattr(losmanchos.heartbeat, "idle", lambda *a, **k: None)
    monkeypatch.setattr(losmanchos.heartbeat, "working", lambda *a, **k: contextlib.nullcontext())

    import agent.ext_loader as EL, agent.preflight as PF, agent.diary as DI
    monkeypatch.setattr(EL, "health_check", lambda log=None: {"disabled": []})
    h.pres_stats = {"total_issues": 0}
    monkeypatch.setattr(PF, "run_preflight",
                        lambda: type("P", (), {"stats": h.pres_stats})())
    monkeypatch.setattr(PF, "format_preflight", lambda p: "PREFLIGHT-MSG")
    monkeypatch.setattr(DI, "boot_recall", lambda mem: "")
    monkeypatch.setattr(DI, "write_session_summary",
                        lambda c, hist: h.calls.append(("diary", (), {})) or "")

    def fake_input(prompt=""):
        if not h.inputs:
            raise EOFError
        v = h.inputs.pop(0)
        if isinstance(v, BaseException):
            raise v
        return v
    monkeypatch.setattr("builtins.input", fake_input)
    h.names = lambda: [c[0] for c in h.calls]
    h.get = lambda n: [c for c in h.calls if c[0] == n]
    return h


def test_update_yalniz_no_update_yoksa(H, monkeypatch):
    losmanchos.main()
    assert "update" not in H.names()
    monkeypatch.setattr(sys, "argv", ["losmanchos.py"])
    losmanchos.main()
    assert H.names().count("update") == 1


def test_eof_gorusuruz_ve_gunluk(H):
    losmanchos.main()
    assert ("info", ("Görüşürüz!",), {}) in H.get("info")
    assert H.get("diary")
    assert H.names().count("banner") == 1 and H.names().count("menu") == 1


def test_oturum_yoksa_olusturur(H):
    H.client.session_id = None
    losmanchos.main()
    assert H.client.created == 1


def test_oturum_acilamazsa_exit1(H):
    H.client.session_id = None

    def boom():
        raise DeepSeekError("kota")
    H.client.create_session = boom
    with pytest.raises(SystemExit) as ei:
        losmanchos.main()
    assert ei.value.code == 1
    assert ("error", ("Oturum açılamadı: kota",), {}) in H.get("error")


@pytest.mark.parametrize("name", ["LocalModelError", "OpenAICompatError", "ClaudeCodeError"])
def test_bilinen_saglayici_hatasi_exit1(H, monkeypatch, name):
    E = type(name, (Exception,), {})

    def boom(*a, **k):
        raise E("model yok")
    monkeypatch.setattr(losmanchos, "make_client", boom)
    with pytest.raises(SystemExit) as ei:
        losmanchos.main()
    assert ei.value.code == 1 and ("error", ("model yok",), {}) in H.get("error")


def test_bilinmeyen_istemci_hatasi_yukselir(H, monkeypatch):
    def boom(*a, **k):
        raise ValueError("beklenmedik")
    monkeypatch.setattr(losmanchos, "make_client", boom)
    with pytest.raises(ValueError):
        losmanchos.main()


def test_komut_modu_c(H, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update", "-c", "durum ver"])
    H.inputs = ["asla okunmamali"]
    losmanchos.main()
    assert _Loop.last.runs == ["durum ver"] and H.inputs == ["asla okunmamali"]
    assert "SONUC" in capsys.readouterr().out
    assert H.get("done_divider")[-1][2]["ok"] is True


def test_komut_modu_hata(H, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update", "-c", "x"])
    orig = _Loop.__init__

    def init(self, c, **kw):
        orig(self, c, **kw)
        self.raises = [RuntimeError("patladi")]
    monkeypatch.setattr(_Loop, "__init__", init)
    losmanchos.main()
    assert ("error", ("Hata: patladi",), {}) in H.get("error")
    dv = H.get("done_divider")[-1][2]
    assert dv["ok"] is False and dv["note"] == "hata"


def test_komut_modu_chat_printed_sonucu_basmaz(H, monkeypatch, capsys):
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update", "-c", "x"])
    orig = _Loop.run

    def run(self, t):
        self._chat_printed = True
        return orig(self, t)
    monkeypatch.setattr(_Loop, "run", run)
    losmanchos.main()
    assert "SONUC" not in capsys.readouterr().out


def test_repl_bos_bilinmeyen_ve_normal(H, capsys):
    H.inputs = ["", "   ", "/yokboyle", "merhaba"]
    losmanchos.main()
    assert _Loop.last.runs == ["merhaba"]
    assert ("error", "Bilinmeyen komut: /yokboyle") in H.split.msgs
    assert "SONUC" in capsys.readouterr().out


def test_repl_slash_komutu_handle_command_ile(H, monkeypatch):
    seen = []
    monkeypatch.setattr(losmanchos, "handle_command",
                        lambda cmd, *a: seen.append(cmd) or True)
    H.inputs = ["/version"]
    losmanchos.main()
    assert seen == ["/version"] and _Loop.last.runs == []


def test_repl_coksatir(H, monkeypatch):
    monkeypatch.setattr(losmanchos, "read_multiline", lambda: "satir1\nsatir2")
    H.inputs = ["]", "]]"]
    losmanchos.main()
    assert _Loop.last.runs == ["satir1\nsatir2"] * 2


def test_repl_bos_coksatir_atlanir(H, monkeypatch):
    monkeypatch.setattr(losmanchos, "read_multiline", lambda: "  ")
    H.inputs = ["]"]
    losmanchos.main()
    assert _Loop.last.runs == []


def test_repl_pano(H, monkeypatch):
    monkeypatch.setattr(losmanchos, "cmd_paste", lambda: "yapistirilan")
    H.inputs = ["@"]
    losmanchos.main()
    assert _Loop.last.runs == ["yapistirilan"]
    assert ("info", ("Pano eklendi (12 karakter)",), {}) in H.get("info")


def test_repl_pano_bos_ise_ham_komut(H, monkeypatch):
    monkeypatch.setattr(losmanchos, "cmd_paste", lambda: "")
    H.inputs = ["@x"]
    losmanchos.main()
    assert _Loop.last.runs == ["@x"]


@pytest.mark.parametrize("exc,note,err", [
    (KeyboardInterrupt(), "iptal edildi", None),
    (DeepSeekError("limit"), "LLM hatası", "limit"),
    (RuntimeError("x"), "hata", "Beklenmeyen hata: x"),
])
def test_repl_calisma_hatalari(H, monkeypatch, exc, note, err):
    orig = _Loop.__init__

    def init(self, c, **kw):
        orig(self, c, **kw)
        self.raises = [exc]
    monkeypatch.setattr(_Loop, "__init__", init)
    H.inputs = ["is"]
    losmanchos.main()
    dv = H.get("done_divider")[-1][2]
    assert dv["ok"] is False and dv["note"] == note
    if err:
        assert ("error", (err,), {}) in H.get("error")


def test_repl_ctrl_c_istemde_cikar(H):
    H.inputs = [KeyboardInterrupt()]
    losmanchos.main()
    assert H.get("diary") and _Loop.last.runs == []


def test_preflight_sorun_yoksa_upgrade_yok(H, monkeypatch, capsys):
    import agent.selfupgrade as SU
    monkeypatch.setattr(SU, "auto_upgrade", lambda *a, **k: pytest.fail("cagrilmamali"))
    losmanchos.main()
    assert "PREFLIGHT-MSG" in capsys.readouterr().out


def test_preflight_sorunda_otomatik_upgrade_ve_ipuclari(H, monkeypatch, capsys):
    import agent.selfupgrade as SU
    H.pres_stats.update(total_issues=2, high=1)
    monkeypatch.setattr(losmanchos.CONFIG, "auto_upgrade", True, raising=False)
    seen = {}
    monkeypatch.setattr(SU, "auto_upgrade",
                        lambda loop, max_suggestions, auto_medium: seen.update(m=max_suggestions, a=auto_medium) or "UPG-OK")
    losmanchos.main()
    out = capsys.readouterr().out
    assert seen == {"m": 3, "a": True} and "UPG-OK" in out
    assert "self-check" in out and "self-upgrade" in out


def test_preflight_hatasi_yutulur(H, monkeypatch, capsys):
    import agent.preflight as PF

    def boom():
        raise RuntimeError("pf")
    monkeypatch.setattr(PF, "run_preflight", boom)
    losmanchos.main()
    assert "Preflight atlandi: pf" in capsys.readouterr().out


def test_bozuk_ext_bildirilir(H, monkeypatch, capsys):
    import agent.ext_loader as EL
    monkeypatch.setattr(EL, "health_check", lambda log=None: {"disabled": ["a", "b"]})
    losmanchos.main()
    assert "2 bozuk edinilen özellik devre dışı bırakıldı" in capsys.readouterr().out


def test_boot_recall_ve_budama_mesajlari(H, monkeypatch, capsys):
    import agent.diary as DI
    monkeypatch.setattr(DI, "boot_recall", lambda mem: "x")
    monkeypatch.setattr(_Mem, "prune", lambda self: 4)
    losmanchos.main()
    out = capsys.readouterr().out
    assert "Geçmiş oturumdan hatırlananlar yüklendi" in out
    assert "Hafıza temizlendi (4 eski not budandı)" in out


def test_komut_modu_deepseek_hatasi_genel_hata_yolu(H, monkeypatch):
    """-c modunda DeepSeekError de 'Hata: ...' + note=hata ile bitmeli (REPL'deki gibi 'LLM hatası' DEĞİL)."""
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update", "-c", "x"])
    orig = _Loop.__init__

    def init(self, c, **kw):
        orig(self, c, **kw)
        self.raises = [DeepSeekError("limit")]
    monkeypatch.setattr(_Loop, "__init__", init)
    losmanchos.main()
    assert ("error", ("Hata: limit",), {}) in H.get("error")
    assert H.get("done_divider")[-1][2]["note"] == "hata"


def test_komut_modu_ctrl_c_yukselir(H, monkeypatch):
    monkeypatch.setattr(sys, "argv", ["losmanchos.py", "--no-update", "-c", "x"])
    orig = _Loop.__init__

    def init(self, c, **kw):
        orig(self, c, **kw)
        self.raises = [KeyboardInterrupt()]
    monkeypatch.setattr(_Loop, "__init__", init)
    with pytest.raises(KeyboardInterrupt):
        losmanchos.main()
