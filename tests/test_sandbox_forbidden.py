"""SANDBOX_FORBIDDEN: tanimli olmali, yasaklilar kosulmadan reddedilmeli."""
import pytest

from agent import executor


@pytest.fixture
def no_exec(monkeypatch):
    ran = []
    monkeypatch.setattr(executor, "run", lambda cmd, timeout=None: ran.append(cmd) or "CALISTI")
    return ran


@pytest.mark.parametrize("code", [
    "import subprocess\nsubprocess.run(['ls'])",
    "import shutil\nshutil.rmtree('x')",
    "from shutil import rmtree\nrmtree('x')",
    "import os\nos.popen('ls')",
    "import os\nos.removedirs('a/b')",
    "import pty",
    "import ctypes",
    "import os\nos.system('ls')",          # mevcut os regex'i bozulmamis
])
def test_forbidden_rejected_without_running(code, no_exec):
    r = executor.run_python_sandbox(code)
    assert r.skipped and "yasak" in r.skipped
    assert r.exit_code == 1
    assert no_exec == []


@pytest.mark.parametrize("code", [
    "print('merhaba')",
    "import requests\nrequests.get('http://example.com')",   # ag bilincli serbest
    "import socket",
    "print(eval('1+1'))",                                      # eval serbest (kullanici karari)
    "x = 'subprocesses'  # kelime siniri: tam eslesme degil",
])
def test_allowed_reaches_execution(code, monkeypatch, tmp_path):
    ran = []
    monkeypatch.setattr(executor, "run", lambda cmd, timeout=None: ran.append(cmd) or "CALISTI")
    monkeypatch.setattr(executor.CONFIG, "work_dir", tmp_path, raising=False)
    assert executor.run_python_sandbox(code) == "CALISTI"
    assert len(ran) == 1


def test_forbidden_is_defined_and_nonempty():
    assert isinstance(executor.SANDBOX_FORBIDDEN, tuple) and executor.SANDBOX_FORBIDDEN
