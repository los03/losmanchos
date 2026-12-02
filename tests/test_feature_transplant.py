"""agent/feature_transplant.py: lisans, statik tarama, aday çıkarma, karantina + terfi."""
import pytest
import agent.feature_transplant as FT

GOOD_FN = '''import re


def slugify(text):
    """Metni url-dostu yap."""
    text = re.sub(r"[^a-z0-9]+", "-", text.lower())
    return text.strip("-")
'''
GOOD_TEST = '''```python
from mod import slugify


def test_basit():
    assert slugify("Hello World") == "hello-world"


def test_kenar():
    assert slugify("  A!!B  ") == "a-b"
```'''


def _cand(src=GOOD_FN, name="slugify"):
    return {"file": "u.py", "name": name, "lineno": 3, "doc": "x", "source": src}


# ── lisans ──
@pytest.mark.parametrize("text,spdx,ok", [
    ("MIT License\nPermission is hereby granted, free of charge, to any person", "MIT", True),
    ("Apache License\nVersion 2.0, January 2004", "Apache-2.0", True),
    ("Redistribution and use in source and binary forms, with or without", "BSD", True),
    ("GNU GENERAL PUBLIC LICENSE Version 3", "GPL-family", False),
    ("GNU Lesser General Public License", "GPL-family", False),
    ("özel lisans metni", None, False),
])
def test_detect_license(tmp_path, text, spdx, ok):
    (tmp_path / "LICENSE").write_text(text)
    assert FT.detect_license(tmp_path) == (spdx, ok)


def test_detect_license_dosya_yok(tmp_path):
    assert FT.detect_license(tmp_path) == (None, False)
    assert FT.detect_license(tmp_path / "yok") == (None, False)


# ── statik tarama ──
def test_scan_temiz():
    assert FT.scan_safety(GOOD_FN) == []


@pytest.mark.parametrize("src", [
    "import os\ndef f():\n    return os.getcwd()\n",
    "import subprocess\n",
    "import urllib.request\n",
    "from . import x\n",
    "def f(s):\n    return eval(s)\n",
    "def f():\n    return open('x').read()\n",
    "def f(o):\n    return getattr(o, 'a')\n",
    "def f(o):\n    return o.__class__.__subclasses__()\n",
    "def f(:\n",
])
def test_scan_yasak(src):
    assert FT.scan_safety(src)


def test_scan_urllib_parse_serbest():
    assert FT.scan_safety("from urllib.parse import quote\ndef f(s):\n    return quote(s)\n") == []


# ── aday çıkarma ──
def test_extract_candidates(tmp_path):
    (tmp_path / "u.py").write_text(
        GOOD_FN + "\n\nCONST = 3\n\n\ndef uses_global(x):\n    y = x + CONST\n    z = y * 2\n    return z\n"
        "\n\ndef _private(x):\n    a = x\n    b = a\n    return b\n"
        "\n\n@staticmethod\ndef decorated(x):\n    a = x\n    b = a\n    return b\n"
        "\n\ndef tiny(x): return x\n")
    (tmp_path / "bad.py").write_text("import os\n\n\ndef danger(p):\n    q = p\n    r = os.listdir(q)\n    return r\n")
    (tmp_path / "test_u.py").write_text(GOOD_FN.replace("slugify", "ignored"))
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "x.py").write_text(GOOD_FN.replace("slugify", "ignored2"))
    names = [c["name"] for c in FT.extract_candidates(tmp_path)]
    assert names == ["slugify"]


def test_extract_dokumanli_once_ve_limit(tmp_path):
    body = "def {n}(x):\n{d}    a = x\n    b = a\n    return b\n"
    (tmp_path / "m.py").write_text(
        body.format(n="nodoc", d="") + "\n\n" + body.format(n="withdoc", d='    """d"""\n'))
    out = FT.extract_candidates(tmp_path)
    assert [c["name"] for c in out] == ["withdoc", "nodoc"]
    assert len(FT.extract_candidates(tmp_path, limit=1)) == 1


