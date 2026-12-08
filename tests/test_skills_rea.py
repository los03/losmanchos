"""rea skill'i (REA / Reverse Engineer Anything uyarlaması) — var, yetki kapılı, doğru eşleşiyor, diğerlerini çalmıyor."""
from agent import skillbook as S


def test_rea_var_ve_kapilari_yazili():
    b = S.load("rea")
    assert b and len(b) > 400 and "rea" in S.index("")
    assert "Yetki kapısı" in b and "Kanıt" in b


def test_dogru_eslesme():
    assert "rea" in S.match("bu binary dosyayı decompile et kaynak kodunu çöz", k=2)
    assert "rea" in S.match("electron asar paketini tersine mühendislik ile incele", k=2)


def test_baska_skilleri_calmaz():
    assert S.match("dosyaları arar mısın", k=1) == ["dosya-ara"]
    assert "apk-tersine" in S.match("apk tersine mühendislik yap", k=2)
