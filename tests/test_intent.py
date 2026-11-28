"""agent/intent.py saf sınıflandırma mantığı — evrim kapısı artık bunu çalıştırır.
(Ağ/LLM gerektirmeyen, deterministik yollar.)"""
import pytest
from agent.intent import (
    _force_ui_command, _force_evolution, _looks_like_bug_bounty,
    _looks_like_shell_command, classify_intent,
    _extract_json, get_rules, save_rules,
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


# ─── bug_bounty dal mantığı (negatif bağlam / bounty-tek-başına / bug-formları) ───

def test_bug_bounty_bounty_tek_basina():
    assert _looks_like_bug_bounty("bounty program bul") is True    # bounty+program
    assert _looks_like_bug_bounty("bounty ne demek") is False      # bağlamsız


def test_bug_bounty_negatif_baglam_ezilebilir():
    # "bug var mı" negatif -> False; ama güçlü bağlam (bounty/program) ezer
    assert _looks_like_bug_bounty("kodda bug var mı acaba") is False
    assert _looks_like_bug_bounty("bug var mı bounty programında ara") is True


def test_bug_bounty_guclu_ifadeler():
    assert _looks_like_bug_bounty("pentest uygula") is True
    assert _looks_like_bug_bounty("exploit ara") is True
    assert _looks_like_bug_bounty("zafiyet avi yap") is True


# ─── shell komut dalları (MAYBE_CMD sinyal / alt-komut / çıplak) ───

def test_shell_maybe_cmd_sinyalli():
    assert _looks_like_shell_command("git log --oneline") is True   # bayrak sinyali
    assert _looks_like_shell_command("curl http://x > out") is True # redirect


def test_shell_maybe_cmd_altkomut():
    assert _looks_like_shell_command("git clone https://x") is True
    assert _looks_like_shell_command("pkg install nmap") is True


def test_shell_ciplak_maybe_cmd_degil():
    assert _looks_like_shell_command("git") is False        # argümansız belirsiz
    assert _looks_like_shell_command("python nedir") is False
    assert _looks_like_shell_command("dosya oluştur mu?") is False   # soru + doğal dil


def test_shell_newline_degil():
    assert _looks_like_shell_command("ls\nrm x") is False


# ─── _extract_json ───

def test_extract_json_basit():
    assert _extract_json('cevap: {"a": 1} son') == {"a": 1}


def test_extract_json_rules_blogu():
    raw = 'gürültü {"rules": [{"x": 1}], "v": 2} kuyruk'
    obj = _extract_json(raw)
    assert "rules" in obj


def test_extract_json_bos_ve_yok_raise():
    with pytest.raises(ValueError):
        _extract_json("")
    with pytest.raises(ValueError):
        _extract_json("hiç json yok burada")


# ─── get_rules / save_rules ───

def test_get_save_rules_roundtrip(tmp_path, monkeypatch):
    import agent.intent as I
    f = tmp_path / "state" / "intent_rules.json"
    monkeypatch.setattr(I, "_RULES_PATH", f)
    assert I.get_rules() == {}                 # yokken boş
    I.save_rules({"rules": ["x"]})
    assert I.get_rules() == {"rules": ["x"]}    # yazıldı + okundu


def test_salt_okunur_istek_yol_anilinca_evrim_degil():
    from agent import intent as I
    assert not I._force_evolution("agent/mcp_servers/ ve tools/ klasörlerindeki en uzun 3 .py dosyasını satır sayısıyla listele (find ve wc -l ile)")
    assert not I._force_evolution("tools/ klasöründe kaç dosya var, göster")
    # değişiklik fiili varsa HÂLÂ evrim
    assert I._force_evolution("agent/loop.py içindeki _try_oneshot fonksiyonunu refaktör et")
    assert I._force_evolution("tools/distill.py dosyasını listele ve sonra düzelt")
    assert I._force_evolution("agent/executor.py içine yeni bir kontrol ekle")
    # ifade tetikleyicileri (kendini geliştir vb.) okuma fiiliyle bile geçerli
    assert I._force_evolution("kendini iyileştir ve sonucu göster")
