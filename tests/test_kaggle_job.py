"""agent/kaggle_job.py: kimlik, metadata, bekleme döngüsü, maskeleme (kaggle CLI taklit)."""
import json
import subprocess
import time
import pytest
import agent.kaggle_job as K


class FakeRun:
    def __init__(self, statuses, fail_output=False):
        self.calls, self.statuses, self.fail_output, self.meta = [], list(statuses), fail_output, None

    def __call__(self, cmd, **kw):
        self.calls.append(cmd)
        sub = cmd[1:3]
        if sub == ["kernels", "push"]:
            self.meta = json.loads(open(cmd[-1] + "/kernel-metadata.json").read())
            return subprocess.CompletedProcess(cmd, 0, "pushed", "")
        if sub == ["kernels", "status"]:
            return subprocess.CompletedProcess(cmd, 0, f'u/x has status "KernelWorkerStatus.{self.statuses.pop(0)}"', "")
        if sub == ["datasets", "create"] or sub == ["datasets", "version"]:
            self.ds_files = sorted(x for x in __import__("os").listdir(cmd[4]))
            return subprocess.CompletedProcess(cmd, 0, "ok", "")
        if sub == ["datasets", "status"]:
            return subprocess.CompletedProcess(cmd, 0, "ready", "")
        if sub == ["datasets", "files"]:
            assert "--page-size" in cmd  # sayfalama: 20'den fazla wheel listelenmeli
            return subprocess.CompletedProcess(cmd, 0, "\n".join(getattr(self, "ds_files", [])), "")
        if sub == ["kernels", "output"]:
            if self.fail_output:
                return subprocess.CompletedProcess(cmd, 1, "", "SECRETKEY boom")
            open(cmd[-1] + "/out.txt", "w").write("hi")
            return subprocess.CompletedProcess(cmd, 0, "", "")
        return subprocess.CompletedProcess(cmd, 0, "ok", "")


@pytest.fixture(autouse=True)
def creds(monkeypatch, tmp_path):
    monkeypatch.setenv("KAGGLE_USERNAME", "u")
    monkeypatch.setenv("KAGGLE_KEY", "SECRETKEY")
    monkeypatch.setenv("HOME", str(tmp_path))


def test_no_creds(monkeypatch):
    monkeypatch.delenv("KAGGLE_KEY")
    with pytest.raises(K.KaggleError):
        K.ping()


def test_run_success(monkeypatch, tmp_path):
    f = FakeRun(["RUNNING", "COMPLETE"])
    monkeypatch.setattr(K.subprocess, "run", f)
    r = K.run_script("print(1)", slug="My Job_1", gpu=True, out_dir=tmp_path / "o", _sleep=lambda s: None)
    assert r["status"] == "COMPLETE" and r["ref"] == "u/my-job-1" and "out.txt" in r["files"]
    assert f.meta["enable_gpu"] is True and f.meta["is_private"] is True and f.meta["id"] == "u/my-job-1"


def test_run_error_status(monkeypatch, tmp_path):
    monkeypatch.setattr(K.subprocess, "run", FakeRun(["ERROR"]))
    with pytest.raises(K.KaggleError):
        K.run_script("x", out_dir=tmp_path / "o", _sleep=lambda s: None)


def test_timeout(monkeypatch, tmp_path):
    monkeypatch.setattr(K.subprocess, "run", FakeRun(["RUNNING"] * 50))
    with pytest.raises(K.KaggleError):
        K.run_script("x", timeout=0, out_dir=tmp_path / "o", _sleep=lambda s: None)


def test_key_is_masked(monkeypatch, tmp_path):
    monkeypatch.setattr(K.subprocess, "run", FakeRun(["COMPLETE"], fail_output=True))
    with pytest.raises(K.KaggleError) as e:
        K.run_script("x", out_dir=tmp_path / "o", _sleep=lambda s: None)
    assert "SECRETKEY" not in str(e.value)


def test_read_stdout_parses_log(tmp_path):
    (tmp_path / "a.log").write_text(json.dumps([
        {"stream_name": "stderr", "data": "warn"}, {"stream_name": "stdout", "data": "merhaba\n"},
        {"stream_name": "stdout", "data": "dunya"}]))
    assert K.read_stdout(tmp_path) == "merhaba\ndunya"
    assert K.read_stdout(tmp_path / "yok") == ""


