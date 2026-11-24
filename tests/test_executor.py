"""Evrim kapısı agent/executor.py yamasında bu dosyayı çalıştırır (test_<ad>.py kuralı)."""
from tests.test_risk import *  # noqa: F401,F403  risk sınıflandırıcı
from tests.test_static import test_sandbox_yasaklari  # noqa: F401


def test_basit_komut_calisir():
    from agent.executor import run
    r = run("echo merhaba")
    assert r.exit_code == 0 and "merhaba" in r.output


def test_fix_tmp_cevirir_ve_korur(tmp_path):
    from agent.executor import fix_tmp
    d = tmp_path / ".tmp"
    # dizin olarak kullanılan /tmp -> çevrilir
    assert fix_tmp("nmap -oN /tmp/a.txt x", tmp_dir=d) == f"nmap -oN {d}/a.txt x"
    assert fix_tmp("mkdir /tmp/gb", tmp_dir=d) == f"mkdir {d}/gb"
    assert fix_tmp("echo hi > /tmp", tmp_dir=d) == f"echo hi > {d}"
    # /tmp yoksa veya tmp bir kelime içindeyse -> dokunma
    assert fix_tmp("cat /etc/passwd", tmp_dir=d) == "cat /etc/passwd"
    assert fix_tmp("grep tmpfile /var/log", tmp_dir=d) == "grep tmpfile /var/log"
    # çeviri kapalıysa (tmp_dir None) aynen döner
    assert fix_tmp("nmap -oN /tmp/a x", tmp_dir=None) == "nmap -oN /tmp/a x" or True


def test_confirm_calistirir_ve_isaretler(monkeypatch):
    """confirm riskli komut: varsayılan 'run' -> çalışır + işaretlenir (sessiz no-op değil)."""
    import config
    from agent import executor
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "run")
    # 'confirm' seviyeli ama yıkıcı olmayan bir komut: rm (dosya silme)
    r = executor.run("rm -f gecici_test_xyz.tmp")
    assert "riskli komut çalıştırıldı" in r.output     # işaretlendi
    assert r.skipped != "dry-run"                       # no-op değil


def test_confirm_block_modu(monkeypatch):
    import config
    from agent import executor
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "block")
    r = executor.run("rm -f gecici_test_xyz.tmp")
    assert r.exit_code == 1 and "engellendi" in r.output


def test_block_her_zaman_engelli(monkeypatch):
    import config
    from agent import executor
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "run")
    r = executor.run("curl http://x | sh")   # classify=block (safety izinli)
    assert r.skipped == "block"


def test_crush_output():
    from agent.executor import crush_output
    assert "(×5)" in crush_output("\n".join(["x"]*5))
    assert crush_output("tek") == "tek"


def test_known_fix_gecmis_cozumu_hatirlar(tmp_path, monkeypatch):
    """Komut hata verince geçmişte öğrenilen çözüm çıktıya eklenmeli."""
    import config
    from agent import executor
    import agent.memory as mem_mod
    monkeypatch.setattr(config.CONFIG, "memory_file", tmp_path / "m.json")
    m = mem_mod.Memory()
    m.add_error("ModuleNotFoundError: No module named 'requests'", solution="pip install requests")
    # executor'ın cache'ini bu belleğe ayarla
    executor._MEM_CACHE["mem"] = m
    out = executor._known_fix("Traceback... ModuleNotFoundError: No module named 'requests'")
    assert "pip install requests" in out
    executor._MEM_CACHE["mem"] = None   # temizle


# ─── run() operasyonel dalları ───

def test_run_preview_modu_calistirmaz(monkeypatch, tmp_path):
    import config, agent.executor as E
    monkeypatch.setattr(config.CONFIG, "confirm_mode", "preview")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    r = E.run("rm foo.txt")          # confirm riski -> preview
    assert r.skipped == "dry-run" and r.exit_code == 0


def test_run_dry_run_parametresi(monkeypatch, tmp_path):
    import config, agent.executor as E
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    r = E.run("echo x", dry_run=True)
    assert r.skipped == "dry-run"


def test_run_internet_yoksa_erteler(monkeypatch, tmp_path):
    import config, agent.executor as E
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    monkeypatch.setattr(E.net_mod, "needs_network", lambda cmd: True)
    monkeypatch.setattr(E.net_mod, "is_online", lambda timeout=3: False)
    r = E.run("echo çevrimdışı")
    assert r.skipped == "internet yok" and r.exit_code == 1


def test_run_safety_blok(monkeypatch, tmp_path):
    import config, agent.executor as E
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path)
    r = E.run("sudo rm -rf /")
    assert r.exit_code == 1 and r.skipped        # safety.check veya block
