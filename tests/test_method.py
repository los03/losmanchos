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
