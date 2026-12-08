"""Sistem kendi eksiğini TEŞHİS etsin: görev TAMAMLANMADIĞINDA raporda
'İHTİYAÇ / SONRAKİ ADIM' bölümü çıksın ve KULLANICIDAN ne gerektiğini (tarayıcı/Actions,
API anahtarı, canlı-veri) açıkça söylesin — sessizce 'yapılamadı' deyip susmak yok.
Kullanıcı kuralı: 'görev verdiğimde bunu tespit etmesi gerekmiyor mu'."""
from agent.method import MethodRunner as M
from agent.method_types import Observation, StepResult


def _runner():
    return M(client=None, expertise={"domain": "deneme"}, task="deneme")


def _res(idx, obs, kind="shell", resolved=False):
    return StepResult(step_idx=idx, action="x", observation=obs,
                      exec_kind=kind, exec_command="curl x", resolved=resolved)


def test_browser_yoksa_actions_ihtiyaci():
    r = _runner()
    obs = Observation(kind="no_response", reason="browser_unavailable",
                      detail="playwright burada yok; GitHub Actions'ta calistir")
    r.results = [_res(0, obs, kind="browser")]
    needs = r._detect_needs()
    assert any("Actions" in n for n in needs)


def test_401_api_anahtari_ihtiyaci():
    r = _runner()
    obs = Observation(kind="error_response", status=401, detail="unauthorized")
    r.results = [_res(0, obs, kind="http")]
    needs = r._detect_needs()
    assert any("API anahtar" in n or "token" in n for n in needs)


def test_sifir_sonuc_canli_veri_ihtiyaci():
    r = _runner()
    obs = Observation(kind="error_response", detail="exit=0 ama sonuc SIFIR",
                      extra={"output_zero_result": True})
    r.results = [_res(0, obs, kind="http")]
    needs = r._detect_needs()
    assert any("API" in n or "tarayıcı" in n for n in needs)


def test_ihtiyac_benzersiz_ve_sirali():
    r = _runner()
    o1 = Observation(kind="no_response", reason="browser_unavailable", detail="playwright yok")
    o2 = Observation(kind="no_response", reason="browser_unavailable", detail="playwright yok")
    r.results = [_res(0, o1, kind="browser"), _res(1, o2, kind="browser")]
    needs = r._detect_needs()
    assert len(needs) == 1  # aynı imza iki kez sayılmaz


def test_rapor_eksik_gorevi_ihtiyacla_bildirir():
    r = _runner()
    obs = Observation(kind="no_response", reason="browser_unavailable",
                      detail="playwright yok; Actions'ta calistir")
    r.results = [_res(0, obs, kind="browser", resolved=False)]
    rapor = r._format_report()
    assert "İHTİYAÇ / SONRAKİ ADIM" in rapor
    assert "Actions" in rapor


def test_tam_basarida_ihtiyac_bolumu_yok():
    r = _runner()
    obs = Observation(kind="success", detail="tamam")
    r.results = [_res(0, obs, kind="http", resolved=True)]
    rapor = r._format_report()
    assert "İHTİYAÇ / SONRAKİ ADIM" not in rapor


def test_bozuk_indirme_ihtiyaci():
    r = _runner()
    obs = Observation(kind="error_response", detail="indirilen dosya resim/binary DEGIL",
                      extra={"output_corrupt_download": True})
    r.results = [_res(0, obs, kind="shell")]
    needs = r._detect_needs()
    assert any("URL" in n or "kaynak" in n for n in needs)


def test_giris_duvari_ihtiyaci():
    """Sayfa giriş istiyorsa (login_required) kullanıcıya nasıl giriş ekleyeceğini söyler."""
    r = _runner()
    obs = Observation(kind="error_response", detail="sayfa giriş istiyor",
                      extra={"login_required": "ornek.com"})
    r.results = [_res(0, obs, kind="browser")]
    needs = r._detect_needs()
    assert any("GİRİŞ" in n and "sitelogin ekle ornek.com" in n for n in needs)


def test_giris_duvari_raporda_gorunur():
    r = _runner()
    obs = Observation(kind="error_response", detail="giriş",
                      extra={"login_required": "panel.site.com"})
    r.results = [_res(0, obs, kind="browser", resolved=False)]
    rapor = r._format_report()
    assert "İHTİYAÇ" in rapor and "panel.site.com" in rapor


def test_captcha_ihtiyaci_bypass_yok():
    """CAPTCHA farkedilince otomatik çözme ÖNERİLMEZ; kullanıcıya devredilir."""
    r = _runner()
    obs = Observation(kind="error_response", detail="captcha",
                      extra={"captcha_required": "site.com"})
    r.results = [_res(0, obs, kind="browser")]
    needs = r._detect_needs()
    assert any("CAPTCHA" in n and "sen çöz" in n for n in needs)
