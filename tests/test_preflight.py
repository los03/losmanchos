"""preflight birim testleri: her açılışta 'en iyi halim bu mu?' öz-kontrolü.

Evrim mutasyonu çekirdek bir modülü (scanner/loop metotları) bozarsa preflight
'high' bulgu üretmeli. Bu test hem preflight'ın mantığını hem de SAĞLIKLI reponun
gerçekten temiz raporlandığını doğrular (regresyon ağı)."""
from agent import preflight as P


# ─── PreflightResult.add: önem seviyesi ok bayrağını belirler ───

def test_high_medium_ok_bozar():
    r = P.PreflightResult()
    assert r.ok is True
    r.add(P.Suggestion("low", "x", "küçük"))
    assert r.ok is True                       # low ok'u bozmaz
    r.add(P.Suggestion("info", "x", "bilgi"))
    assert r.ok is True
    r.add(P.Suggestion("medium", "x", "orta"))
    assert r.ok is False                      # medium bozar
    r2 = P.PreflightResult()
    r2.add(P.Suggestion("high", "x", "ciddi"))
    assert r2.ok is False


# ─── saglikli repo gercekten temiz raporlanmali ───

def test_saglikli_repo_high_bulgu_yok():
    res = P.run_preflight()
    highs = [s.message for s in res.issues if s.severity == "high"]
    assert highs == [], f"çekirdek modül bozulmuş olabilir: {highs}"


def test_tum_alanlar_calisti():
    res = P.run_preflight()
    # 5 checker alanı da sonuç üretmeli (biri patlasa bile areas'a düşer)
    assert set(res.areas) == {"scanner", "loop", "intent", "tests", "state"}
    for area, (passed, total) in res.areas.items():
        assert 0 <= passed <= total and total >= 1


def test_stats_tutarli():
    res = P.run_preflight()
    s = res.stats
    assert s["total_issues"] == len(res.issues)
    assert s["total_issues"] == s["high"] + s["medium"] + s["low"] + s["info"]


# ─── bir checker patlarsa run_preflight çökmesin ───

def test_checker_istisnasi_yakalanir(monkeypatch):
    def check_scanner():   # __name__ 'scanner' alanına dönüşür
        raise RuntimeError("kasıtlı hata")
    monkeypatch.setattr(P, "check_scanner", check_scanner)
    res = P.run_preflight()          # çökmemeli
    assert any(s.area == "preflight" for s in res.issues)
    assert res.areas["scanner"] == (0, 1)


# ─── _read: yok olan dosya boş string ───

def test_read_olmayan_dosya_bos():
    assert P._read("olmayan/dizin/dosya_xyz.py") == ""


# ─── format_preflight: metin çıktısı ───

def test_format_temiz_repo():
    res = P.PreflightResult()
    res.areas = {"scanner": (6, 6)}
    txt = P.format_preflight(res)
    assert "En iyi halindeyim" in txt


def test_format_high_uyari_satiri():
    res = P.PreflightResult()
    res.add(P.Suggestion("high", "scanner", "scanner.py yok"))
    res.stats = {"total_issues": 1, "high": 1, "medium": 0, "low": 0, "info": 0}
    txt = P.format_preflight(res)
    assert "scanner.py yok" in txt and "Yüksek öncelikli" in txt
