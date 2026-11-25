"""parse_bb_request: hedef + test kümesi çıkarımı (saf mantık kilidi)."""
import pytest

from agent.loop_bugbounty import (BB_DEFAULT_WANT, BB_KEYWORDS, BB_NO_TARGET_MSG,
                                  parse_bb_request)


def test_hedef_yoksa_none_ve_bos_kume():
    assert parse_bb_request("sql injection tara") == (None, set())
    assert parse_bb_request("") == (None, set())
    assert parse_bb_request(None) == (None, set())


def test_semasiz_hedefe_http_eklenir_ve_noktalama_atilir():
    t, _ = parse_bb_request("example.com, xss dene")
    assert t == "http://example.com"
    t, _ = parse_bb_request("(https://x.org/a?b=1) redirect")
    assert t == "https://x.org/a?b=1"


def test_belirtilmeyen_test_tam_kapsam():
    _, w = parse_bb_request("testphp.vulnweb.com adresine bug bounty yap")
    assert w == set(BB_DEFAULT_WANT)


@pytest.mark.parametrize("msg,beklenen", [
    ("a.com sql", {"sqli"}),
    ("a.com xss ve cors", {"xss", "cors"}),
    ("a.com başlık csp", {"headers"}),
    ("a.com .env backup", {"git"}),
    ("a.com rate limit", {"ratelimit"}),
    ("a.com jwt alg none", {"jwt"}),
])
def test_anahtar_kelimeler(msg, beklenen):
    assert parse_bb_request(msg)[1] == beklenen


def test_her_test_adi_icin_en_az_bir_anahtar():
    assert all(BB_KEYWORDS.values())
    assert set(BB_KEYWORDS) <= set(BB_DEFAULT_WANT) | {"dir"}


def test_mesaj_sabit_yetkili_hedef_uyarisi_icerir():
    assert "YETKİLİ" in BB_NO_TARGET_MSG and "Hedef belirtilmedi" in BB_NO_TARGET_MSG
