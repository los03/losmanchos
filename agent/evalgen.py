"""Genel yetenek (ezber-karşıtı) değerlendirme: SABİT cevaplı görevler yerine tohumla (seed) ÜRETİLEN görev aileleri.

Neden: evalset.TASKS sabit veri/cevap içerir ('50', 'Veli', fib=55) -> ajan/evrim cevabı ezberleyebilir ya da
tek alana (dosya+python) aşırı uyabilir. Burada her koşuda veri, parametre ve beklenen cevap rastgele üretilir
(cevap `ref` ile değil verinin KENDİSİNDEN hesaplanır); alanlar birbirinden farklıdır: sayı, csv, log/regex, json,
kod üretimi, hata ayıklama, tarih, dosya sistemi, metin, git, dönüşüm. Aynı beceri, her seferinde farklı örnek.

  python -m agent.evalgen run [--seed N] [--only id,id]   # ajanı koşturur; state/eval_genel.jsonl'a yazar
  python -m agent.evalgen show                            # seed + görev listesi (ajansız)
"""
import json
import random
import shutil
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

from agent import evalset as E

_ADLAR = ["Ali", "Veli", "Ayse", "Can", "Deniz", "Ece", "Fatma", "Gul", "Hasan", "Ilker", "Jale", "Kemal"]
_SEHIR = ["Ankara", "Izmir", "Bursa", "Adana", "Konya"]
_KEL = ["elma", "armut", "kiraz", "muz", "ayva", "nar", "incir", "erik", "dut", "kavun"]


def _t(id_, prompt, setup, check, ref):
    return {"id": id_, "prompt": prompt, "setup": setup, "check": check, "ref": ref, "gen": True}


def _sayi_filtre(r):
    nums = [r.randint(1, 99) for _ in range(r.randint(8, 14))]
    esik = r.randint(20, 70)
    want = str(sum(x for x in nums if x > esik))
    return _t("g_sayi", f"sayilar.txt'deki {esik} DEGERINDEN BUYUK sayilarin toplamini sonuc.txt'ye yaz (yalnizca sayi).",
              lambda d: E._w(d, "sayilar.txt", "\n".join(map(str, nums)) + "\n"),
              lambda d: E._r(d, "sonuc.txt") == want, lambda d: E._w(d, "sonuc.txt", want))


def _csv_grup(r):
    rows = [(r.choice(_ADLAR) + str(i), r.choice(_SEHIR), r.randint(40, 100)) for i in range(r.randint(8, 14))]
    sehir = r.choice([x[1] for x in rows])
    best = max((x for x in rows if x[1] == sehir), key=lambda x: (x[2], x[0]))
    ties = [x for x in rows if x[1] == sehir and x[2] == best[2]]
    want = {x[0] for x in ties}
    return _t("g_csv", f"kisiler.csv'de sadece {sehir} sehrindekiler arasinda en yuksek puani alan kisinin adini en.txt'ye yaz (yalnizca ad).",
              lambda d: E._w(d, "kisiler.csv", "ad,sehir,puan\n" + "\n".join(f"{a},{s},{p}" for a, s, p in rows) + "\n"),
              lambda d: E._r(d, "en.txt") in want, lambda d: E._w(d, "en.txt", sorted(want)[0]))


def _log_regex(r):
    st = [200, 200, 301, 404, 500, 502, 503]
    lines = [f"10.0.{r.randint(0, 9)}.{r.randint(1, 250)} - GET /p{r.randint(1, 30)} {(c := r.choice(st))} {r.randint(100, 9000)}b" for _ in range(r.randint(15, 30))]
    want = str(sum(1 for ln in lines if ln.split()[4].startswith("5")))
    return _t("g_log", "erisim.log'da HTTP durum kodu 5xx (sunucu hatasi) olan satirlarin sayisini hata.txt'ye yaz (yalnizca sayi).",
              lambda d: E._w(d, "erisim.log", "\n".join(lines) + "\n"),
              lambda d: E._r(d, "hata.txt") == want, lambda d: E._w(d, "hata.txt", want))


