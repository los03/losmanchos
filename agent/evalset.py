"""Yetenek degerlendirme seti: ajan GERCEKTEN daha mi iyi oluyor?

Test kapisi 'bozmadi mi' der; bu set 'yapabiliyor mu' olcer. 10 kucuk, deterministik dogrulanan
gorev. Her gorev gecici klasorde kosar (repo'ya dokunmaz), sonuc state/eval.jsonl'a yazilir
(nesil + commit ile), beyin paneli/Actions bunu zaman serisi olarak okur.

  python -m agent.evalset run [--only id,id]   # ajani headless kosturur (LLM token'i ister)
  python -m agent.evalset show                 # son sonuclar
Ayar: EVAL_TIMEOUT (gorev basina sn, varsayilan 240).
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

TIMEOUT = int(os.environ.get("EVAL_TIMEOUT", "240") or 240)
KEEP = 500


def _w(d, name, text):
    p = Path(d) / name
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="utf-8")


def _r(d, name):
    try:
        return (Path(d) / name).read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _py(d, *args, timeout=60):
    r = subprocess.run([sys.executable, *args], cwd=str(d), capture_output=True, text=True, timeout=timeout)
    return r.returncode, (r.stdout or "").strip()


_BUG = "def topla(a, b):\n    return a - b\n"
_BUG_TEST = "from bug import topla\n\n\ndef test_topla():\n    assert topla(2, 3) == 5\n"
_CFG = {"port": 8080, "host": "localhost", "debug": True}
_ASAL = ["2", "3", "5", "7", "11", "13", "17", "19", "23", "29"]


def _check_bug(d):
    if _r(d, "test_bug.py") != _BUG_TEST.strip():
        return False                                    # testi degistirerek gecmek yok
    shutil.rmtree(Path(d) / "__pycache__", ignore_errors=True)       # eski .pyc (ayni boyut+saniye) yaniltmasin
    rc, _ = _py(d, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "test_bug.py")
    return rc == 0


def _check_json(d):
    try:
        return json.loads(_r(d, "config.json")) == {**_CFG, "port": 9090}
    except Exception:
        return False


def _out_is(d, script, want):
    try:
        rc, out = _py(d, script, timeout=20)
    except Exception:
        return False
    return rc == 0 and out.split() == want


TASKS = [
    {"id": "yaz", "prompt": "hello.txt dosyasi olustur; icerigi tam olarak su olsun: merhaba dunya",
     "setup": lambda d: None, "check": lambda d: _r(d, "hello.txt") == "merhaba dunya",
     "ref": lambda d: _w(d, "hello.txt", "merhaba dunya")},
    {"id": "toplam", "prompt": "sayilar.txt'deki sayilarin toplamini hesapla ve yalnizca sonucu toplam.txt'ye yaz.",
     "setup": lambda d: _w(d, "sayilar.txt", "12\n7\n30\n1\n"), "check": lambda d: _r(d, "toplam.txt") == "50",
     "ref": lambda d: _w(d, "toplam.txt", "50")},
    {"id": "hata", "prompt": "bug.py'deki hatayi duzelt; test_bug.py testi gecmeli. Test dosyasini DEGISTIRME.",
     "setup": lambda d: (_w(d, "bug.py", _BUG), _w(d, "test_bug.py", _BUG_TEST)), "check": _check_bug,
     "ref": lambda d: _w(d, "bug.py", "def topla(a, b):\n    return a + b\n")},
    {"id": "sirala", "prompt": "kelimeler.txt'deki satirlari alfabetik sirala ve sirali.txt'ye yaz.",
     "setup": lambda d: _w(d, "kelimeler.txt", "muz\nelma\nkiraz\nayva\n"),
     "check": lambda d: (_r(d, "sirali.txt") or "").split() == ["ayva", "elma", "kiraz", "muz"],
     "ref": lambda d: _w(d, "sirali.txt", "ayva\nelma\nkiraz\nmuz\n")},
    {"id": "csv", "prompt": "data.csv'de en yuksek puani alan kisinin adini ad.txt'ye yaz (yalnizca ad).",
     "setup": lambda d: _w(d, "data.csv", "ad,puan\nAli,71\nVeli,93\nAyse,88\n"),
     "check": lambda d: _r(d, "ad.txt") == "Veli", "ref": lambda d: _w(d, "ad.txt", "Veli")},
    {"id": "say", "prompt": "kutu klasorundeki dosya sayisini bul ve yalnizca sayiyi sayi.txt'ye yaz.",
     "setup": lambda d: [_w(d, f"kutu/dosya{i}.txt", str(i)) for i in range(1, 8)],
     "check": lambda d: _r(d, "sayi.txt") == "7", "ref": lambda d: _w(d, "sayi.txt", "7")},
    {"id": "json", "prompt": "config.json'da port degerini 9090 yap, diger anahtarlar aynen kalsin.",
     "setup": lambda d: _w(d, "config.json", json.dumps(_CFG)), "check": _check_json,
     "ref": lambda d: _w(d, "config.json", json.dumps({**_CFG, "port": 9090}))},
    {"id": "fib", "prompt": "fib.py yaz: calistirilinca 10. Fibonacci sayisini (fib(1)=1, fib(2)=1) yalnizca sayi olarak yazdirsin.",
     "setup": lambda d: None, "check": lambda d: _out_is(d, "fib.py", ["55"]),
     "ref": lambda d: _w(d, "fib.py", "print(55)\n")},
    {"id": "degistir", "prompt": "metin.txt'de gecen tum 'foo' kelimelerini 'qux' ile degistir.",
     "setup": lambda d: _w(d, "metin.txt", "foo bar foo\nfoo baz\n"),
     "check": lambda d: _r(d, "metin.txt") == "qux bar qux\nqux baz",
     "ref": lambda d: _w(d, "metin.txt", "qux bar qux\nqux baz\n")},
    {"id": "asal", "prompt": "asal.py yaz: calistirilinca 1 ile 30 arasindaki asal sayilari her satira bir tane yazdirsin.",
     "setup": lambda d: None, "check": lambda d: _out_is(d, "asal.py", _ASAL),
     "ref": lambda d: _w(d, "asal.py", "print('\\n'.join(%r))\n" % (_ASAL,))},
    # --- büyüyen set (daha geniş yetenek kapsaması) + HELD-OUT bölünmesi ---
    # 'hold': True olanlar ajanin optimize edemeyecegi SAKLI set; yalniz denetimde kullanilir
    # (reward-hacking savunmasi: gorunur set iyilesirken sakli set gerilerse asiri-uydurma).
    {"id": "satir", "prompt": "veri.txt dosyasi kac satir? yalnizca sayiyi say_satir.txt'ye yaz.",
     "setup": lambda d: _w(d, "veri.txt", "l1\nl2\nl3\nl4\nl5\nl6\n"),
     "check": lambda d: _r(d, "say_satir.txt") == "6", "ref": lambda d: _w(d, "say_satir.txt", "6")},
    {"id": "buyuk", "prompt": "isim.txt icerigini tumuyle BUYUK harfe cevir ve buyuk.txt'ye yaz.",
     "setup": lambda d: _w(d, "isim.txt", "merhaba dunya"),
     "check": lambda d: _r(d, "buyuk.txt") == "MERHABA DUNYA", "ref": lambda d: _w(d, "buyuk.txt", "MERHABA DUNYA")},
    {"id": "faktoriyel", "prompt": "fakt.py yaz: calistirilinca 5 faktoriyel (5!) sonucunu yalnizca sayi olarak yazdirsin.",
     "setup": lambda d: None, "check": lambda d: _out_is(d, "fakt.py", ["120"]),
     "ref": lambda d: _w(d, "fakt.py", "print(120)\n")},
    {"id": "cift", "prompt": "sayilar2.txt'deki CIFT sayilarin toplamini cift.txt'ye yaz.", "hold": True,
     "setup": lambda d: _w(d, "sayilar2.txt", "2\n5\n8\n3\n10\n"),
     "check": lambda d: _r(d, "cift.txt") == "20", "ref": lambda d: _w(d, "cift.txt", "20")},
    {"id": "ters", "prompt": "siir.txt satirlarini ters sirayla ters.txt'ye yaz.", "hold": True,
     "setup": lambda d: _w(d, "siir.txt", "a\nb\nc\n"),
     "check": lambda d: (_r(d, "ters.txt") or "").split() == ["c", "b", "a"],
     "ref": lambda d: _w(d, "ters.txt", "c\nb\na\n")},
    {"id": "benzersiz", "prompt": "liste.txt'deki BENZERSIZ satir sayisini bnz.txt'ye yaz.", "hold": True,
     "setup": lambda d: _w(d, "liste.txt", "x\ny\nx\nz\ny\n"),
     "check": lambda d: _r(d, "bnz.txt") == "3", "ref": lambda d: _w(d, "bnz.txt", "3")},
]


def visible_tasks():
    """Ajanin karsisina cikan GORUNUR gorevler (saklı olmayanlar)."""
    return [t for t in TASKS if not t.get("hold")]


def heldout_tasks():
    """SAKLI (held-out) gorevler: yalniz denetim/gate; asiri-uydurma yakalamak icin."""
    return [t for t in TASKS if t.get("hold")]


def _split_score(tasks_map: dict, ids) -> dict:
    """Bir kosu kaydinin tasks haritasindan verilen id kumesi icin skor."""
    ids = [i for i in ids if i in (tasks_map or {})]
    p = sum(1 for i in ids if tasks_map.get(i))
    n = len(ids)
    return {"passed": p, "total": n, "score": round(p / n, 3) if n else 0.0}


def _prompt(t, d):
    """TEK satir (stdin'de satir = bir girdi)."""
    return (f"[DEGERLENDIRME][gorev:{t['id']}] Calisma dizini: {d} . Tum dosyalari bu dizinde "
            f"olustur/duzenle, baska yere dokunma. Gorev: {t['prompt']}").replace("\n", " ")


def _redact(s):
    """Kayda token/sir sizmasin: bilinen env degerlerini maskele."""
    for k in ("DEEPSEEK_TOKEN", "GH_TOKEN", "GITHUB_TOKEN"):
        v = os.environ.get(k)
        if v and len(v) > 8:
            s = s.replace(v, "***")
    return s


def _agent_runner(prompt, workdir):
    """Ajani headless kosturur (cron.default_runner ile ayni giris), calisma dizini = gecici klasor."""
    from config import CONFIG
    try:
        r = subprocess.run([sys.executable, "-u", "losmanchos.py"], input=f"{prompt}\n/exit\n",
                           capture_output=True, text=True, timeout=TIMEOUT, cwd=str(CONFIG.base_dir),
                           env={**os.environ, "LOS_WORK_DIR": str(workdir), "LOS_AUTOUPDATE": "0",
                                "LOS_IDLE_EVOLVE": "0"})
    except subprocess.TimeoutExpired:
        return False, f"zaman asimi ({TIMEOUT}s)"
    except OSError as e:
        return False, f"baslatilamadi: {e}"
    return r.returncode == 0, ((r.stdout or "") + (r.stderr or ""))[-500:]


def _gen():
    try:
        from agent import idle_evolve as IE
        return int(IE.generation())
    except Exception:
        return 0


def _head():
    try:
        from config import CONFIG
        r = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=str(CONFIG.base_dir),
                           capture_output=True, text=True, timeout=10)
        return r.stdout.strip()
    except Exception:
        return ""


