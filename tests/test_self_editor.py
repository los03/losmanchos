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

# ═══ patch yolu davranış testleri (kök ve patch_file tmp'ye yönlendirilir) ═══
import config
import agent.self_tools as ST

K_BASE = "def a():\n    return 1\n\n\ndef b():\n    return 2\n"


@pytest.fixture
def pe(tmp_path, monkeypatch):
    (tmp_path / "agent").mkdir()
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "evolution_snapshots", tmp_path / "snap")
    monkeypatch.setattr(ST, "__file__", str(tmp_path / "agent" / "self_tools.py"))
    return SelfEditor(), tmp_path


def _k_heavy(old_n=30, changed=12):
    old = "".join(f"v{i} = {i}\n" for i in range(old_n))
    new = "".join(f"v{i} = {i + 100 if i % 2 == 0 and i < changed * 2 else i}\n" for i in range(old_n))
    return old, new


@pytest.mark.parametrize("new", [
    K_BASE + "\n\ndef c():\n    return 3\n",        # saf ekleme (sonda)
    "import os\n" + K_BASE,                          # saf ekleme (başta)
    K_BASE.replace("return 2", "return 22"),         # değiştirme
    K_BASE.replace("    return 2\n", "    x = 2\n    return x\n"),
])
def test_k_kucuk_degisiklik_birebir_uygulanir(pe, new):
    e, t = pe
    (t / "m.py").write_text(K_BASE)
    r = e.propose("m.py", new, require_approval=False)
    assert r.ok and r.action == "patched"
    assert (t / "m.py").read_text() == new      # eskiden ekleme/silme 'patched' deyip dosyayı DEĞİŞTİRMİYORDU


def test_k_kucuk_silme_uygulanir(pe):
    e, t = pe
    old = "".join(f"line{i}\n" for i in range(10))
    new = old.replace("line4\n", "")
    (t / "m.py").write_text(old)
    r = e.propose("m.py", new, require_approval=False)
    assert r.ok and (t / "m.py").read_text() == new


def test_k_buyuk_silme_boyut_guvenligiyle_reddedilir(pe):
    e, t = pe
    (t / "m.py").write_text(K_BASE)
    r = e.propose("m.py", "def a():\n    return 1\n", require_approval=False)
    assert not r.ok and r.action == "rejected" and "GUVENLIK" in r.error
    assert (t / "m.py").read_text() == K_BASE


def test_k_belirsiz_baglamda_yarim_uygulama_geri_alinir(pe):
    e, t = pe
    old = "a\na\na\na\na\na\n"
    new = "a\na\nNEW\na\na\na\na\n"
    (t / "m.py").write_text(old)
    r = e.propose("m.py", new, require_approval=False)
    got = (t / "m.py").read_text()
    # ya birebir uygulanır ya da dokunulmaz; asla "patched" deyip yarım/yanlış bırakmaz
    assert (r.ok and got == new) or (not r.ok and got == old)


def test_k_sozdizimi_hatasi_yazilmaz(pe):
    e, t = pe
    (t / "m.py").write_text(K_BASE)
    r = e.propose("m.py", K_BASE.replace("return 2", "return ("), require_approval=False)
    assert not r.ok and "SyntaxError" in r.error
    assert (t / "m.py").read_text() == K_BASE


def test_k_hakem_dosyasi_degismez(pe):
    e, t = pe
    (t / "guard.py").write_text(K_BASE)
    r = e.propose("guard.py", K_BASE.replace("return 2", "return 22"), require_approval=False)
    assert not r.ok
    assert (t / "guard.py").read_text() == K_BASE


def test_k_yol_atlatma_ve_mutlak_yol(pe):
    e, t = pe
    assert e.propose("../x.py", "x = 1\n").action == "blocked"
    r = e.propose("/etc/passwd_yok.py", "x = 1\n", require_approval=False)
    assert not r.ok and not (t / "etc").exists()       # reddedilen yol yan etki (klasör) bırakmaz
    assert not (t / "snap").exists() or not list((t / "snap").iterdir())   # gereksiz snapshot yok


def test_k_ayni_icerik_noop(pe):
    e, t = pe
    (t / "m.py").write_text(K_BASE)
    r = e.propose("m.py", K_BASE, require_approval=False)
    assert r.ok and r.action == "noop"


def test_k_yeni_dosya_tam_yazma_reddedilir(pe):
    e, t = pe
    r = e.propose("yeni.py", "x = 1\n", require_approval=False)
    assert not r.ok and r.action == "rejected" and "patch_file" in r.error
    assert not (t / "yeni.py").exists()


def test_k_oturum_limiti(pe, monkeypatch):
    e, t = pe
    old, new = _k_heavy()
    (t / "m.py").write_text(old)
    monkeypatch.setattr(config.CONFIG, "evolution_max_patches_per_session", 3)
    e.patch_count = 3
    r = e.propose("m.py", new, require_approval=False)
    assert not r.ok and r.action == "blocked" and "limit" in r.error.lower()


def test_k_onay_reddedilirse_yazilmaz(pe):
    from agent import evolution_gate as G
    e, t = pe
    old, new = _k_heavy()
    (t / "m.py").write_text(old)
    G.set_approval_callback(lambda *a: False)
    try:
        r = e.propose("m.py", new, require_approval=True)
    finally:
        G.set_approval_callback(None)
    assert not r.ok and "reddetti" in r.error
    assert (t / "m.py").read_text() == old


def test_k_onayli_buyuk_degisiklik_yine_tam_yazma_ile_yazilmaz(pe):
    e, t = pe
    old, new = _k_heavy()
    (t / "m.py").write_text(old)
    r = e.propose("m.py", new, require_approval=False)
    assert not r.ok and r.action == "rejected" and "patch_file" in r.error
    assert (t / "m.py").read_text() == old


def test_k_snapshot_restore(pe):
    e, t = pe
    (t / "m.py").write_text(K_BASE)
    snap = e.snapshot("m.py")
    (t / "m.py").write_text("bozuk")
    assert e.restore("m.py", snap) and (t / "m.py").read_text() == K_BASE
    assert e.snapshot("yok.py") is None
    assert not e.restore("m.py", str(t / "yok_snap"))


def test_k_diff_ve_sozdizimi_yardimcilari(pe):
    e, _ = pe
    assert e._diff_preview("a\n", "a\n") == "(değişiklik yok)"
    d = e._diff_preview("a\nb\n", "a\nc\n")
    assert "-b" in d and "+c" in d
    assert e._check_syntax("x = 1\n") is None
    assert "SyntaxError" in e._check_syntax("x = (")