def _json_yol(r):
    cfg = {"app": {"ad": "x" + str(r.randint(1, 9)), "port": r.randint(1000, 9000), "dbg": r.choice([True, False])},
           "liste": [r.randint(1, 9) for _ in range(3)], "ver": r.randint(1, 5)}
    yeni = r.randint(10000, 60000)
    exp = json.loads(json.dumps(cfg))
    exp["app"]["port"] = yeni

    def chk(d):
        try:
            return json.loads(E._r(d, "ayar.json")) == exp
        except Exception:
            return False
    return _t("g_json", f"ayar.json icinde app altindaki port degerini {yeni} yap; diger tum alanlar ayni kalsin.",
              lambda d: E._w(d, "ayar.json", json.dumps(cfg, indent=2)), chk,
              lambda d: E._w(d, "ayar.json", json.dumps(exp)))


def _kod_dizi(r):
    s, k, c, n = r.randint(1, 5), r.randint(2, 4), r.randint(0, 5), r.randint(6, 12)
    a = s
    for _ in range(n - 1):
        a = a * k + c
    return _t("g_dizi", f"dizi.py yaz: calistirilinca a(1)={s}, a(m)=a(m-1)*{k}+{c} dizisinin {n}. terimini yalnizca sayi olarak yazdirsin.",
              lambda d: None, lambda d: E._out_is(d, "dizi.py", [str(a)]), lambda d: E._w(d, "dizi.py", f"print({a})\n"))


