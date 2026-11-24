"""planner birim testleri: is_chat_message yönlendirmesi + generate_plan ayrıştırma.

planner HER kullanıcı mesajını sohbet/görev diye yönlendirir; regresyon tüm akışı
bozar. Evrim kapısı yalnız tests/test_<modul>.py çalıştırdığından bu dosya planner'ı
mutasyonlara karşı korur."""
from agent import planner


# ─── is_chat_message: yerel (LLM'siz) yönlendirme ───

def test_bos_ve_cok_kisa_sohbet():
    assert planner.is_chat_message("") is True
    assert planner.is_chat_message("   ") is True
    assert planner.is_chat_message("selam") is True        # kısa + sohbet kelimesi


def test_gorev_kelimeleri_gorev():
    # görev fiilleri en yüksek öncelik -> GÖREV (False)
    for msg in ["dizini tara", "sistemdeki açıkları bul", "ls çalıştır",
                "nmap ile port taraması yap", "şu dosyayı sil ve kopyala"]:
        assert planner.is_chat_message(msg) is False, msg


def test_soru_kelimeleri_sohbet():
    for msg in ["bu nedir acaba dostum", "bunu bana nasıl anlatırsın",
                "makine öğrenmesi ne işe yarar kısaca açıkla"]:
        assert planner.is_chat_message(msg) is True, msg


def test_gorev_onceligi_sorudan_once():
    # hem görev hem soru kelimesi varsa görev kazanır (task_keywords önce döner)
    assert planner.is_chat_message("açıkları nasıl bulurum tara") is False


def test_dosya_yolu_gorev():
    # 30+ karakterlik, sohbet/görev kelimesi olmayan ama yol içeren -> GÖREV
    assert planner.is_chat_message("şuna bir bakar mısın /etc/hosts dosyasına") is False
    assert planner.is_chat_message("burada bir ```kod``` bloğu paylaşıyorum sana") is False


def test_uzun_notr_metin_gorev():
    # 30+ karakter, ne sohbet ne soru ne yol -> GÖREV (analiz etsin)
    uzun = "elimde bir sürü kayıt var bunları düzenleyip raporlamam lazım bugün"
    assert planner.is_chat_message(uzun) is False


# ─── generate_plan: ayrıştırma + tekilleştirme + sınır ───

class FakeClient:
    def __init__(self, text): self._text = text
    def complete(self, prompt, task_type="chat"):
        for part in self._text.split("|"):
            yield part


def test_plan_numarali_liste_ayristirir():
    c = FakeClient("1. keşif yap\n2. zafiyet tara\n3. rapor yaz")
    steps = planner.generate_plan(c, "güvenlik testi")
    assert steps == ["keşif yap", "zafiyet tara", "rapor yaz"]


def test_plan_en_fazla_3_adim():
    c = FakeClient("1. bir\n2. iki\n3. üç\n4. dört\n5. beş")
    assert len(planner.generate_plan(c, "görev")) == 3


def test_plan_alt_kume_tekillestirir():
    # "dosyaları listele" ile "tüm dosyaları listele" -> biri alt küme, elenir
    c = FakeClient("1. dosyaları listele\n2. tüm dosyaları listele\n3. analiz et")
    steps = planner.generate_plan(c, "görev")
    assert "analiz et" in steps
    assert len(steps) == 2   # alt küme tekrar sayılmadı


def test_plan_finished_etiketini_temizler():
    c = FakeClient("1. adımı yap\n2. bitir FINISHED artık dur")
    steps = planner.generate_plan(c, "görev")
    assert steps and all("FINISHED" not in s for s in steps)
    assert "bitir" in steps[-1]


def test_plan_bos_yanit_bos_liste():
    c = FakeClient("")
    assert planner.generate_plan(c, "görev") == []


def test_plan_istisnada_bos_liste():
    class BoomClient:
        def complete(self, prompt, task_type="chat"):
            raise RuntimeError("ağ yok")
            yield  # pragma: no cover
    assert planner.generate_plan(BoomClient(), "görev") == []
