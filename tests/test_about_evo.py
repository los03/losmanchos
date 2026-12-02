from agent.about import about_text


def test_about_text_returns_turkish_project_overview_string():
    text = about_text()

    assert isinstance(text, str)
    assert len(text) > 0

    # Başlık ve ana bölümler mevcut olmalı
    assert text.startswith("## LOSMANCHOS NEDİR?")
    assert "## BİR İSTEK GELİNCE SIRAYLA NE OLUR?" in text
    assert "## KENDİNİ GELİŞTİRME (EVRİM)" in text
    assert "## GÜVENLİK" in text
    assert "## DURUMU GÖR" in text

    # İçerik anahtar kavramları içermeli
    assert "Termux" in text
    assert "DeepSeek" in text
    assert "/evrimles" in text
    assert "/durum" in text
    assert "/help" in text

    # Çağrılar arasında deterministik olmalı (sabit metin)
    assert about_text() == text
