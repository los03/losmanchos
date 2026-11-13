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
