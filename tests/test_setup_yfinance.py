"""tools/setup_yfinance.py: pip/pkg/alt süreç mock'lu; adım sırası ve geri dönüş mantığı."""
import subprocess

import pytest

from tools import setup_yfinance as Y


class _R:
    def __init__(self, rc=0, out="", err=""):
        self.returncode, self.stdout, self.stderr = rc, out, err


def test_run_basarili_ve_zaman_asimi(monkeypatch):
    monkeypatch.setattr(Y.subprocess, "run", lambda *a, **k: _R(0, "tamam"))
    assert Y.run("echo x").returncode == 0

    def tmo(*a, **k):
        raise subprocess.TimeoutExpired("x", 1)
    monkeypatch.setattr(Y.subprocess, "run", tmo)
    assert Y.run("yavas", timeout=1) is None


def test_run_check_hata_firlatir(monkeypatch):
    monkeypatch.setattr(Y.subprocess, "run", lambda *a, **k: _R(2, "", "kotu"))
    assert Y.run("x").returncode == 2           # check=False: sessiz
    with pytest.raises(RuntimeError):
        Y.run("x", check=True)


def test_run_uzun_cikti_son_2000_karakter(monkeypatch, capsys):
    monkeypatch.setattr(Y.subprocess, "run", lambda *a, **k: _R(0, "a" * 5000 + "SON"))
    Y.run("x")
    out = capsys.readouterr().out
    assert out.count("a") <= 2000 and "SON" in out


def test_pip_has_returncode_a_bakar(monkeypatch):
    monkeypatch.setattr(Y.subprocess, "run", lambda *a, **k: _R(0))
    assert Y.pip_has("numpy") is True
    monkeypatch.setattr(Y.subprocess, "run", lambda *a, **k: _R(1))
    assert Y.pip_has("numpy") is False


def test_step_system_deps_termux_degilse_atlar(monkeypatch, capsys):
    monkeypatch.setattr(Y, "have_cmd", lambda n: False)
    monkeypatch.setattr(Y, "run", lambda *a, **k: pytest.fail("pkg yokken komut çalışmamalı"))
    Y.step_system_deps()
    assert "skip" in capsys.readouterr().out


def test_step_numeric_kurulu_olani_atlar(monkeypatch):
    cmds = []
    monkeypatch.setattr(Y, "pip_has", lambda p: p == "numpy")
    monkeypatch.setattr(Y, "run", lambda c, **k: cmds.append(c))
    Y.step_numeric()
    assert len(cmds) == 1 and "pandas" in cmds[0] and "--only-binary=:all:" in cmds[0]


def test_step_yfinance_kuruluysa_true(monkeypatch):
    monkeypatch.setattr(Y, "pip_has", lambda p: True)
    monkeypatch.setattr(Y, "run", lambda *a, **k: pytest.fail("kuruluyken kurulum yok"))
    assert Y.step_yfinance() is True


def test_step_yfinance_no_deps_yedegi(monkeypatch):
    cmds = []
    kurulu = set()

    def has(p):
        return p in kurulu

    def run(c, **k):
        cmds.append(c)
        if "--no-deps yfinance" in c:
            kurulu.add("yfinance")
    monkeypatch.setattr(Y, "pip_has", has)
    monkeypatch.setattr(Y, "run", run)
    assert Y.step_yfinance() is True
    assert any("--no-deps yfinance" in c for c in cmds)
    # eksik bağımlılıklar tek tek denendi
    assert any("multitasking" in c for c in cmds) and any("websockets" in c for c in cmds)


def test_verify_returncode(monkeypatch):
    monkeypatch.setattr(Y, "run", lambda c, **k: _R(0))
    assert Y.verify() is True
    monkeypatch.setattr(Y, "run", lambda c, **k: _R(1))
    assert Y.verify() is False
    monkeypatch.setattr(Y, "run", lambda c, **k: None)       # zaman aşımı
    assert Y.verify() is False


def test_main_zaten_calisiyor(monkeypatch):
    monkeypatch.setattr(Y, "pip_has", lambda p: True)
    monkeypatch.setattr(Y, "verify", lambda: True)
    for n in ("step_system_deps", "step_pip_upgrade", "step_numeric", "step_lxml", "step_curl_cffi", "step_yfinance"):
        monkeypatch.setattr(Y, n, lambda *a, **k: pytest.fail("çalışıyorken kurulum adımı olmamalı"))
    assert Y.main() == 0


def test_main_adimlar_sirayla_ve_basari(monkeypatch):
    sira = []
    monkeypatch.setattr(Y, "pip_has", lambda p: False)
    for n in ("step_system_deps", "step_pip_upgrade", "step_numeric", "step_lxml", "step_curl_cffi"):
        monkeypatch.setattr(Y, n, (lambda n=n: sira.append(n)))
    monkeypatch.setattr(Y, "step_yfinance", lambda: sira.append("step_yfinance") or True)
    monkeypatch.setattr(Y, "verify", lambda: True)
    assert Y.main() == 0
    assert sira == ["step_system_deps", "step_pip_upgrade", "step_numeric", "step_lxml",
                    "step_curl_cffi", "step_yfinance"]


def test_main_kurulamazsa_1(monkeypatch):
    monkeypatch.setattr(Y, "pip_has", lambda p: False)
    for n in ("step_system_deps", "step_pip_upgrade", "step_numeric", "step_lxml", "step_curl_cffi"):
        monkeypatch.setattr(Y, n, lambda: None)
    monkeypatch.setattr(Y, "step_yfinance", lambda: False)
    assert Y.main() == 1
