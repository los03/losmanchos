"""tools/fetch_repo.py: ad doğrulama, lisans kapısı, symlink/yol atlatma, provenance (ağsız)."""
import os
import pytest
import config
import tools.fetch_repo as FR

MIT = "MIT License\nPermission is hereby granted, free of charge, to any person"
SAFE_PY = "def f(x):\n    a = x\n    b = a\n    return b\n"
RISKY_PY = "import subprocess\n\n\ndef run(c):\n    return subprocess.run(c)\n"


@pytest.fixture
def env(tmp_path, monkeypatch):
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "base")
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    (tmp_path / "base").mkdir(); (tmp_path / "state").mkdir()
    return tmp_path


def _fake_clone(license_text=MIT, extra=None):
    def clone(repo, dest):
        dest.mkdir(parents=True)
        if license_text is not None:
            (dest / "LICENSE").write_text(license_text)
        (dest / "mod.py").write_text(SAFE_PY)
        (dest / "risky.py").write_text(RISKY_PY)
        (dest / "README.md").write_text("# x")
        if extra:
            extra(dest)
        return True, ""
    return clone


@pytest.mark.parametrize("repo", ["", "tek", "../x/y", "a/b/c", "a b/c", "a/b;rm", None])
def test_gecersiz_repo(env, repo):
    assert FR.fetch_repo(repo).startswith("❌ repo formati")


@pytest.mark.parametrize("name", ["../evil", "a/b", "..", "x y", "a" * 100])
def test_gecersiz_hedef_adi(env, name, monkeypatch):
    monkeypatch.setattr(FR, "_clone", lambda r, d: (_ for _ in ()).throw(AssertionError("klonlandi")))
    assert "gecersiz hedef adi" in FR.fetch_repo("o/r", name)


def test_basarili_indirme_provenance(env, monkeypatch):
    monkeypatch.setattr(FR, "_clone", _fake_clone())
    out = FR.fetch_repo("o/r", "mytool")
    base = env / "base"
    assert out.startswith("✅") and "calistirilmadi" in out
    assert (base / "tools" / "mytool" / "mod.py").exists()
    assert "lisans: MIT" in (base / "tools" / "mytool" / "PROVENANCE.txt").read_text()
    assert "o/r" in (base / "THIRD_PARTY.md").read_text()
    assert not (env / "state" / "_tmp_repo").exists()


def test_tarama_bulgusu_raporlanir(env, monkeypatch):
    monkeypatch.setattr(FR, "_clone", _fake_clone())
    out = FR.fetch_repo("o/r", "mytool")
    assert "Statik tarama" in out and "risky.py" in out and "subprocess" in out
    assert "mod.py:" not in out.split("Statik tarama")[1]


@pytest.mark.parametrize("lic", [None, "GNU GENERAL PUBLIC LICENSE Version 3", "özel lisans"])
def test_lisans_kapisi(env, monkeypatch, lic):
    monkeypatch.setattr(FR, "_clone", _fake_clone(lic))
    out = FR.fetch_repo("o/r", "mytool")
    assert out.startswith("❌") and "lisans" in out
    assert not (env / "base" / "tools" / "mytool").exists()
    assert not (env / "state" / "_tmp_repo").exists()


def test_symlink_kopyalanmaz(env, monkeypatch):
    secret = env / "secret.txt"
    secret.write_text("GIZLI")
    monkeypatch.setattr(FR, "_clone", _fake_clone(extra=lambda d: os.symlink(secret, d / "link.py")))
    FR.fetch_repo("o/r", "mytool")
    assert not (env / "base" / "tools" / "mytool" / "link.py").exists()
    assert "GIZLI" not in "".join(p.read_text(errors="ignore")
                                   for p in (env / "base").rglob("*") if p.is_file())


def test_files_parametresinde_yol_atlatma(env, monkeypatch):
    (env / "state" / "token").write_text("TOKEN-DEGERI")
    monkeypatch.setattr(FR, "_clone", _fake_clone())
    out = FR.fetch_repo("o/r", "mytool", files=["../token", "../../state/token", "/etc/hostname", "mod.py"])
    base_files = {p.name for p in (env / "base" / "tools" / "mytool").iterdir()}
    assert "token" not in base_files and "hostname" not in base_files and "mod.py" in base_files
    assert "TOKEN-DEGERI" not in "".join(p.read_text(errors="ignore")
                                         for p in (env / "base").rglob("*") if p.is_file())


def test_clone_basarisiz(env, monkeypatch):
    monkeypatch.setattr(FR, "_clone", lambda r, d: (False, "yok"))
    assert FR.fetch_repo("o/r").startswith("❌ Clone basarisiz")


def test_ayni_depo_iki_kez_atif_tekrarlanmaz(env, monkeypatch):
    monkeypatch.setattr(FR, "_clone", _fake_clone())
    FR.fetch_repo("o/r", "mytool"); FR.fetch_repo("o/r", "mytool")
    assert (env / "base" / "THIRD_PARTY.md").read_text().count("tools/mytool/") == 1


def test_testli_yolda_klonlansa_da_dosya_secilir_ama_test_dosyalari_atlanir(env, monkeypatch):
    # eski surum mutlak yolda "test" gecince hicbir dosyayi secmiyordu; "latest.py" gibi adlari da eliyordu
    def extra(d):
        (d / "latest.py").write_text(SAFE_PY)
        (d / "test_mod.py").write_text(SAFE_PY)
        (d / "tests").mkdir(); (d / "tests" / "x.py").write_text(SAFE_PY)
    monkeypatch.setattr(FR, "_clone", _fake_clone(extra=extra))
    FR.fetch_repo("o/r", "mytool")
    got = {p.name for p in (env / "base" / "tools" / "mytool").iterdir()}
    assert "latest.py" in got and "mod.py" in got
    assert "test_mod.py" not in got and "x.py" not in got