# ── transplant ──
def test_basarili_terfi(tmp_path):
    r = FT.transplant(_cand(), "o/r", "MIT", lambda p: GOOD_TEST, tmp_path, commit_sha="abcdef1234567")
    assert r["ok"] and r["module"] == "agent.ext_slugify"
    mod = (tmp_path / "agent" / "ext_slugify.py").read_text()
    assert "o/r" in mod and "MIT" in mod and "def slugify" in mod
    assert "from agent.ext_slugify import slugify" in (tmp_path / "tests" / "test_ext_slugify.py").read_text()
    tp = (tmp_path / "THIRD_PARTY.md").read_text()
    assert "o/r" in tp and "abcdef1234" in tp


def test_lisans_reddi(tmp_path):
    for lic in (None, "GPL-family", "Proprietary"):
        r = FT.transplant(_cand(), "o/r", lic, lambda p: GOOD_TEST, tmp_path)
        assert not r["ok"] and r["stage"] == "lisans"
    assert not (tmp_path / "agent").exists()


def test_guvensiz_kaynak_reddi(tmp_path):
    bad = "def f(s):\n    return eval(s)\n"
    r = FT.transplant(_cand(bad, "f"), "o/r", "MIT", lambda p: GOOD_TEST, tmp_path)
    assert r["stage"] == "tarama" and not r["ok"]


def test_anlamsiz_test_reddi(tmp_path):
    triv = "```python\nfrom mod import slugify\n\ndef test_a():\n    assert True\n\ndef test_b():\n    assert 1 == 1\n```"
    r = FT.transplant(_cand(), "o/r", "MIT", lambda p: triv, tmp_path)
    assert r["stage"] == "test_kalite"
    one = "```python\nfrom mod import slugify\n\ndef test_a():\n    assert slugify('A') == 'a'\n```"
    assert FT.transplant(_cand(), "o/r", "MIT", lambda p: one, tmp_path)["stage"] == "test_kalite"


def test_guvensiz_test_reddi(tmp_path):
    evil = ("```python\nimport os\nfrom mod import slugify\n\n"
            "def test_a():\n    assert os.getcwd()\n\ndef test_b():\n    assert slugify('A') == 'a'\n```")
    assert FT.transplant(_cand(), "o/r", "MIT", lambda p: evil, tmp_path)["stage"] == "test_tarama"


def test_kirik_test_karantinada_elenir(tmp_path):
    wrong = ("```python\nfrom mod import slugify\n\ndef test_a():\n    assert slugify('A B') == 'yanlis'\n\n"
             "def test_b():\n    assert slugify('x') == 'x'\n```")
    r = FT.transplant(_cand(), "o/r", "MIT", lambda p: wrong, tmp_path)
    assert r["stage"] == "karantina_test" and not (tmp_path / "agent").exists()


def test_llm_hatasi_ve_cop_cevap(tmp_path):
    def boom(p): raise RuntimeError("kota")
    assert FT.transplant(_cand(), "o/r", "MIT", boom, tmp_path)["stage"] == "llm"
    assert FT.transplant(_cand(), "o/r", "MIT", lambda p: "def (:", tmp_path)["stage"] == "test_tarama"


def test_ayni_ad_ikinci_kez_reddedilir(tmp_path):
    assert FT.transplant(_cand(), "o/r", "MIT", lambda p: GOOD_TEST, tmp_path)["ok"]
    r = FT.transplant(_cand(), "o/r", "MIT", lambda p: GOOD_TEST, tmp_path)
    assert r["stage"] == "ad" and not r["ok"]


def test_terfi_sonrasi_kirilirsa_geri_alinir(tmp_path):
    # __name__ karantinada 'mod', terfi sonrası farklı -> terfi testi kırılır
    t = ("```python\nfrom mod import slugify\n\ndef test_a():\n    assert slugify('A') == 'a'\n\n"
         "def test_b():\n    assert __name__ == 'test_mod'\n```")
    r = FT.transplant(_cand(), "o/r", "MIT", lambda p: t, tmp_path)
    assert r["stage"] == "terfi_test" and not r["ok"]
    assert not (tmp_path / "agent" / "ext_slugify.py").exists()
    assert not (tmp_path / "tests" / "test_ext_slugify.py").exists()
    assert not (tmp_path / "THIRD_PARTY.md").exists()


def test_build_test_prompt_kurallari():
    p = FT.build_test_prompt(_cand())
    assert "from mod import slugify" in p and "def slugify" in p and "assert" in p
