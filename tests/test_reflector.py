"""reflector birim testleri: hata sonrası yansıma + başarı doğrulama önerisi.

reflect_on_failure loop.py:967'de CANLI kullanılıyor (komut hatasında sonraki
adım önerir). self_critique eski bir bug yüzünden (parça chunks'a eklenmiyordu,
text hep boş) HEP None dönüyordu — bu test o regresyonu da kilitler.
NOT: self_critique hiçbir canlı yola BAĞLI DEĞİL (LLM-az vizyonu); fix yalnız
kodu doğru tutar, yeni LLM çağrısı eklemez."""
from agent import reflector as R


class FakeClient:
    """complete() parça parça (chunk) üretir — gerçek stream davranışı."""
    def __init__(self, text): self._text = text
    def complete(self, prompt, task_type="chat"):
        # 3 parçaya böl: streaming birleştirme doğru mu test edilsin
        n = max(1, len(self._text) // 3)
        for i in range(0, len(self._text), n):
            yield self._text[i:i + n]


class EmptyClient:
    def complete(self, prompt, task_type="chat"):
        return iter(())        # hiç parça yok


class BoomClient:
    def complete(self, prompt, task_type="chat"):
        raise RuntimeError("ağ yok")
        yield  # pragma: no cover


# ─── reflect_on_failure (CANLI kullanılan) ───

def test_reflect_sonraki_adim_satirini_doner():
    c = FakeClient("1. Başarılı mı? HAYIR\n2. Neden? izin yok\n3. Sonraki adım: sudo ile dene")
    out = R.reflect_on_failure(c, "cat /etc/shadow", "Permission denied")
    assert out and "sudo ile dene" in out


def test_reflect_bos_yanit_none():
    assert R.reflect_on_failure(EmptyClient(), "ls", "") is None


def test_reflect_istisna_none():
    assert R.reflect_on_failure(BoomClient(), "ls", "hata") is None


def test_reflect_finished_etiketi_temizlenir():
    c = FakeClient("3. Sonraki adım: tekrar dene FINISHED bitti")
    out = R.reflect_on_failure(c, "x", "y")
    assert out and "FINISHED" not in out and "tekrar dene" in out


# ─── self_critique (bug fix regresyonu) ───

def test_self_critique_dogrulama_komutu_cikarir():
    c = FakeClient("Doğrulamak için:\n```bash\nls -la /tmp/out\n```")
    out = R.self_critique(c, "mkdir /tmp/out", "ok")
    assert out == "ls -la /tmp/out"       # fix olmadan (text hep boş) None dönerdi


def test_self_critique_gerek_yok_none():
    c = FakeClient("GEREK_YOK")
    assert R.self_critique(c, "echo x", "x") is None


def test_self_critique_bos_ve_istisna_none():
    assert R.self_critique(EmptyClient(), "x", "y") is None
    assert R.self_critique(BoomClient(), "x", "y") is None


# ─── _clean_reflect (saf yardımcı) ───

def test_clean_reflect_kuyruk_temizler():
    assert R._clean_reflect("cevap [END] gerisi") == "cevap"
    assert R._clean_reflect("düz cevap") == "düz cevap"
    assert R._clean_reflect("") == ""
