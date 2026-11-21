"""Uzun ama meşru komutlar beklenirken heartbeat atılmalı; komutun kendi timeout'u yine geçerli."""
import subprocess
import sys

import pytest

from agent import heartbeat


def _popen(code):
    return subprocess.Popen([sys.executable, "-c", code], stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, text=True)


def test_uzun_komut_boyunca_beat(monkeypatch):
    beats = []
    monkeypatch.setattr(heartbeat, "beat", lambda: beats.append(1))
    p = _popen("import time; time.sleep(1.2); print('bitti')")
    out, _ = heartbeat.communicate(p, timeout=10, step=0.3)
    assert out.strip() == "bitti" and p.returncode == 0
    assert len(beats) >= 3


def test_komut_kendi_timeoutunda_yine_patlar(monkeypatch):
    monkeypatch.setattr(heartbeat, "beat", lambda: None)
    p = _popen("import time; time.sleep(30)")
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            heartbeat.communicate(p, timeout=0.8, step=0.2)
    finally:
        p.kill()
        p.wait()


def test_exec_shell_uzun_komutta_beat(monkeypatch):
    from agent import method
    beats = []
    monkeypatch.setattr(heartbeat, "beat", lambda: beats.append(1))
    m = method.MethodRunner.__new__(method.MethodRunner)
    obs = m._exec_shell("sleep 1; echo tamam", "")
    assert "tamam" in (obs.body_excerpt or "")
    assert len(beats) >= 1
