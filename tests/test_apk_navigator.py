"""apk_navigator birim testleri: APK içinde gezinme (grep/snippet/symbol/edit).

read_snippet/edit_snippet artık decompiled kök DIŞINA (`..`) çıkamaz (traversal
guard). edit TAM dosya yazmaz (blok değişimi), snapshot alır."""
import pytest
from pathlib import Path
from agent.apk_navigator import APKNavigator, get_navigator


@pytest.fixture
def nav(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    d = tmp_path / "dec"
    (d / "smali").mkdir(parents=True)
    (d / "smali" / "Main.smali").write_text(
        ".class public LMain;\n.method public onCreate()V\n"
        "    const-string v0, \"gizli_anahtar\"\n    return-void\n.end method\n",
        encoding="utf-8")
    (d / "AndroidManifest.xml").write_text(
        '<manifest package="com.z"><uses-permission android:name="A.INTERNET"/>'
        '<activity android:name=".M" android:exported="true"/></manifest>',
        encoding="utf-8")
    return APKNavigator(d), d


def test_overview(nav):
    n, _ = nav
    out = n.overview()
    assert "smali" in out


def test_find_files(nav):
    n, _ = nav
    out = n.find_files("*.smali")
    assert "Main.smali" in out and "sonuç" in out
    assert "Sonuç yok" in n.find_files("*.yoktur")


def test_grep(nav):
    n, _ = nav
    out = n.grep("gizli_anahtar")
    assert "Main.smali" in out and "gizli_anahtar" in out
    assert "Sonuç yok" in n.grep("bulunmayan_desen")


def test_grep_bozuk_regex(nav):
    n, _ = nav
    assert "Regex hatası" in n.grep("[bozuk(")


def test_read_snippet(nav):
    n, _ = nav
    out = n.read_snippet("smali/Main.smali", start=1, lines=2)
    assert "1-2" in out and "LMain" in out
    assert "Dosya yok" in n.read_snippet("smali/Yok.smali")


def test_find_class(nav):
    n, _ = nav
    assert "Main.smali" in n.find_class("Main")
    assert "bulunamadı" in n.find_class("YokSinif")


def test_manifest_summary(nav):
    n, _ = nav
    out = n.manifest_summary()
    assert "com.z" in out and "INTERNET" in out and "Exported" in out


def test_edit_snippet_basari(nav):
    n, d = nav
    out = n.edit_snippet("smali/Main.smali", "gizli_anahtar", "yeni_anahtar")
    assert "güncellendi" in out
    assert "yeni_anahtar" in (d / "smali" / "Main.smali").read_text(encoding="utf-8")


def test_edit_coklu_eslesme(nav):
    n, d = nav
    (d / "smali" / "B.smali").write_text("a\na\n", encoding="utf-8")
    out = n.edit_snippet("smali/B.smali", "a", "b")
    assert "kez geçiyor" in out
    assert (d / "smali" / "B.smali").read_text(encoding="utf-8") == "a\na\n"


def test_edit_bulunamaz(nav):
    n, _ = nav
    assert "bulunamadı" in n.edit_snippet("smali/Main.smali", "YOK_METIN", "x")


def test_traversal_read_reddedilir(nav, tmp_path):
    n, _ = nav
    (tmp_path / "sir.txt").write_text("SIR", encoding="utf-8")
    out = n.read_snippet("../../sir.txt")
    assert "dizin dışı" in out and "SIR" not in out


def test_traversal_edit_yazmaz(nav, tmp_path):
    n, _ = nav
    hedef = tmp_path / "disari.txt"
    hedef.write_text("orijinal", encoding="utf-8")
    out = n.edit_snippet("../../disari.txt", "orijinal", "HACK")
    assert "dizin dışı" in out
    assert hedef.read_text(encoding="utf-8") == "orijinal"


def test_get_navigator(nav):
    _, d = nav
    assert get_navigator(str(d)) is not None
    assert get_navigator(str(d / "yok_dizin")) is None
