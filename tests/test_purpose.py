"""agent/purpose.py: cagri amaci ContextVar'i (router/damitma/hakem bunu okur)."""
import threading

from agent.purpose import current, purpose


def test_etiket_yoksa_task_type():
    assert current() == "chat"
    assert current("command") == "command"


def test_with_blogu_amaci_ezer_ve_cikista_geri_alir():
    with purpose("intent"):
        assert current("chat") == "intent"
        with purpose("ozet"):
            assert current("chat") == "ozet"
        assert current("chat") == "intent"        # ic blok bitince dis amac geri gelir
    assert current("chat") == "chat"


def test_istisnada_bile_geri_alinir():
    try:
        with purpose("x"):
            raise RuntimeError("boom")
    except RuntimeError:
        pass
    assert current("chat") == "chat"


def test_yeni_thread_amaci_gormez():
    got = []
    with purpose("intent"):
        t = threading.Thread(target=lambda: got.append(current("chat")))
        t.start(); t.join()
    assert got == ["chat"]
