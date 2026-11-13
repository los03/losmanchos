from agent.lang import detect_lang


def test_lang_tr():
    assert detect_lang("merhaba nasılsın") == "tr"


def test_lang_en():
    assert detect_lang("hello how are you") == "en"
