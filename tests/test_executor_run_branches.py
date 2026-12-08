"""executor.run dal davranış kilidi (refaktör öncesi eski kodda yeşil yazıldı): her çıkış yolu."""
import subprocess

import pytest

import config
from agent import executor as E


class FakeMem:
    def __init__(self):
        self.added = []

    def lookup_solution(self, _t):
        return ""

    def add_error(self, *a, **k):
        self.added.append((a, k))


@pytest.fixture(autouse=True)
def iso(monkeypatch, tmp_path):
    monkeypatch.setattr(E, "_check_deps", lambda c: [])
    monkeypatch.setattr(E.net_mod, "needs_network", lambda c: False)
    monkeypatch.setattr(E.backup_mod, "auto_backup", lambda c: [])
    monkeypatch.setattr(E, "_known_fix", lambda t: "")
    monkeypatch.setattr(E, "_risk_log", lambda *a, **k: None)
    monkeypatch.setattr(E, "_MEM_CACHE", {"mem": FakeMem()})
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)


def test_safety_blocks(monkeypatch):
    monkeypatch.setattr(E.safety, "check", lambda c: (False, "nope"))
    r = E.run("echo hi")
    assert (r.exit_code, r.skipped, r.output) == (1, "nope", "nope")


def test_risk_block(monkeypatch):
    monkeypatch.setattr(E, "classify_risk", lambda c: "block")
    r = E.run("echo hi")
    assert r.skipped == "block" and r.exit_code == 1


def test_confirm_block_and_preview(monkeypatch):
    monkeypatch.setattr(E, "classify_risk", lambda c: "confirm")
    monkeypatch.setattr(E, "_dry_run_preview", lambda c: "ÖNİZLEME")
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "block")
    assert E.run("echo hi").skipped == "confirm-block"
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "preview")
    r = E.run("echo hi")
    assert r.skipped == "dry-run" and r.output == "ÖNİZLEME" and r.exit_code == 0


def test_confirm_run_marks_output(monkeypatch):
    monkeypatch.setattr(E, "classify_risk", lambda c: "confirm")
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "run")
    r = E.run("echo hi")
    assert r.exit_code == 0 and r.output.startswith("⚠ riskli komut çalıştırıldı") and "hi" in r.output


def test_dry_run(monkeypatch):
    monkeypatch.setattr(E, "_dry_run_preview", lambda c: "PREV")
    r = E.run("echo hi", dry_run=True)
    assert r.skipped == "dry-run" and r.output == "PREV"


def test_missing_deps(monkeypatch):
    monkeypatch.setattr(E, "_check_deps", lambda c: ["foo", "bar"])
    r = E.run("echo hi")
    assert r.exit_code == 1 and r.skipped == "eksik: foo, bar" and "pkg install foo bar" in r.output


def test_offline_defers(monkeypatch):
    monkeypatch.setattr(E.net_mod, "needs_network", lambda c: True)
    monkeypatch.setattr(E.net_mod, "is_online", lambda: False)
    r = E.run("echo hi")
    assert r.skipped == "internet yok" and r.exit_code == 1


def test_timeout_marks(tmp_path):
    r = E.run("sleep 5", timeout=1)
    assert r.timed_out and r.exit_code == -1 and "Zaman aşımı (1s)" in r.output


def test_smart_limit_cat_and_ls(tmp_path):
    f = tmp_path / "big.txt"
    f.write_text("\n".join(f"l{i}" for i in range(100)))
    r = E.run(f"cat {f}", cwd=tmp_path)
    assert "TOPLAM: 101 satır" in r.output or "TOPLAM: 100 satır" in r.output
    assert "apk_read_snippet" in r.output and "l99" not in r.output
    d = tmp_path / "d"; d.mkdir()
    for i in range(50):
        (d / f"f{i}").write_text("x")
    r = E.run(f"ls {d}", cwd=tmp_path)
    assert "daha var" in r.output and "| head -20" in r.output


def test_output_limit(monkeypatch):
    monkeypatch.setattr(config.CONFIG, "output_limit", 20)
    r = E.run("echo " + "a" * 100)
    assert "(çıktı sınırı aşıldı)" in r.output and len(r.output) < 80


def test_backups_noted(monkeypatch):
    monkeypatch.setattr(E.backup_mod, "auto_backup", lambda c: ["a", "b"])
    r = E.run("echo hi")
    assert "💾 2 yedek alındı" in r.output and r.backups == ["a", "b"]


def test_known_fix_hint_on_failure(monkeypatch):
    monkeypatch.setattr(E, "_known_fix", lambda t: "şunu yap")
    r = E.run("echo boom; exit 3")
    assert r.exit_code == 3 and "💡 Bilinen çözüm (geçmişten): şunu yap" in r.output
    ok = E.run("echo fine")
    assert "Bilinen çözüm" not in ok.output


