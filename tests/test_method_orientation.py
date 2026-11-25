"""method: yönelim komutları kanıt sayılmaz."""
from agent.method import StepResult, _is_orientation_cmd, Observation


def test_orientation_cmds():
    assert _is_orientation_cmd("ls -la")
    assert _is_orientation_cmd("pwd")
    assert _is_orientation_cmd("which python3")
    assert _is_orientation_cmd("python3 --version")
    assert not _is_orientation_cmd("echo hello")  # main testleri echo'yu gerçek sayar
    assert not _is_orientation_cmd("cat foo.txt")
    assert not _is_orientation_cmd("ls > out.txt")


def test_verdict_ignores_orientation_only():
    from agent.method import MethodRunner
    # Minimal runner shell
    class R:
        results = [
            StepResult(step_idx=0, action="ls", observation=Observation(kind="success", detail="ok"),
                       exec_kind="shell", exec_command="ls", resolved=True),
            StepResult(step_idx=1, action="fail", observation=Observation(kind="error", detail="x"),
                       exec_kind="shell", exec_command="false", resolved=False),
        ]
        exp = {"domain": "genel"}
    v = MethodRunner._completion_verdict(R())
    assert "YAPILAMADI" in v or "KISMEN" in v
    assert "yönelim" in v.lower() or "YAPILAMADI" in v
