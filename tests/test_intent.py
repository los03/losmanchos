"""agent/intent.py saf sınıflandırma mantığı — evrim kapısı artık bunu çalıştırır.
(Ağ/LLM gerektirmeyen, deterministik yollar.)"""
from agent.intent import (
    _force_ui_command, _force_evolution, _looks_like_bug_bounty,
    _looks_like_shell_command, classify_intent,
)


def test_force_ui_command():
    assert _force_ui_command("/help")
    assert _force_ui_command("/exit")
    assert not _force_ui_command("merhaba nasılsın")


def test_force_evolution():
    assert _force_evolution("kendini gelistir")
    assert _force_evolution("loop.py'yi duzelt")       # bilinen dosya adı
    assert not _force_evolution("work'e dosya olustur")


def test_bug_bounty_dogru_ayrim():
    assert _looks_like_bug_bounty("testphp.vulnweb.com bug bounty yap")
    assert _looks_like_bug_bounty("hedefe pentest uygula")
    # yanlış pozitif olmamalı: "bug var mı" bir soru, bug bounty değil
    assert not _looks_like_bug_bounty("kodda bug var mi")


def test_shell_komut_ayrimi():
    assert _looks_like_shell_command("ls -la")
    assert _looks_like_shell_command("pip install rich")
    assert not _looks_like_shell_command("bana dosya oluştur")


def test_classify_hizli_yollar():
    # LLM'siz deterministik yollar
    assert classify_intent("/help") == "UI_COMMAND"
    assert classify_intent("selam") == "CHAT"            # çok kısa
    assert classify_intent("2") == "TASK"                # rakam seçim
    assert classify_intent("ls -la") == "RUN_COMMAND"    # düz komut
    assert classify_intent("kendini gelistir ve kodunu duzelt") == "EVOLUTION"


def test_bos_girdi_chat():
    assert classify_intent("") == "CHAT"
    assert classify_intent("a") == "CHAT"