def test_popen_failure(monkeypatch):
    def boom(*a, **k):
        raise OSError("yok")
    monkeypatch.setattr(E.subprocess, "Popen", boom)
    r = E.run("echo hi")
    assert r.exit_code == 1 and r.output.startswith("Başlatma hatası: yok")


class FakeProc:
    pid = 123

    def __init__(self, polled, rc=0):
        self._polled, self.returncode = polled, rc

    def poll(self):
        return self._polled


def test_apktool_background(monkeypatch, tmp_path):
    monkeypatch.setattr(E.time, "sleep", lambda s: None)
    monkeypatch.setattr(E.subprocess, "Popen", lambda *a, **k: FakeProc(None))
    r = E.run("apktool d x.apk")
    assert r.exit_code == 0 and "Arka planda başladı (PID 123)" in r.output
    def fast(*a, **k):
        k["stdout"].write("bitti-log"); k["stdout"].flush()
        return FakeProc(0, 7)
    monkeypatch.setattr(E.subprocess, "Popen", fast)
    r = E.run("apktool b x")
    assert r.exit_code == 7 and r.output == "bitti-log"


MISSING = "python3 -c \"import sys; sys.stderr.write(\\\"No module named 'zzmod'\\\\n\\\"); sys.exit(1)\""


def test_missing_module_skip(monkeypatch):
    monkeypatch.setattr("agent.pipguard.decide", lambda m, c: ("skip", "yasak"))
    r = E.run(MISSING)
    assert r.exit_code == 1 and "No module named 'zzmod'" in r.output


def test_missing_module_local_retry(monkeypatch):
    monkeypatch.setattr("agent.pipguard.decide", lambda m, c: ("local", ""))
    calls = []
    monkeypatch.setattr(E, "_run_shell", lambda cmd, cwd, timeout: (calls.append(cmd) or ("yerel-ok\n", 0)))
    r = E.run(MISSING)
    assert r.exit_code == 0 and r.output == "yerel-ok" and len(calls) == 1


def test_missing_module_install_and_learn(monkeypatch):
    monkeypatch.setattr("agent.pipguard.decide", lambda m, c: ("install", "zzdist"))
    seq = []

    def shell(cmd, cwd, timeout):
        seq.append(cmd)
        return ("installed", 0) if len(seq) == 1 else ("sonuç-ok\n", 0)
    monkeypatch.setattr(E, "_run_shell", shell)
    r = E.run(MISSING)
    assert r.exit_code == 0 and r.output == "sonuç-ok" and len(seq) == 2 and "zzdist" in seq[0]
    assert len(E._MEM_CACHE["mem"].added) == 1


def test_missing_module_install_fails(monkeypatch):
    monkeypatch.setattr("agent.pipguard.decide", lambda m, c: ("install", "zzdist"))
    monkeypatch.setattr(E, "_run_shell", lambda cmd, cwd, timeout: ("pip patladı", 1))
    r = E.run(MISSING)
    assert r.exit_code == 1 and "No module named 'zzmod'" in r.output
    assert E._MEM_CACHE["mem"].added == []


def test_fix_tmp_yalniz_kok_tmp_cevrilir(tmp_path):
    """Termux'ta tmp_path .../usr/tmp/... altında: 'usr/tmp' /tmp sanılıp bozulmamalı."""
    w = tmp_path / "w"
    assert E.fix_tmp("ls /tmp/x", w) == f"ls {w}/x"
    assert E.fix_tmp("cp a /tmp", w) == f"cp a {w}"
    assert E.fix_tmp("nmap -oN=/tmp/x", w) == f"nmap -oN={w}/x"
    for degismez in ("cat /data/data/com.termux/files/usr/tmp/p/big.txt",
                     "cat $PREFIX/tmp/a", "cat ${PREFIX}/tmp/a", "cat ~/tmp/a", "cat ../tmp/a"):
        assert E.fix_tmp(degismez, w) == degismez


def test_hang_prone_komut_kisa_timeout(monkeypatch):
    """termux-* API komutu açık timeout verilmediyse kısa tavana (_HANG_CAP) çekilir;
    normal komut CONFIG.cmd_timeout kullanır (gerçek: termux-battery-status 200s asıldı)."""
    seen = {}

    def _fake_fg(command, cwd, timeout):
        seen["t"] = timeout
        return (None, "ok", 0, False)

    monkeypatch.setattr(E, "_exec_foreground", _fake_fg)
    monkeypatch.setattr(config.CONFIG, "cmd_timeout", 200)

    E.run("termux-battery-status")
    assert seen["t"] == E._HANG_CAP          # 200 değil ~20

    E.run("echo merhaba")
    assert seen["t"] == 200                  # normal komut tam süre

    E.run("termux-battery-status", timeout=120)
    assert seen["t"] == 120                  # açık timeout'a saygı
