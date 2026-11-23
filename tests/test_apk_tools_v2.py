"""apk_tools_v2 birim testleri: decompile APK overview/read/edit (snapshot'lı).

apk_edit_snippet TAM dosya yazmaz, snapshot alır, tek eşleşme ister, smali metot
sayısını doğrular. Yanlış edit APK'yı bozar."""
import pytest
from agent import apk_tools_v2 as A


@pytest.fixture
def apk(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    d = tmp_path / "decompiled"
    (d / "smali").mkdir(parents=True)
    (d / "smali" / "A.smali").write_text(
        ".class public LA;\n.method public foo()V\n    return-void\n.end method\n", encoding="utf-8")
    (d / "apktool.yml").write_text('versionName: "1.2.3"\nminSdkVersion: 21\n', encoding="utf-8")
    (d / "AndroidManifest.xml").write_text(
        '<manifest package="com.x.y">'
        '<uses-permission android:name="android.permission.INTERNET"/>'
        '<activity android:name=".Main" android:exported="true"/></manifest>',
        encoding="utf-8")
    return d


def test_overview(apk):
    out = A.apk_overview(str(apk))
    assert "smali/:" in out and "Sürüm: 1.2.3" in out
    assert "com.x.y" in out and "INTERNET" in out and "Exported: 1" in out


def test_overview_dizin_yok(tmp_path):
    assert "Dizin yok" in A.apk_overview(str(tmp_path / "yok"))


def test_read_snippet_aralik_ve_smali_marker(apk):
    out = A.apk_read_snippet(str(apk), "smali/A.smali", start=1, lines=2)
    assert "1-2/4" in out and "🔧" in out      # .method işareti
    assert "📦" in out                           # .class işareti


def test_read_snippet_yok(apk):
    assert "Dosya yok" in A.apk_read_snippet(str(apk), "smali/Yok.smali")


def test_read_snippet_binary(apk):
    (apk / "bin.dat").write_bytes(b"\x00\x01\x02metin")
    assert "Binary" in A.apk_read_snippet(str(apk), "bin.dat")


def test_edit_snippet_basari_ve_snapshot(apk, tmp_path):
    out = A.apk_edit_snippet(str(apk), "smali/A.smali",
                             "    return-void", "    return-void  # düzenlendi",
                             reason="test")
    assert "güncellendi" in out and "Snapshot:" in out
    assert "düzenlendi" in (apk / "smali" / "A.smali").read_text(encoding="utf-8")
    # snapshot dizini oluştu
    assert (tmp_path / "state" / "apk_snapshots").exists()


def test_edit_coklu_eslesme_uyarir(apk):
    f = apk / "smali" / "B.smali"
    f.write_text("x\nx\n", encoding="utf-8")
    out = A.apk_edit_snippet(str(apk), "smali/B.smali", "x", "y")
    assert "kez geçiyor" in out
    assert f.read_text(encoding="utf-8") == "x\nx\n"   # değişmedi


def test_edit_bulunamazsa_yakin_eslesme(apk):
    out = A.apk_edit_snippet(str(apk), "smali/A.smali", ".method public bar()V", "x")
    assert "yakın satır" in out or "bulunamadı" in out


def test_edit_smali_metot_sayisi_degisirse_uyarir(apk):
    # .method satırını silen bir edit -> metot sayısı düşer -> uyarı
    out = A.apk_edit_snippet(str(apk), "smali/A.smali",
                             ".method public foo()V\n", "")
    assert "metot sayısı değişti" in out


def test_suggest_close_match_bos_old():
    assert "old_text boş" in A._suggest_close_match("içerik", "   ", "x.smali")


# ─── traversal guard: decompiled_dir DIŞINA okuma/yazma engeli ───

def test_read_disari_yol_reddedilir(apk, tmp_path):
    gizli = tmp_path / "gizli.txt"
    gizli.write_text("SIR", encoding="utf-8")
    out = A.apk_read_snippet(str(apk), "../gizli.txt")
    assert "dizin dışı" in out
    assert "SIR" not in out                      # okunmadı


def test_edit_disari_yol_yazmaz(apk, tmp_path):
    hedef = tmp_path / "disari.txt"
    hedef.write_text("orijinal", encoding="utf-8")
    out = A.apk_edit_snippet(str(apk), "../disari.txt", "orijinal", "ELE GECIRILDI")
    assert "dizin dışı" in out
    assert hedef.read_text(encoding="utf-8") == "orijinal"   # yazılmadı
