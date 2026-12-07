import json
from pathlib import Path

from tools import yt_paket as P

S = {"ad": "x", "baslik": "AI vs Bug: it gets 3 tries #Shorts", "hook": "What happens inside an AI's brain?",
     "aciklama": "We gave an AI a failing test.", "etiketler": ["AI", "AI agent", "#Shorts", "Debugging"],
     "next": "Same task, two methods"}


def test_baslik_ve_hashtag_kurallari():
    txt = P.build(S)
    sec = P.parse(txt)
    assert set(sec) == set(P.BLOCKS)
    assert sec["BASLIK"].endswith("#Shorts") and len(sec["BASLIK"]) <= 100
    tags = [w for w in sec["ACIKLAMA"].splitlines()[-1].split() if w.startswith("#")]
    assert tags[0] == "#Shorts" and len(tags) <= 15 and len(tags) == len({t.lower() for t in tags})
    assert "#AiAgent" in tags or "#AIAgent" in tags
    assert "Next: Same task" in sec["ACIKLAMA"] and "@mindenginecore" in sec["ACIKLAMA"]
    assert len(sec["ETIKETLER"]) <= 500 and "shorts" not in sec["ETIKETLER"].lower()


def test_basliksiz_senaryo_ve_uzun_baslik():
    t = P.parse(P.build({"ad": "yalin"}))["BASLIK"]
    assert t == "yalin #Shorts"
    long = P.parse(P.build({"ad": "u", "baslik": "x" * 300 + " #Shorts"}))["BASLIK"]
    assert len(long) <= 100 and long.endswith("#Shorts")


def test_tum_senaryolar_gecerli():
    d = json.load(open(Path(P.__file__).with_name("senaryolar.json"), encoding="utf-8"))
    for s in (d if isinstance(d, list) else d.get("senaryolar", d)):
        sec = P.parse(P.build(s))
        assert len(sec["BASLIK"]) <= 100 and len(sec["ACIKLAMA"]) <= 5000 and len(sec["ETIKETLER"]) <= 500


def test_kopyala_sirayla(tmp_path, monkeypatch):
    f = tmp_path / "v.txt"
    f.write_text(P.build(S), encoding="utf-8")
    got = []
    monkeypatch.setattr(P.shutil, "which", lambda n: "/x" if n == "termux-clipboard-set" else None)
    monkeypatch.setattr(P.subprocess, "run", lambda c, input=None, **k: got.append(input.decode()))
    P.kopyala(str(f), _input=lambda m: "")
    assert got[0].endswith("#Shorts") and len(got) == 4 and "Which task" in got[3]


def test_title_hook_fallback_slug_degil():
    import tools.yt_paket as Y
    # baslik yoksa hook kullanılır (slug DEĞİL) — CTR için
    assert Y._title({"ad": "hata-avi", "hook": "Why does AI fail?"}) == "Why does AI fail? #Shorts"
    # baslik varsa o önceliklidir
    assert Y._title({"ad": "x", "hook": "h", "baslik": "B"}) == "B #Shorts"
    # ikisi de yoksa slug
    assert Y._title({"ad": "sadece-slug"}) == "sadece-slug #Shorts"