def test_tools_registered_and_safe_without_creds(monkeypatch):
    monkeypatch.delenv("KAGGLE_KEY")
    from tools import kaggle_tools as T
    assert "Kaggle hatası" in T.kaggle_ping()
    assert "Kaggle hatası" in T.kaggle_run("print(1)")


def test_skill_has_frontmatter():
    import pathlib
    t = (pathlib.Path(__file__).resolve().parent.parent / "skills" / "kaggle-is" / "SKILL.md").read_text()
    assert t.startswith("---") and "name: kaggle-is" in t and "tags:" in t


def test_files_become_private_dataset_source(monkeypatch, tmp_path):
    f = FakeRun(["COMPLETE"])
    monkeypatch.setattr(K.subprocess, "run", f)
    apk = tmp_path / "app.apk"; apk.write_bytes(b"PK")
    K.run_script("x", slug="apk1", out_dir=tmp_path / "o", files=[apk], _sleep=lambda s: None)
    assert f.meta["dataset_sources"] == ["u/apk1-data"]
    assert "app.apk" in f.ds_files and "dataset-metadata.json" in f.ds_files


def test_dataset_exists_uses_version(monkeypatch, tmp_path):
    f = FakeRun(["COMPLETE"]); orig = f.__call__
    def run(cmd, **kw):
        if cmd[1:3] == ["datasets", "create"]:
            return subprocess.CompletedProcess(cmd, 1, "", "409 already exists")
        return orig(cmd, **kw)
    monkeypatch.setattr(K.subprocess, "run", run)
    a = tmp_path / "a.bin"; a.write_bytes(b"1")
    K.run_script("x", slug="apk2", out_dir=tmp_path / "o", files=[a], _sleep=lambda s: None)


def test_upload_dataset_default_wait_covers_large_wheelhouse():
    """Regresyon: androguard wheelhouse (~28MB/40 dosya) Kaggle'da işlenmesi 600s'den uzun sürebiliyordu
    (canlı: c80518f, 9f62b8e -> 'dataset hazır olmadı'); varsayılan bekleme büyütüldü."""
    import inspect
    sig = inspect.signature(K._upload_dataset)
    assert sig.parameters["wait"].default >= 1200
    assert sig.parameters["poll"].default >= 15
    assert inspect.signature(K.run_script).parameters["ds_wait"].default >= 1200


def test_run_script_forwards_ds_wait(monkeypatch, tmp_path):
    f = FakeRun(["COMPLETE"])
    monkeypatch.setattr(K.subprocess, "run", f)
    seen = {}
    orig = K._upload_dataset

    def spy(env, name, files, _sleep=time.sleep, wait=1200, poll=15):
        seen["wait"] = wait
        return orig(env, name, files, _sleep, wait, poll)

    monkeypatch.setattr(K, "_upload_dataset", spy)
    a = tmp_path / "app.apk"; a.write_bytes(b"PK")
    K.run_script("x", slug="apk4", out_dir=tmp_path / "o", files=[a], _sleep=lambda s: None, ds_wait=42)
    assert seen["wait"] == 42


def test_dataset_waits_until_all_files_listed(monkeypatch, tmp_path):
    """Regresyon: 'ready' eski sürüm için döner; wheel'ler listede görünmeden kernel başlamamalı."""
    f = FakeRun(["COMPLETE"]); orig = f.__call__; n = {"files": 0}
    def run(cmd, **kw):
        if cmd[1:3] == ["datasets", "files"]:
            n["files"] += 1
            body = "app.apk" if n["files"] < 3 else "app.apk\nandroguard-4.whl"
            return subprocess.CompletedProcess(cmd, 0, body, "")
        return orig(cmd, **kw)
    monkeypatch.setattr(K.subprocess, "run", run)
    a = tmp_path / "app.apk"; a.write_bytes(b"PK"); w = tmp_path / "androguard-4.whl"; w.write_bytes(b"W")
    K.run_script("x", slug="apk3", out_dir=tmp_path / "o", files=[a, w], _sleep=lambda s: None)
    assert n["files"] >= 3
