"""BugBountyMixin._iterative_improve davranış kilidi (bölme refaktöründen önce yazıldı)."""
import types

import pytest

import agent.errfix as errfix
from agent.loop_bugbounty import BugBountyMixin

ACT1 = "- Login formunda SQL injection icin tek tirnak payload'i dene"
ACT2 = "- Yorum formunda stored XSS icin script payload'i dene"
BASH = "```bash\ncurl -s http://t/x\n```"


class _L(BugBountyMixin):
    def __init__(self, crits, asks):
        self.infos, self.prompts = [], []
        self._crits, self._asks = list(crits), list(asks)
        self.stats = {"tokens": 0}
        self.stop_requested = False

    def on_info(self, m="", *a, **k):
        self.infos.append(str(m))

    def _self_critique(self, summary, findings, task_type):
        c = self._crits.pop(0) if self._crits else ""
        if isinstance(c, Exception):
            raise c
        return c

    def _ask(self, prompt, task_type="chat", **k):
        self.prompts.append((task_type, prompt))
        r = self._asks.pop(0) if self._asks else ""
        if isinstance(r, Exception):
            raise r
        return r


@pytest.fixture(autouse=True)
def _rwr(monkeypatch):
    calls = []

    def fake(act, cmd, run, ask, destr, info, cwd):
        calls.append((act, cmd))
        return types.SimpleNamespace(output="CIKTI", ok=True, exit_code=0), "ok"
    monkeypatch.setattr(errfix, "run_with_recovery", fake)
    return calls


def _go(l, **k):
    return l._iterative_improve("ozet", "bulgu", **k).split("\n")


def test_elestiri_bos_durur():
    assert _go(_L([""], [])) == ["Tur 1: elestiri alinamadi -> durdu"]


@pytest.mark.parametrize("txt", ["AKSIYON YOK", "yapilacak aksiyon_yok", "Eylem yok artik"])
def test_aksiyon_yok_durur(txt):
    assert _go(_L([txt], [])) == ["Tur 1: 'aksiyon yok' -> durdu"]


def test_somut_aksiyon_yok_durur():
    assert _go(_L(["sadece duz yorum, madde yok"], [])) == ["Tur 1: somut aksiyon yok -> durdu"]


def test_fiil_filtresi_ozet_basligi_atar():
    c = "- Kalite degerlendirmesi: genel olarak iyi gorunuyor ama eksikler var"
    assert _go(_L([c], [])) == ["Tur 1: somut aksiyon yok -> durdu"]


def test_aksiyon_uygular_ve_dur_karari(_rwr):
    l = _L([ACT1 + "\n" + ACT2], [BASH, BASH, "DUR: yeterli, bulgu #1"])
    out = _go(l)
    assert out[0] == "Tur 1: 2 aksiyon -> uygulaniyor"
    assert out[1].startswith("Tur 1 sonuc: ") and "[ok] CIKTI" in out[1]
    assert out[-2] == "Tur 1 LLM karari: DUR: yeterli, bulgu #1"
    assert out[-1] == "Tur 1: LLM 'DUR' dedi -> durdu"
    assert [c[1] for c in _rwr] == ["curl -s http://t/x"] * 2
    assert l.prompts[0][0] == "command" and l.prompts[-1][0] == "chat"


def test_hedef_ve_ek_baglam_prompta_girer():
    l = _L([ACT1], [BASH, "DUR: x"])
    l._iterative_improve("o", "b", target="http://hedef", extra_context="EK" * 10)
    p = l.prompts[0][1]
    assert p.startswith("Hedef URL: http://hedef\nEk baglam: " + "EK" * 10)


def test_ayni_aksiyon_iki_tur_yeni_yok_durur():
    l = _L([ACT1, ACT1, ACT1], [BASH, "DEVAM: 2 sebep"])
    out = _go(l)
    assert "Tur 1: LLM 2 tur daha dedi" in out
    assert "Tur 2: yeni aksiyon yok (ardisik 1)" in out
    assert out[-2] == "Tur 3: yeni aksiyon yok (ardisik 2)"
    assert out[-1] == "Tur 3: 2 turdur yeni aksiyon yok -> durdu"


def test_devam_sifir_durur():
    out = _go(_L([ACT1], [BASH, "DEVAM: 0 bitti"]))
    assert out[-1] == "Tur 1: LLM 'DEVAM: 0' -> durdu"


def test_hard_cap_10_tur():
    crits = [f"- Her turda farkli yeni test aksiyonu numara {i:02d} icin payload dene" for i in range(20)]
    asks = []
    for _ in range(10):
        asks += [BASH, "DEVAM: 3 daha"]
    out = _go(_L(crits, asks))
    assert sum(1 for x in out if x.endswith("1 aksiyon -> uygulaniyor")) == 10
    assert not any("durdu" in x for x in out)


def test_komut_yok_ve_riskli_atlanir(_rwr):
    out = _go(_L([ACT1], ["KOMUT_YOK: gerek yok", "DUR: x"]))
    assert "atlandi (gerek yok)" in out[1] and _rwr == []
    out = _go(_L([ACT1], ["```bash\nrm -rf /sdcard/x\n```", "DUR: x"]))
    assert "riskli atlandi" in out[1] and _rwr == []


def test_yikici_aksiyon_metni_atlanir(_rwr):
    c = "- rm -rf /sdcard/hedef klasorunu tamamen sil ve yeniden olustur bu test icin"
    out = _go(_L([c], ["DUR: x"]))
    assert "(riskli, atlandi)" in out[1] and _rwr == []


def test_ask_hatasi_yakalanir():
    out = _go(_L([ACT1], [RuntimeError("ag koptu"), "DUR: x"]))
    assert "hata ag koptu" in out[1]


def test_karar_hatasi_loglanir_ve_devam_eder():
    out = _go(_L([ACT1, ""], [BASH, RuntimeError("kota")]))
    assert "Tur 1: LLM karar hatasi kota" in out
    assert out[-1] == "Tur 2: elestiri alinamadi -> durdu"


def test_token_butcesi_85():
    l = _L([ACT1], [BASH, "DEVAM: 3"])
    l.stats = {"tokens": 10 ** 9}
    assert _go(l)[-1] == "Tur 1: token %85 -> durdu"


def test_kullanici_durdurdu():
    l = _L([ACT1], [BASH, "DEVAM: 3"])
    l.stop_requested = True
    assert _go(l)[-1] == "Tur 1: kullanici durdurdu"


def test_bulgular_2000_ile_sinirli(_rwr):
    l = _L([ACT1], [BASH, "DUR: x"])
    l._iterative_improve("o", "B" * 1990)
    assert len(l.prompts[-1][1]) < 2500   # karar prompt'u SON BULGULAR[:600] ile kesilir
