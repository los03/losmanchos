"""GitHub Actions tarayici surucusu: TARAYICI_URL'ye gider, istege bagli TARAYICI_TIKLA
metnine tiklar, render edilmis sonucu live/tarayici_son.txt'ye yazar (workflow push eder).

Her sey Actions'ta doner: gercek Playwright+chromium orada calisir, sonuc git uzerinden
Termux/web yuzeylerine akar. Yerelde/Termux'ta da calisir ama asil ev Actions.
"""
import os
import time
from pathlib import Path

from tools.tarayici import tarayici_git, tarayici_tikla, tarayici_yaz, tarayici_kapat


def main() -> int:
    url = (os.environ.get("TARAYICI_URL") or "").strip()
    tikla = (os.environ.get("TARAYICI_TIKLA") or "").strip()
    alan = (os.environ.get("TARAYICI_YAZ_ALAN") or "").strip()
    deger = (os.environ.get("TARAYICI_YAZ_DEGER") or "").strip()
    if not url:
        print("TARAYICI_URL bos"); return 1

    bolum = [f"GIT {url}", tarayici_git(url)]
    if alan:
        bolum += [f"\nYAZ {alan} = {deger}", tarayici_yaz(alan, deger)]
    if tikla:
        bolum += [f"\nTIKLA {tikla}", tarayici_tikla(tikla)]
    tarayici_kapat()

    govde = "\n".join(bolum)
    ts = time.strftime("%FT%TZ", time.gmtime())
    Path("live").mkdir(exist_ok=True)
    Path("live/tarayici_son.txt").write_text(
        f"# tarayici sonuc {ts}\n# url={url} tikla={tikla!r}\n\n{govde}\n", encoding="utf-8")
    print(govde[:800])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
