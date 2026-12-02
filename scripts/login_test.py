"""Actions canli login testi — gercek tarayici gezinti + form + login zincirini kanitlar.

Herkese acik, otomasyon-pratigi icin yapilmis bir test sitesinde (the-internet.herokuapp.com)
bilinen demo kullanicisiyla login dener. GERCEK bir hesap/parola DEGIL; sadece gezinti+yaz+
tikla+oturum zincirinin calistigini dogrular. 'secure area' gorulurse login basarili.
"""
from tools.tarayici import (tarayici_git, tarayici_yaz, tarayici_tikla,
                            tarayici_bak, tarayici_kapat)

URL = "https://the-internet.herokuapp.com/login"
KULLANICI = "tomsmith"
PAROLA = "SuperSecretPassword!"       # sitenin herkese acik demo bilgisi


def main() -> int:
    print("GIT   :", tarayici_git(URL)[:160])
    print("USER  :", tarayici_yaz("#username", KULLANICI)[:80])
    print("PASS  :", tarayici_yaz("#password", PAROLA)[:80])
    print("TIKLA :", tarayici_tikla("Login")[:200])
    sonuc = tarayici_bak()
    print("SONUC :", sonuc[:300])
    tarayici_kapat()
    gecti = "secure area" in sonuc.lower()
    print("==> LOGIN", "GECTI ✓" if gecti else "GECMEDI ✗")
    return 0 if gecti else 1


if __name__ == "__main__":
    raise SystemExit(main())
