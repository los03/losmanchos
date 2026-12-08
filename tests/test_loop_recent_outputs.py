"""CHAT grounding: ajan AZ ÖNCE ÜRETTİĞİ çıktı dosyasını okuyup 'sonucu ver/listele'
isteğinde veriyi DOĞRUDAN yanıtlayabilsin (komut yazıp susmasın). Kullanıcı kaydı:
görev uçuş json'u yazdı ama 'uçuşları listele' deyince ajan sadece 'bakayım' deyip
sonucu vermiyordu. _recent_outputs_ctx work_dir'deki yeni küçük dosyaları derler."""
import time

import pytest

from tests.test_loop_integration import FakeClient, loop  # noqa: F401 (fixture)


def test_recent_output_okunur(loop, tmp_path):
    f = tmp_path / "work" / "istanbul_mugla_ucus.json"
    f.write_text('{"ucuslar": [{"fiyat": 950, "rota": "IST-DLM"}]}')
    ctx = loop._recent_outputs_ctx()
    assert "istanbul_mugla_ucus.json" in ctx
    assert "950" in ctx


def test_eski_dosya_atlanir(loop, tmp_path):
    f = tmp_path / "work" / "eski.json"
    f.write_text('{"x": 1}')
    old = time.time() - 7200  # 2 saat önce
    import os
    os.utime(f, (old, old))
    assert "eski.json" not in loop._recent_outputs_ctx()


def test_dev_dosya_gomulmez(loop, tmp_path):
    big = tmp_path / "work" / "flights.html"
    big.write_text("x" * (70 * 1024))  # 70 KB > 64 KB sınırı
    assert "flights.html" not in loop._recent_outputs_ctx()


def test_ikili_uzanti_atlanir(loop, tmp_path):
    (tmp_path / "work" / "a.png").write_bytes(b"\x89PNG\r\n")
    (tmp_path / "work" / "veri.json").write_text('{"ok": true}')
    ctx = loop._recent_outputs_ctx()
    assert "a.png" not in ctx and "veri.json" in ctx


def test_budce_sinirli(loop, tmp_path):
    (tmp_path / "work" / "buyuk.txt").write_text("A" * 5000)
    ctx = loop._recent_outputs_ctx(budget=500)
    assert len(ctx) < 700  # başlık + 500 bütçe


def test_cikti_yoksa_bos(loop):
    assert loop._recent_outputs_ctx() == ""


def test_wants_recent_output_alaka_kapisi(loop):
    assert loop._wants_recent_output("uçuşları listele pahalıdan ucuza")
    assert loop._wants_recent_output("göster onları")
    assert loop._wants_recent_output("sonucu ver")
    assert loop._wants_recent_output("listele")
    # alakasız: selam / yeni iş eski çıktıyı tetiklemesin
    assert not loop._wants_recent_output("selam")
    assert not loop._wants_recent_output("nasılsın")
    assert not loop._wants_recent_output("yeni bir dosya oluştur içine merhaba yaz")


def test_chat_alakasiz_mesaja_cikti_eklemez(loop, tmp_path, monkeypatch):
    """'selam'a az önceki uçuş sonucu DÖKÜLMESİN (over-eager grounding kapansın)."""
    (tmp_path / "work" / "istanbul_mugla_ucus.json").write_text('{"fiyat":950}')
    # _wants_recent_output False -> _recent_outputs_ctx çağrılmamalı
    assert loop._wants_recent_output("selam") is False


def test_oneshot_takip_isine_cikti_baglami_ekler(loop, tmp_path):
    """'listele pahalıdan ucuza' takip isteği SIFIRDAN görev sanılmasın: hızlı yol
    prompt'una az önce üretilen dosya girmeli (halüsinasyon 'deve' hatasının kökü)."""
    (tmp_path / "work" / "istanbul_mugla_ucus.json").write_text(
        '{"ucuslar":[{"fiyat":1000},{"fiyat":950}]}')
    seen = {}

    def _fake_ask(prompt, task_type="chat"):
        seen["prompt"] = prompt
        return "YAPILAMAZ"   # hızlı yolu temiz sonlandır (motora düşer)

    loop._ask = _fake_ask
    loop._try_oneshot("listele pahalıdan ucuza")
    assert "istanbul_mugla_ucus.json" in seen["prompt"]
    assert "TAKİP" in seen["prompt"] or "YENİDEN veri çekme" in seen["prompt"]


def test_recent_output_files_yeni_once(loop, tmp_path):
    import os, time
    a = tmp_path / "work" / "a.json"; a.write_text("{}")
    b = tmp_path / "work" / "b.json"; b.write_text("{}")
    os.utime(a, (time.time() - 100, time.time() - 100))  # a daha eski
    files = loop._recent_output_files()
    assert files[0].name == "b.json"   # en yeni önce


def test_oneshot_halusinasyon_kapisi_alakasiz_komutu_reddeder(loop, tmp_path):
    """'listele' + çıktı dosyası VAR ama komut dosyaya değmiyor (termux-battery-status)
    -> halüsinasyon sayılıp None döner (motora düşer), alakasız komut ÇALIŞMAZ."""
    (tmp_path / "work" / "istanbul_mugla_ucus.json").write_text('{"fiyat":950}')
    loop._ask = lambda prompt, task_type="chat": "```bash\ntermux-battery-status | sort -k2 -nr\n```"
    assert loop._try_oneshot("listele pahalıdan ucuza") is None


def test_oneshot_cikti_dosyasina_degen_komut_gecer(loop, tmp_path, monkeypatch):
    """Komut üretilen dosyaya değiyorsa (cat ...json) kapı AÇIK: çalıştırılır."""
    f = tmp_path / "work" / "istanbul_mugla_ucus.json"
    f.write_text('{"fiyat":950}')
    loop._ask = lambda prompt, task_type="chat": "```bash\ncat istanbul_mugla_ucus.json\n```"
    ran = {}

    class _R:
        ok = True; output = '{"fiyat":950}'; skipped = ""; code = 0

    def _fake_run(cmd, **k):
        ran["cmd"] = cmd
        return _R()
    import agent.loop as _lp
    monkeypatch.setattr(_lp.executor, "run", _fake_run)
    loop._try_oneshot("listele pahalıdan ucuza")
    assert "istanbul_mugla_ucus.json" in ran.get("cmd", "")
