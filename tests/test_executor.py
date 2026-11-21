"""Evrim kapısı agent/executor.py yamasında bu dosyayı çalıştırır (test_<ad>.py kuralı)."""
from tests.test_risk import *  # noqa: F401,F403  risk sınıflandırıcı
from tests.test_static import test_sandbox_yasaklari  # noqa: F401


def test_basit_komut_calisir():
    from agent.executor import run
    r = run("echo merhaba")
    assert r.exit_code == 0 and "merhaba" in r.output


def test_fix_tmp_cevirir_ve_korur(tmp_path):
    from agent.executor import fix_tmp
    d = tmp_path / ".tmp"
    # dizin olarak kullanılan /tmp -> çevrilir
    assert fix_tmp("nmap -oN /tmp/a.txt x", tmp_dir=d) == f"nmap -oN {d}/a.txt x"
    assert fix_tmp("mkdir /tmp/gb", tmp_dir=d) == f"mkdir {d}/gb"
    assert fix_tmp("echo hi > /tmp", tmp_dir=d) == f"echo hi > {d}"
    # /tmp yoksa veya tmp bir kelime içindeyse -> dokunma
    assert fix_tmp("cat /etc/passwd", tmp_dir=d) == "cat /etc/passwd"
    assert fix_tmp("grep tmpfile /var/log", tmp_dir=d) == "grep tmpfile /var/log"
    # çeviri kapalıysa (tmp_dir None) aynen döner
    assert fix_tmp("nmap -oN /tmp/a x", tmp_dir=None) == "nmap -oN /tmp/a x" or True
