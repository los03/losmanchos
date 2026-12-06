"""Kanıt kalitesi: komut exit=0 ile bitse de İSTENEN sonucu SIFIR bulduysa 'doğrulandı'
SAYILMAZ. Gerçek kayıt: 'BULUNAN FIYAT SAYISI: 0' çıktısı 'TAMAMLANDI' sayılıyordu
(yanlış-pozitif doğrulama). 'hata/error sayısı 0' gibi İYİ haberler dışlanır."""
from agent.method_types import _zero_result
from agent.method import MethodRunner as M


def test_zero_result_sifir_sonuc_yakalar():
    assert _zero_result("BULUNAN FIYAT SAYISI: 0")
    assert _zero_result("found 0 flights")
    assert _zero_result("0 results")
    assert _zero_result("sonuc: 0")
    assert _zero_result("toplam: 0")
    assert _zero_result("   kayit sayisi = 0   ")


def test_zero_result_iyi_haberi_bayraklamaz():
    # 'hata/error/uyarı sayısı 0' = BAŞARI, sıfır-sonuç değil
    assert not _zero_result("0 hata bulundu")
    assert not _zero_result("hata sayisi: 0")
    assert not _zero_result("0 errors, build ok")
    assert not _zero_result("warnings: 0")
    # gerçek veri içeren çıktı
    assert not _zero_result("en ucuz: 1850 TL IST->DLM")
    assert not _zero_result("3 sonuc bulundu")
    assert not _zero_result("")


def _runner():
    return M(client=None, expertise={}, task="deneme")


def test_exec_shell_sifir_sonuc_basarisiz_sayilir():
    r = _runner()
    obs = r._exec_shell('echo "BULUNAN FIYAT SAYISI: 0"', "")
    assert obs.kind == "error_response"
    assert obs.extra.get("output_zero_result") is True


def test_exec_shell_gercek_veri_basarili():
    r = _runner()
    obs = r._exec_shell('echo "en ucuz ucus 1850 TL"', "")
    assert obs.kind == "success"
    assert obs.extra.get("output_zero_result") is False


def test_exec_shell_sifir_hata_basarili():
    # 'exit=0, 0 hata' tipik iyi haber — yanlışlıkla başarısız sayılmamalı
    r = _runner()
    obs = r._exec_shell('echo "tamam: 0 hata"', "")
    assert obs.kind == "success"


def test_binary_download_corrupt_dedektoru():
    from agent.method_types import _binary_download_corrupt as c
    # gerçek kayıt: 'resim' aslında HTML/metin (hata sayfası indi)
    assert c("baris_manco.jpg: HTML document, ASCII text, with very long lines (440)")
    assert c("baris_manco.jpg: ASCII text, with no line terminators")
    assert c("x.png: empty")
    assert c("v.mp4: HTML document")
    # geçerli binary / normal metin -> bozuk DEĞİL
    assert not c("baris_manco.jpg: JPEG image data, 800x600")
    assert not c("doc.pdf: PDF document, version 1.4")
    assert not c("notes.txt: ASCII text")
    assert not c("data.json: JSON data")


def test_exec_shell_bozuk_indirmeyi_yakalar():
    """exit=0 ama 'file x.jpg' HTML/metin diyor -> error_response (sahte başarı değil)."""
    from agent.method import MethodRunner
    r = MethodRunner(client=None, expertise={}, task="resim indir")
    cmd = "echo 'baris_manco.jpg: HTML document, ASCII text, with very long lines'"
    obs = r._exec_shell(cmd, cmd)
    assert obs.kind == "error_response" and obs.extra.get("output_corrupt_download") is True
    assert "resim/binary DEGIL" in obs.detail