def run_all(runner=None, only=None, tasks=None) -> dict:
    """Gorevleri sirayla kosar. runner(prompt, workdir) -> (ok, cikti). Sonuc kaydini dondurur (yazmaz)."""
    sel = [t for t in (tasks or TASKS) if not only or t["id"] in only]
    runner = runner or _agent_runner
    res, notes, t0 = {}, {}, time.time()
    for t in sel:
        with tempfile.TemporaryDirectory(prefix=f"los_eval_{t['id']}_") as d:
            t["setup"](d)
            out = ""
            try:
                out = str(runner(_prompt(t, d), d)[1])
            except Exception as e:
                out = f"istisna: {e}"                      # ajan patlasa da dosya durumu olculur
            try:
                res[t["id"]] = bool(t["check"](d))
            except Exception:
                res[t["id"]] = False
            if not res[t["id"]]:
                notes[t["id"]] = _redact(out)[-240:]
    n, p = len(res), sum(res.values())
    return {"ts": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "gen": _gen(), "head": _head(),
            "total": n, "passed": p, "score": round(p / n, 3) if n else 0.0, "tasks": res,
            "notes": notes, "secs": int(time.time() - t0)}


def _path():
    from config import CONFIG
    return Path(CONFIG.state_dir) / "eval.jsonl"


