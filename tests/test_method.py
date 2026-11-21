"""MethodRunner prompt boyutu: 'İçerik çok uzun' hatasına karşı sınırlar.

Gerçek senaryo: recon binlerce wayback URL/grup döndürdüğünde prompt patlıyordu.
Bu testler recon bloğunun ve her prompt'un bir karakter bütçesinde kaldığını doğrular.
Kapı agent/method.py yamasında bu dosyayı çalıştırır (test_<ad>.py kuralı)."""
from agent.method import (MethodRunner, RECON_MAX_GROUPS, RECON_MAX_CHARS,
                          PROMPT_MAX_CHARS)


def _runner(recon):
    return MethodRunner(client=None, expertise={"steps": []}, task="t", recon=recon)


def test_devasa_recon_blogu_sinirli():
    # 5000 farklı dizin, her birinde URL -> binlerce grup
    wayback = [f"http://h.com/dir{i}/page{j}.php?x={j}"
               for i in range(5000) for j in range(3)]
    r = _runner({"subdomains": ["a.h.com"], "ports": ["80", "443"], "wayback": wayback})
    block = r._recon_block()
    assert len(block) <= RECON_MAX_CHARS + 60, len(block)
    assert block.count("/ (") <= RECON_MAX_GROUPS + 2
    assert "grup daha" in block or "kisaltildi" in block


def test_recon_bos_ve_kucuk():
    assert _runner({})._recon_block() == ""
    small = _runner({"wayback": ["http://h.com/login", "http://h.com/api/v1/user"]})._recon_block()
    assert "login" in small and len(small) < RECON_MAX_CHARS


def test_prompt_ortadan_kirpilir():
    p = "BASLANGIC-GOREV\n" + ("x" * 50000) + "\nSON-TALIMAT-JSON"
    out = MethodRunner._truncate_prompt(p)
    assert len(out) <= PROMPT_MAX_CHARS + 120
    assert out.startswith("BASLANGIC-GOREV")      # görev korunur
    assert out.endswith("SON-TALIMAT-JSON")        # talimat korunur
    assert "kisaltildi" in out


def test_kisa_prompt_degismez():
    p = "kisa gorev"
    assert MethodRunner._truncate_prompt(p) == p


# --- güvenlik zemini: method yolu da executor ile aynı tabandan geçer ---

def _run():
    return MethodRunner(client=None, expertise={"steps": []}, task="t")


def test_guvenli_komut_calisir():
    o = _run()._exec_shell("echo MERHABA", "")
    assert o.kind in ("success", "info", "data", "empty", "neutral") or "MERHABA" in str(o.__dict__)
    assert not (o.extra or {}).get("blocked")


def test_yikici_komut_engellenir():
    for cmd in ("rm -rf /sdcard", "rm -rf /", "mkfs.ext4 /dev/block/x", "sudo rm x"):
        o = _run()._exec_shell(cmd, "")
        assert o.kind == "error_response" and (o.extra or {}).get("blocked"), cmd


def test_cikti_sirlari_maskelenir():
    o = _run()._exec_shell("echo 'ghp_AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA'", "")
    assert "ghp_AAAA" not in str(o.__dict__)


# --- StrategyMemory bağlı mı: işe yarayanı kaydet, benzer görevde göster ---

def test_strateji_ogrenilir_ve_prompta_gelir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import importlib, agent.strategy_memory as SM
    importlib.reload(SM)
    SM._STRATEGY = None   # tazele

    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"steps": [{"action": "nmap taramasi"}]},
                     task="testphp.vulnweb.com port taramasi yap")
    # iki adım: biri çözüldü biri değil
    r.results = [
        StepResult(0, "nmap -sV -oN out.txt testphp.vulnweb.com",
                   Observation("success"), resolved=True),
        StepResult(1, "basarisiz komut", Observation("error_response"), resolved=False),
    ]
    r._learn_strategy()
    saved = SM.get_strategy().data["strategies"]
    assert saved and "nmap -sV" in saved[0]["commands"][0]
    assert "basarisiz" not in str(saved[0]["commands"])   # sadece işe yarayan

    # benzer görevde strateji prompt'a gelir
    hint = SM.get_strategy().format_for_prompt("testphp.vulnweb.com port servis taramasi")
    assert "nmap -sV" in hint


def test_iseyarayan_yoksa_strateji_kaydedilmez(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    import importlib, agent.strategy_memory as SM
    importlib.reload(SM); SM._STRATEGY = None
    from agent.method import MethodRunner, StepResult, Observation
    r = MethodRunner(client=None, expertise={"steps": []}, task="hepsi coktu")
    r.results = [StepResult(0, "x", Observation("error_response"), resolved=False)]
    r._learn_strategy()
    assert SM.get_strategy().data["strategies"] == []
