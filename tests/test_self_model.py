"""self_model birim testleri: ajanın kendi kod haritası (evrim/öz-analiz için).

SelfModel evrim ve 'kendini düzenleme' yollarına kendi kodunun haritasını verir;
yanlış tararsa ajan yanlış dosyayı düzenler. AST tarama, dışlama, önbellek,
sembol bulma, korumalı bayrağı kapsanır."""
import pytest
from agent.self_model import SelfModel


@pytest.fixture
def base(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "protected_files", ("gizli.py",))
    # örnek kod tabanı
    (tmp_path / "ana.py").write_text(
        '"""Ana modül dokümanı."""\n'
        "import os\n"
        "from pathlib import Path\n\n"
        "class Motor:\n"
        "    def calis(self, hiz):\n"
        "        return hiz\n\n"
        "def yardim(x, y):\n"
        "    return x + y\n",
        encoding="utf-8",
    )
    (tmp_path / "gizli.py").write_text("def korumali():\n    return 1\n", encoding="utf-8")
    (tmp_path / "bozuk.py").write_text("def kirik(:\n  bu syntax hatasi\n", encoding="utf-8")
    # dışlanması gereken dizinler
    (tmp_path / "tests").mkdir()
    (tmp_path / "tests" / "test_x.py").write_text("def test_x(): pass\n", encoding="utf-8")
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "s.py").write_text("x = 1\n", encoding="utf-8")
    return tmp_path


def test_scan_py_bulur_dislar(base):
    files = SelfModel().scan()
    assert "ana.py" in files and "gizli.py" in files
    # dışlanan dizinler yok
    assert not any("tests" in k or "state" in k for k in files)
    # syntax hatalı dosya atlanır (None dönüyor)
    assert "bozuk.py" not in files


def test_analyze_fonksiyon_sinif_import_doc(base):
    info = SelfModel().scan()["ana.py"]
    assert info["doc"].startswith("Ana modül")
    fn_names = {f["name"] for f in info["functions"]}
    assert {"calis", "yardim"} <= fn_names
    cls_names = {c["name"] for c in info["classes"]}
    assert "Motor" in cls_names
    assert "os" in info["imports"] and "pathlib" in info["imports"]
    assert info["protected"] is False


def test_korumali_bayragi(base):
    assert SelfModel().scan()["gizli.py"]["protected"] is True


def test_onbellek_ve_invalidate(base):
    m = SelfModel()
    r1 = m.scan()
    r2 = m.scan()
    assert r1 is r2                      # dirty değil -> aynı önbellek nesnesi
    # yeni dosya eklensin; invalidate olmadan görünmemeli
    (base / "yeni.py").write_text("def z(): pass\n", encoding="utf-8")
    assert "yeni.py" not in m.scan()
    m.invalidate()
    assert "yeni.py" in m.scan()


def test_find_symbol(base):
    m = SelfModel()
    hits = m.find_symbol("Motor")
    assert hits and hits[0]["file"] == "ana.py" and hits[0]["kind"] == "class"
    hits2 = m.find_symbol("yardim")
    assert hits2 and hits2[0]["kind"] == "func" and hits2[0]["line"] >= 1
    assert m.find_symbol("olmayan_sembol") == []


def test_describe_file(base):
    m = SelfModel()
    out = m.describe_file("ana.py")
    assert "```python" in out and "def yardim" in out
    assert m.describe_file("yok.py").startswith("❌")


def test_prompt_context_dosya_sayisi_ve_butce(base):
    m = SelfModel()
    ctx = m.prompt_context()
    assert "Python dosyası" in ctx and "ana.py" in ctx
    # çok küçük bütçe -> kısaltma notu
    kisa = m.prompt_context(budget_chars=1)
    assert "daha fazla dosya var" in kisa