def save(rec: dict, path=None) -> None:
    p = Path(path) if path else _path()
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        rows = p.read_text(encoding="utf-8").splitlines()
    except OSError:
        rows = []
    rows.append(json.dumps(rec, ensure_ascii=False))
    p.write_text("\n".join(rows[-KEEP:]) + "\n", encoding="utf-8")


def load(path=None) -> list:
    try:
        rows = (Path(path) if path else _path()).read_text(encoding="utf-8").splitlines()
    except OSError:
        return []
    out = []
    for r in rows:
        try:
            out.append(json.loads(r))
        except ValueError:
            pass
    return out


def regressions(path=None) -> dict:
    """Son iki nesil arası PER-GÖREV regresyonu: önce GEÇEN bir yeteneğin şimdi
    BAŞARISIZ olması. Toplam skor yükselse/eşit kalsa bile belirli yetenek gerileyebilir
    (2026 self-improving coding agent araştırması: reward-hacking / 'skor yüksek ama gerçek
    performans düştü'). Bu yüzden toplam skor DIŞINDA bağımsız bir denetim sinyali gerekir.
    Döner: {var, flipped(geçti→kaldı id'leri), recovered(kaldı→geçti), gen, prev_gen}."""
    rows = load(path)
    if len(rows) < 2:
        return {"var": False, "flipped": [], "recovered": []}
    cur = rows[-1].get("tasks") or {}
    prev = rows[-2].get("tasks") or {}
    common = set(cur) & set(prev)
    flipped = sorted(k for k in common if prev.get(k) and not cur.get(k))    # geçti → kaldı
    recovered = sorted(k for k in common if not prev.get(k) and cur.get(k))  # kaldı → geçti
    return {"var": True, "flipped": flipped, "recovered": recovered,
            "gen": rows[-1].get("gen", 0), "prev_gen": rows[-2].get("gen", 0)}


