"""self_editor birim testleri: kendini-düzenleme çekirdeğinin GÜVENLİK sözleşmesi.

En kritik invariant: propose() bir dosyayı sessizce TAM YAZMA ile ezemez (evrim
mutasyonu dosyayı yok edemesin). Ek: path traversal engeli, küçülme (shrink)
saldırısı reddi, syntax kapısı, noop, snapshot/restore. Evrim kapısı test_<modul>.py
çalıştırır; bu dosya self_editor'ı mutasyona karşı korur."""
import pytest
from agent.self_editor import SelfEditor


@pytest.fixture
def ed(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "evolution_snapshots", tmp_path / "snaps")
    monkeypatch.setattr(config.CONFIG, "protected_files", ("config.py",))
    monkeypatch.setattr(config.CONFIG, "evolution_require_approval", False)
    monkeypatch.setattr(config.CONFIG, "evolution_max_patches_per_session", 10)
    return SelfEditor()


# ─── saf yardımcılar ───

def test_check_syntax():
    e = SelfEditor.__new__(SelfEditor)
    assert e._check_syntax("x = 1\ndef f():\n    return x\n") is None
    assert "SyntaxError" in e._check_syntax("def f(:\n  bad\n")


def test_diff_preview():
    e = SelfEditor.__new__(SelfEditor)
    assert e._diff_preview("aynı", "aynı") == "(değişiklik yok)"
    d = e._diff_preview("eski satır", "yeni satır")
    assert "eski satır" in d and "yeni satır" in d


# ─── snapshot / restore ───

def test_snapshot_restore_roundtrip(ed, tmp_path):
    f = tmp_path / "mod.py"
    f.write_text("orijinal = 1\n", encoding="utf-8")
    snap = ed.snapshot("mod.py")
    assert snap and "orijinal = 1" in open(snap, encoding="utf-8").read()
    f.write_text("bozuldu = 2\n", encoding="utf-8")   # dosyayı değiştir
    assert ed.restore("mod.py", snap) is True
    assert f.read_text(encoding="utf-8") == "orijinal = 1\n"   # geri geldi


def test_snapshot_olmayan_dosya_none(ed):
    assert ed.snapshot("yok.py") is None


# ─── propose güvenlik kapıları ───

def test_propose_path_traversal_blocked(ed):
    r = ed.propose("../disari.py", "x = 1\n")
    assert r.ok is False and "blocked" in r.action


def test_propose_shrink_saldirisi_reddedilir(ed, tmp_path):
    (tmp_path / "buyuk.py").write_text("# dolu\n" * 50, encoding="utf-8")
    r = ed.propose("buyuk.py", "x = 1\n")   # çok küçük -> dosya yok edilmesin
    assert r.ok is False and "rejected" in r.action


def test_propose_noop_degisiklik_yok(ed, tmp_path):
    (tmp_path / "ayni.py").write_text("sabit = 42\n", encoding="utf-8")
    r = ed.propose("ayni.py", "sabit = 42\n")
    assert r.ok is True and r.action == "noop"


def test_propose_syntax_hatasi_reddedilir(ed, monkeypatch):
    # yeni dosya + bozuk syntax -> syntax kapısında reddedilir
    r = ed.propose("yeni_bozuk.py", "def f(:\n  kirik\n")
    assert r.ok is False and "SyntaxError" in r.error


def test_propose_full_write_dosyayi_EZMEZ(ed, tmp_path, monkeypatch):
    """EN KRİTİK: benzer boyutlu farklı içerik önerilince bile dosya TAM YAZMA
    ile sessizce ezilmemeli. patch_file devre dışıyken propose başarısız olmalı
    AMA diskteki dosya DEĞİŞMEMELİ."""
    orig = "def hesapla(a, b):\n    return a + b\n\nX = 1\n"
    f = tmp_path / "hedef.py"
    f.write_text(orig, encoding="utf-8")
    # patch_file'ı devre dışı bırak (gerçek repoyu hedeflemesin + tam-yazma yoluna düşsün)
    import agent.self_tools as ST
    monkeypatch.setattr(ST, "patch_file",
                        lambda *a, **k: (_ for _ in ()).throw(RuntimeError("devre dışı")))
    r = ed.propose("hedef.py", "def hesapla(a, b):\n    return a * b\n\nX = 2\n")
    assert r.ok is False                          # tam yazma reddedilir
    assert f.read_text(encoding="utf-8") == orig  # DOSYA EZİLMEDİ (asıl invariant)


def test_propose_oturum_limiti(ed, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "evolution_max_patches_per_session", 0)
    ed.patch_count = 0
    r = ed.propose("yeni.py", "x = 1\n")
    assert r.ok is False and "limit" in r.error.lower()
