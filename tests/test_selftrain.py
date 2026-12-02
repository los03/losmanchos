"""agent.selftrain: Kaggle CLI sahte çalıştırıcıyla; gerçek ağ/GPU yok."""
import json
import time

import pytest

from agent import selftrain as S
from config import CONFIG


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setenv("LOS_MODELS_DIR", str(tmp_path / "models"))
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    monkeypatch.setenv("KAGGLE_USERNAME", "u")
    monkeypatch.setenv("KAGGLE_KEY", "k")
    monkeypatch.setattr(S, "MIN_GGUF_BYTES", 8)
    monkeypatch.setattr(S, "train_examples", lambda: 250)
    from tools import distill
    row = {"messages": [{"role": "user", "content": "a"}, {"role": "assistant", "content": "b"}]}

    def fake_export(path, *a, **k):
        open(path, "w").write(json.dumps(row) + "\n")
        return 250
    monkeypatch.setattr(distill, "export_sft", fake_export)
    from agent import route_gate
    monkeypatch.setattr(route_gate, "update_routes", lambda local, apply=False, **k: [{"purpose": "intent", "to": "local"}])
    return tmp_path


class FakeKaggle:
    def __init__(self, statuses=("running", "complete"), gguf=b"GGUF" + b"x" * 64, dataset_exists=False):
        self.calls, self.statuses, self.gguf, self.dataset_exists = [], list(statuses), gguf, dataset_exists

    def __call__(self, args):
        self.calls.append(args)
        if args[:2] == ["datasets", "status"]:
            return (0, "ready") if self.dataset_exists else (1, "404")
        if args[0] == "datasets":
            return 0, "ok"
        if args[:2] == ["kernels", "push"]:
            return 0, "ok"
        if args[:2] == ["kernels", "status"]:
            return 0, f'has status "KernelWorkerStatus.{self.statuses.pop(0).upper()}"'
        if args[:2] == ["kernels", "output"]:
            from pathlib import Path
            Path(args[args.index("-p") + 1], "los.gguf").write_bytes(self.gguf)
            return 0, "ok"
        return 1, "?"


class Healthy:
    def __init__(self, ok=True): self.ok = ok
    def healthy(self): return self.ok


def test_should_train_thresholds(env, monkeypatch):
    monkeypatch.setattr(S, "train_examples", lambda: 50)
    assert not S.should_train({})[0]
    monkeypatch.setattr(S, "train_examples", lambda: 250)
    assert S.should_train({})[0]
    assert not S.should_train({"last_train_examples": 200, "last_train_at": 0})[0]         # +50 < 300
    assert not S.should_train({"last_train_examples": 100, "last_train_at": time.time()})[0]  # sık
    assert not S.should_train({"next_try": time.time() + 99})[0]


def test_full_pipeline(env, monkeypatch):
    fk = FakeKaggle()
    monkeypatch.setattr(S, "RUNNER", fk)
    calls = []
    msg = S.run(local=Healthy(), restart=calls.append, sleep=lambda s: None)
    assert msg.startswith("tamam"), msg
    st = S.load_state()
    assert st["stage"] == "idle" and st["last_train_examples"] == 250 and st["lock_pid"] == 0
    assert (env / "models" / "los.gguf").read_bytes()[:4] == b"GGUF"
    assert calls == ["stop", "start"]
    names = [" ".join(c[:2]) for c in fk.calls]
    assert names[:3] == ["datasets status", "datasets create", "kernels push"]
    meta = json.loads((CONFIG.state_dir / "selftrain" / "kernel" / "kernel-metadata.json").read_text())
    assert meta["enable_gpu"] == "true" and meta["is_private"] == "true" and meta["dataset_sources"] == ["u/los-traces"]
    assert S.status()["son_kapi_raporu"][0]["to"] == "local"


def test_existing_dataset_gets_new_version(env, monkeypatch):
    fk = FakeKaggle(dataset_exists=True)
    monkeypatch.setattr(S, "RUNNER", fk)
    S.run(local=Healthy(), restart=lambda c: None, sleep=lambda s: None)
    assert ["datasets", "version"] in [c[:2] for c in fk.calls]


def test_unhealthy_server_rolls_back_to_previous(env, monkeypatch):
    md = env / "models"
    md.mkdir()
    (md / "los.gguf").write_bytes(b"GGUFold!")
    monkeypatch.setattr(S, "RUNNER", FakeKaggle())
    monkeypatch.setattr(S, "_wait_healthy", lambda local, secs=90: False)
    msg = S.run(local=Healthy(False), restart=lambda c: None, sleep=lambda s: None)
    assert "hata" in msg and "eski surume" in msg
    assert (md / "los.gguf").read_bytes() == b"GGUFold!"
    st = S.load_state()
    assert st["fails"] == 1 and st["next_try"] > time.time()