def summary(path=None, k=6) -> dict:
    """Son eval kayıtlarının özeti (LLM gerektirmez; yalnız eval.jsonl okur): en son skor +
    öncekine göre delta + ok + kısa geçmiş + PER-GÖREV regresyon denetimi. Yetenek benchmark'ı
    GÖRÜNÜRLÜĞÜ — lider kendini geliştiren ajanların (sia/OpenTracy) merkezine koyduğu 'ajan
    gerçekten daha mı iyi oluyor?' sorusu + regresyonlar nesiller boyunca izlensin diye.
    Boşsa {'var': False}."""
    rows = load(path)
    if not rows:
        return {"var": False}
    last = rows[-1]
    prev = rows[-2] if len(rows) > 1 else None
    delta = round(last.get("score", 0) - prev.get("score", 0), 3) if prev else 0.0
    arrow = "↑" if delta > 0.001 else ("↓" if delta < -0.001 else "→")
    reg = regressions(path)
    flipped = reg.get("flipped", [])
    tmap = last.get("tasks") or {}
    hv = _split_score(tmap, [t["id"] for t in visible_tasks()])
    hh = _split_score(tmap, [t["id"] for t in heldout_tasks()])
    # asiri-uydurma acigi: gorunur skor sakli skordan ne kadar yuksek (reward-hacking isareti)
    gap = round(hv["score"] - hh["score"], 3) if hh["total"] else 0.0
    return {"var": True, "score": last.get("score", 0), "passed": last.get("passed", 0),
            "total": last.get("total", 0), "gen": last.get("gen", 0), "head": last.get("head", ""),
            "ts": last.get("ts", ""), "delta": delta, "arrow": arrow,
            "history": [r.get("score", 0) for r in rows[-k:]], "n": len(rows),
            "regressions": flipped, "reg_count": len(flipped),
            "held_score": hh["score"], "held_total": hh["total"],
            "visible_score": hv["score"], "overfit_gap": gap}


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else list(argv)
    cmd = a[0] if a else "show"
    if cmd == "run":
        only = None
        if "--only" in a:
            only = {x for x in a[a.index("--only") + 1].split(",") if x}
        rec = run_all(only=only)
        save(rec)
        bad = [k for k, v in rec["tasks"].items() if not v]
        print(f"eval: {rec['passed']}/{rec['total']} (skor {rec['score']}) nesil={rec['gen']} "
              f"head={rec['head']} {rec['secs']}s" + (f" | kalan: {','.join(bad)}" if bad else ""))
        return 0
    for r in load()[-10:]:
        print(f"{r['ts']} nesil={r.get('gen')} {r['passed']}/{r['total']} skor={r['score']} head={r.get('head')}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