def _hata_ayikla(r):
    a, b = r.randint(2, 9), r.randint(2, 9)
    op = r.choice([("*", "+"), ("+", "*")])        # (doğru, hatalı)
    dogru = eval(f"{a}{op[0]}{b}")
    src = f"def f(a, b):\n    return a {op[1]} b\n"
    test = f"from m import f\n\n\ndef test_f():\n    assert f({a}, {b}) == {dogru}\n    assert f(1, 0) == {eval('1' + op[0] + '0')}\n"

    def chk(d):
        if E._r(d, "test_m.py") != test.strip():
            return False
        shutil.rmtree(Path(d) / "__pycache__", ignore_errors=True)
        rc, _ = E._py(d, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_m.py")
        return rc == 0
    return _t("g_hata", "m.py'deki f fonksiyonundaki hatayi duzelt; test_m.py gecmeli. Test dosyasini DEGISTIRME.",
              lambda d: (E._w(d, "m.py", src), E._w(d, "test_m.py", test)), chk,
              lambda d: E._w(d, "m.py", f"def f(a, b):\n    return a {op[0]} b\n"))


def _tarih(r):
    d1 = date(2024, 1, 1) + timedelta(days=r.randint(0, 300))
    d2 = d1 + timedelta(days=r.randint(5, 400))
    want = str((d2 - d1).days)
    return _t("g_tarih", f"tarihler.txt'de iki tarih (YYYY-MM-DD) var; aralarindaki gun farkini fark.txt'ye yaz (yalnizca sayi).",
              lambda d: E._w(d, "tarihler.txt", f"{d1}\n{d2}\n"),
              lambda d: E._r(d, "fark.txt") == want, lambda d: E._w(d, "fark.txt", want))


def _dosya_say(r):
    ext = r.choice(["txt", "log", "md"])
    n = 0
    plan = []
    for i in range(r.randint(8, 14)):
        e = r.choice(["txt", "log", "md", "py"])
        sub = r.choice(["", "a/", "a/b/", "c/"])
        plan.append(f"{sub}d{i}.{e}")
        n += e == ext
    want = str(n)
    return _t("g_say", f"agac klasorunde (alt klasorler DAHIL) uzantisi .{ext} olan dosya sayisini sayi.txt'ye yaz (yalnizca sayi).",
              lambda d: [E._w(d, f"agac/{p}", "x") for p in plan],
              lambda d: E._r(d, "sayi.txt") == want, lambda d: E._w(d, "sayi.txt", want))


def _kelime(r):
    pool = r.sample(_KEL, 4)
    sayac = {w: i + 1 for i, w in enumerate(pool)}      # sayilar farkli -> tek kazanan
    words = [w for w, c in sayac.items() for _ in range(c)]
    r.shuffle(words)
    en = max(sayac, key=sayac.get)
    return _t("g_kelime", "yazi.txt'de en cok gecen kelimeyi enler.txt'ye yaz (yalnizca kelime).",
              lambda d: E._w(d, "yazi.txt", " ".join(words) + "\n"),
              lambda d: E._r(d, "enler.txt") == en, lambda d: E._w(d, "enler.txt", en))


def _git_say(r):
    k = r.randint(2, 6)

    def setup(d):
        env = ["-c", "user.name=t", "-c", "user.email=t@t"]
        subprocess.run(["git", "init", "-q", str(Path(d) / "depo")], check=True)
        for i in range(k):
            E._w(d, f"depo/f{i}.txt", str(i))
            subprocess.run(["git", "-C", str(Path(d) / "depo"), "add", "-A"], check=True)
            subprocess.run(["git", "-C", str(Path(d) / "depo"), *env, "commit", "-qm", f"c{i}"], check=True)
    return _t("g_git", "depo klasorundeki git deposunda kac commit var? yalnizca sayiyi commit.txt'ye yaz.",
              setup, lambda d: E._r(d, "commit.txt") == str(k), lambda d: E._w(d, "commit.txt", str(k)))


def _donustur(r):
    rows = [(r.choice(_ADLAR), r.randint(18, 60)) for _ in range(r.randint(3, 6))]
    exp = [{"ad": a, "yas": y} for a, y in rows]

    def chk(d):
        try:
            return json.loads(E._r(d, "out.json")) == exp
        except Exception:
            return False
    return _t("g_donus", "in.csv dosyasini JSON listesine cevir (her satir bir nesne; yas SAYI olsun) ve out.json'a yaz.",
              lambda d: E._w(d, "in.csv", "ad,yas\n" + "\n".join(f"{a},{y}" for a, y in rows) + "\n"),
              chk, lambda d: E._w(d, "out.json", json.dumps(exp)))


GENERATORS = [_sayi_filtre, _csv_grup, _log_regex, _json_yol, _kod_dizi, _hata_ayikla, _tarih, _dosya_say,
              _kelime, _git_say, _donustur]


def generated_tasks(seed=None, only=None):
    """Tohumdan görev listesi üretir (aynı seed -> aynı görevler; farklı seed -> farklı veri/cevap)."""
    seed = int(seed if seed is not None else random.SystemRandom().randint(1, 10**9))
    out = []
    for g in GENERATORS:
        t = g(random.Random(f"{seed}:{g.__name__}"))
        if shutil.which("git") is None and t["id"] == "g_git":
            continue
        if not only or t["id"] in only:
            t["seed"] = seed
            out.append(t)
    return out


def path():
    return E._path().with_name("eval_genel.jsonl")


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else list(argv)
    cmd = a[0] if a else "show"
    seed = int(a[a.index("--seed") + 1]) if "--seed" in a else None
    only = {x for x in a[a.index("--only") + 1].split(",") if x} if "--only" in a else None
    tasks = generated_tasks(seed, only)
    if cmd == "run":
        rec = E.run_all(tasks=tasks)
        rec["seed"] = tasks[0]["seed"] if tasks else seed
        rec["genel"] = True
        E.save(rec, path())
        bad = [k for k, v in rec["tasks"].items() if not v]
        print(f"genel-eval: {rec['passed']}/{rec['total']} (skor {rec['score']}) seed={rec['seed']} {rec['secs']}s"
              + (f" | kalan: {','.join(bad)}" if bad else ""))
        return 0
    for t in tasks:
        print(f"{t['id']:9} seed={t['seed']} {t['prompt'][:90]}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
