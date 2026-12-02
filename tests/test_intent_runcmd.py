"""Düz shell komutu tanıma: LLM'e sokmadan doğrudan çalıştırma (token tasarrufu)."""
from agent.intent import _looks_like_shell_command as f


def test_net_komutlar_taninir():
    for c in ("ls -la", "pwd", "whoami", "python3 -c \"print(1)\"",
              "nmap -sV x", "cat /etc/hosts", "echo hi > a.txt", "pip install rich"):
        assert f(c), c


def test_dogal_dil_komut_degil():
    for c in ("dosya oluştur", "bana script yaz", "cat nedir", "nmap nedir",
              "python nasıl kurulur?", "testphp.vulnweb.com tara", "merhaba"):
        assert not f(c), c


def test_soru_ve_cok_satir_komut_degil():
    assert not f("ls -la ?")
    assert not f("echo a\necho b")


def test_classify_run_command():
    from agent.intent import classify_intent
    # client=None ama RUN_COMMAND LLM'den önce yakalanır
    assert classify_intent("ls -la") == "RUN_COMMAND"
    assert classify_intent("python3 -c \"print(42)\"") == "RUN_COMMAND"
