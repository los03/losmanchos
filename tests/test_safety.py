import pytest
from agent import safety


@pytest.fixture(autouse=True)
def _reset_evo():
    safety.set_evolution_mode(False)
    yield
    safety.set_evolution_mode(False)


@pytest.fixture
def workdirs(tmp_path, monkeypatch):
    import config
    work = tmp_path / "work"; work.mkdir()
    monkeypatch.setattr(config.CONFIG, "work_dir", work)
    monkeypatch.setattr(config.CONFIG, "backup_dir", tmp_path / "bak")
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    return work


def test_sudo_forbidden():
    ok, _ = safety.check("sudo ls")
    assert not ok


# ─── daha fazla FORBIDDEN deseni ───

@pytest.mark.parametrize("cmd", [
    "mkfs.ext4 /dev/sda", "dd if=x of=/dev/sda", "chmod -R 000 /",
    "mount /dev/x /mnt", "pm uninstall com.x", "echo x | adb shell",
])
def test_forbidden_desenleri(cmd):
    ok, _ = safety.check(cmd)
    assert not ok, cmd


# ─── evrim modu: kendi kodunu silmeye karşı koruma ───

def test_evrim_modu_toggle():
    assert safety.is_evolution_mode() is False
    safety.set_evolution_mode(True)
    assert safety.is_evolution_mode() is True


def test_evrim_modu_base_dir_silme_yasak(monkeypatch, tmp_path):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "myrepo")
    safety.set_evolution_mode(True)
    ok, msg = safety.check(f"rm -rf {tmp_path / 'myrepo'}")
    assert not ok and "kendi kodunu silme" in msg


def test_evrim_modu_cwd_silme_yasak():
    safety.set_evolution_mode(True)
    ok, msg = safety.check("rm -rf .")
    assert not ok and "cwd silme" in msg


# ─── _writes_outside: work_dir dışına yazma engeli ───

def test_work_disi_rm_yasak(workdirs):
    ok, msg = safety.check("rm -rf /etc/hosts")
    assert not ok and "dışına" in msg


def test_work_disi_redirect_yasak(workdirs):
    ok, msg = safety.check("echo kotu > /etc/evil.conf")
    assert not ok and "dışına" in msg


def test_work_ici_yazma_serbest(workdirs):
    ok, _ = safety.check("echo x > cikti.txt")      # göreli -> work_dir içi
    assert ok


# ─── needs_approval ───

def test_needs_approval():
    assert safety.needs_approval("rm dosya.txt")[0] is True
    assert safety.needs_approval("pip install x")[0] is True
    assert safety.needs_approval("ls -la")[0] is False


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