def test_non_gguf_output_rejected(env, monkeypatch):
    monkeypatch.setattr(S, "RUNNER", FakeKaggle(gguf=b"<html>hata sayfasi</html>"))
    msg = S.run(local=Healthy(), restart=lambda c: None, sleep=lambda s: None)
    assert "GGUF degil" in msg
    assert not (env / "models" / "los.gguf").exists()


def test_kernel_error_backs_off(env, monkeypatch):
    monkeypatch.setattr(S, "RUNNER", FakeKaggle(statuses=["error"]))
    msg = S.run(local=Healthy(), restart=lambda c: None, sleep=lambda s: None)
    assert "kernel hata" in msg
    assert S.load_state()["next_try"] > time.time()


def test_no_credentials_does_nothing(env, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME")
    monkeypatch.delenv("KAGGLE_KEY")
    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(env / "yok"))
    assert "kimlik" in S.run() and "setup" in S.run()
    assert S.maybe_start_background() is False


def test_not_enough_data_waits(env, monkeypatch):
    monkeypatch.setattr(S, "train_examples", lambda: 10)
    monkeypatch.setattr(S, "RUNNER", FakeKaggle())
    assert S.run().startswith("beklemede")


def test_second_instance_is_locked_out(env, monkeypatch):
    import os
    S.save_state({"lock_pid": os.getppid() or 1})
    assert "calisiyor" in S.run()


def test_log_never_contains_token(env):
    S.log("token ghp_" + "a" * 36 + " api_key=" + "c" * 20)
    txt = S.log_path().read_text()
    assert "ghp_" not in txt and "c" * 20 not in txt


def test_setup_writes_private_creds_and_verifies(env, monkeypatch):
    import os
    monkeypatch.delenv("KAGGLE_USERNAME")
    monkeypatch.delenv("KAGGLE_KEY")
    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(env / "kg"))
    monkeypatch.setattr("shutil.which", lambda n: "/bin/kaggle")
    monkeypatch.setattr(S, "RUNNER", lambda a: (0, "ok"))
    msg = S.setup(ask=lambda p: "ali", secret=lambda p: "sir")
    assert "baglandi" in msg
    f = env / "kg" / "kaggle.json"
    assert json.loads(f.read_text()) == {"username": "ali", "key": "sir"}
    assert oct(os.stat(f).st_mode)[-3:] == "600"
    assert "sir" not in msg


def test_setup_reports_bad_credentials(env, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME")
    monkeypatch.delenv("KAGGLE_KEY")
    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(env / "kg"))
    monkeypatch.setattr("shutil.which", lambda n: "/bin/kaggle")
    monkeypatch.setattr(S, "RUNNER", lambda a: (1, "401 Unauthorized"))
    assert "dogrulanamadi" in S.setup(ask=lambda p: "a", secret=lambda p: "b")


def test_setup_new_style_token(env, monkeypatch):
    import os
    monkeypatch.delenv("KAGGLE_USERNAME")
    monkeypatch.delenv("KAGGLE_KEY")
    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(env / "kg"))
    monkeypatch.setattr("shutil.which", lambda n: "/bin/kaggle")
    monkeypatch.setattr(S, "RUNNER", lambda a: (0, "- username: ali\n" if a[:1] == ["config"] else "ok"))
    msg = S.setup(ask=lambda p: "yanlis", secret=lambda p: "KGAT_" + "a" * 32)
    f = env / "kg" / "access_token"
    assert f.read_text().startswith("KGAT_") and oct(os.stat(f).st_mode)[-3:] == "600"
    assert "ali" in msg and "KGAT_" not in msg
    assert S.has_auth() and S.creds() == "ali"


def test_install_falls_back_to_no_deps_when_full_install_fails(monkeypatch):
    import subprocess
    from types import SimpleNamespace as NS
    seen, state = [], {"kaggle": False}
    def fake_run(cmd, **k):
        seen.append(cmd)
        if "--no-deps" in cmd:
            state["kaggle"] = True
            return NS(returncode=0, stderr="", stdout="")
        if cmd[-1] == "kaggle":
            return NS(returncode=1, stderr="Failed to build 'rpds-py'", stdout="")
        return NS(returncode=0, stderr="", stdout="")
    monkeypatch.setattr(subprocess, "run", fake_run)
    monkeypatch.setattr("shutil.which", lambda n: "/bin/kaggle" if state["kaggle"] else None)
    assert S.install_kaggle() == (True, "")
    assert any("--no-deps" in c for c in seen) and any("python-slugify" in c for c in seen)
    assert not any("jupytext" in " ".join(c) for c in seen)


def test_install_reports_reason_when_everything_fails(monkeypatch):
    import subprocess
    from types import SimpleNamespace as NS
    monkeypatch.setattr(subprocess, "run", lambda cmd, **k: NS(returncode=1, stderr="ag hatasi", stdout=""))
    monkeypatch.setattr("shutil.which", lambda n: None)
    ok, why = S.install_kaggle()
    assert not ok and "ag hatasi" in why
