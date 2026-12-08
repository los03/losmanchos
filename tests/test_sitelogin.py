"""agent.sitelogin testleri — kimlik deposu, giriş-duvarı tespiti, heuristik giriş (sahte sayfa)."""
import importlib

sl = importlib.import_module("agent.sitelogin")


# ---- kimlik deposu ----
def test_ekle_al_sil(tmp_path):
    assert sl.ekle("https://ornek.com/giris", "ad", "parola", base=tmp_path)["ok"] is True
    assert sl.var_mi("ornek.com", base=tmp_path) is True
    c = sl.al("www.ornek.com", base=tmp_path)            # www ve URL normalize edilir
    assert c["kullanici"] == "ad" and c["parola"] == "parola"
    assert sl.sil("ornek.com", base=tmp_path)["ok"] is True
    assert sl.var_mi("ornek.com", base=tmp_path) is False


def test_ekle_dogrulama(tmp_path):
    assert sl.ekle("gecersiz", "a", "b", base=tmp_path)["ok"] is False      # alan adı noktasız
    assert sl.ekle("ornek.com", "", "b", base=tmp_path)["ok"] is False       # kullanıcı yok


def test_listele_parola_dondurmez(tmp_path):
    sl.ekle("a.com", "u1", "p1", base=tmp_path)
    sl.ekle("b.com", "u2", "p2", base=tmp_path)
    lst = sl.listele(base=tmp_path)
    assert {x["site"] for x in lst} == {"a.com", "b.com"}
    assert all("parola" not in x for x in lst)


def test_parola_diskte_ama_gitignore_disinda_degil(tmp_path):
    sl.ekle("c.com", "u", "parolaGIZLI", base=tmp_path)
    raw = (tmp_path / "state" / "site_creds.json").read_text(encoding="utf-8")
    assert "parolaGIZLI" in raw   # yerelde saklanır (0600); gerçek repo'da state/ gitignore'lu


# ---- giriş-duvarı tespiti ----
def test_duvar_url():
    assert sl.giris_duvari_mi(url="https://x.com/account/login") is True
    assert sl.giris_duvari_mi(url="https://x.com/urunler") is False


def test_duvar_metin():
    assert sl.giris_duvari_mi(icerik="Lütfen giriş yapın") is True
    assert sl.giris_duvari_mi(icerik="Sign in to continue") is True
    assert sl.giris_duvari_mi(icerik="Ürün listesi ve fiyatlar") is False


class _FakeLoc:
    def __init__(self, n=1, rec=None, name=""):
        self._n = n; self.rec = rec if rec is not None else []; self.name = name
        self.first = self
    def count(self): return self._n
    def fill(self, val, timeout=0): self.rec.append(("fill", self.name, val))
    def click(self, timeout=0): self.rec.append(("click", self.name))


class _FakePage:
    def __init__(self, has=("input[type=password]", "input[type=email]", "button[type=submit]")):
        self.has = set(has); self.rec = []
    def locator(self, sel):
        return _FakeLoc(1 if sel in self.has else 0, self.rec, sel)
    def wait_for_load_state(self, *a, **k): pass


def test_duvar_sayfa_parola_alani():
    assert sl.giris_duvari_mi(sayfa=_FakePage()) is True
    assert sl.giris_duvari_mi(sayfa=_FakePage(has=())) is False


# ---- heuristik giriş ----
def test_giris_yap_kimlik_yoksa_ihtiyac(tmp_path):
    r = sl.giris_yap("yok.com", _FakePage(), base=tmp_path)
    assert r["ok"] is False and r.get("ihtiyac") == "yok.com"


def test_giris_yap_doldurur_ve_gonderir(tmp_path):
    sl.ekle("site.com", "benim_ad", "benim_parola", base=tmp_path)
    page = _FakePage()
    r = sl.giris_yap("site.com", page, base=tmp_path)
    assert r["ok"] is True and r["kullanici"] == "benim_ad"
    # parola + kullanıcı dolduruldu, gönderildi
    fills = [x for x in page.rec if x[0] == "fill"]
    assert ("fill", "input[type=password]", "benim_parola") in fills
    assert any(x == ("fill", "input[type=email]", "benim_ad") for x in fills)
    assert any(x[0] == "click" for x in page.rec)


def test_giris_sonucu_parola_icermez(tmp_path):
    sl.ekle("s2.com", "u", "COKGIZLI", base=tmp_path)
    r = sl.giris_yap("s2.com", _FakePage(), base=tmp_path)
    assert "COKGIZLI" not in json_str(r)


def json_str(o):
    import json
    return json.dumps(o, ensure_ascii=False)


# ---- CAPTCHA/2FA: çözmeyiz, farkederiz ----
def test_captcha_metin():
    assert sl.captcha_var_mi(icerik="Lütfen reCAPTCHA doğrulamasını tamamlayın") is True
    assert sl.captcha_var_mi(icerik="I'm not a robot") is True
    assert sl.captcha_var_mi(icerik="İki aşamalı doğrulama kodu") is True
    assert sl.captcha_var_mi(icerik="Ürün fiyat listesi") is False


def test_captcha_sayfa_secici():
    class P:
        def __init__(self, has): self.has = set(has)
        def locator(self, sel):
            class L:
                def __init__(s, n): s.n = n
                def count(s): return s.n
            return L(1 if sel in self.has else 0)
    assert sl.captcha_var_mi(sayfa=P([".g-recaptcha"])) is True
    assert sl.captcha_var_mi(sayfa=P([])) is False
