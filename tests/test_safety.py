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
