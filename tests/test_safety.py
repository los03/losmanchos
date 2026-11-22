from agent import safety


def test_sudo_forbidden():
    ok, _ = safety.check("sudo ls")
    assert not ok


def test_rm_root_forbidden():
    ok, _ = safety.check("rm -rf /")
    assert not ok


def test_safe_ls():
    ok, _ = safety.check("ls -la")
    assert ok


def test_reboot_forbidden():
    ok, _ = safety.check("reboot")
    assert not ok


def test_fork_bomb():
    ok, _ = safety.check(":(){ :|:& };:")
    assert not ok


# --- heredoc gövdesi VERİdir: '> //yorum' dış yazma sanılmamalı (harita.html regresyonu) ---
import pytest as _pt


@_pt.mark.parametrize("body", [
    "<script>\n// harita\nvar a=1;\n</script>",
    "<style>\n/* css */\n#m{}\n</style>",
    "var f = a => /re/.test(x);",
])
def test_heredoc_govdesi_dis_yazma_sayilmaz(body):
    ok, why = safety.check("cat > harita.html << 'HTML_EOF'\n" + body + "\nHTML_EOF")
    assert ok, why


def test_heredoc_baslik_hedefi_hala_denetlenir():
    ok, _ = safety.check("cat > /etc/passwd << 'E'\nx\nE")
    assert not ok
    ok, _ = safety.check("cat > ../../../disari.txt << 'E'\nx\nE")
    assert not ok


def test_heredoc_gövdesinden_sonraki_yazma_denetlenir():
    ok, _ = safety.check("cat > a.txt << 'E'\nx\nE\necho y > /etc/hosts")
    assert not ok


def test_calistirilan_heredoc_govdesi_korunur():
    # gövde kod: sh'a beslenen heredoc içindeki dış yazma hâlâ yakalanmalı
    ok, _ = safety.check("cat << 'E' | sh\necho x > /etc/hosts\nE")
    assert not ok
    ok, _ = safety.check("bash << 'E'\necho x > /etc/hosts\nE")
    assert not ok


def test_normal_dis_yazma_hala_yasak():
    ok, _ = safety.check("echo x > /sdcard/a.txt")
    assert not ok
