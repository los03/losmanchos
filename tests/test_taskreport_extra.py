"""agent/report.py: TaskReport süre biçimi ve render içeriği."""
from agent.report import TaskReport


def test_duration_bitmeden_tire():
    assert TaskReport(request="x").duration() == "—"


def test_duration_saniye_ve_dakika():
    r = TaskReport(request="x", start_time=100.0)
    r.end_time = 145.0
    assert r.duration() == "45s"
    r.end_time = 100.0 + 125
    assert r.duration() == "2dk 5s"


def test_finish_end_time_koyar():
    r = TaskReport(request="x")
    r.finish()
    assert r.end_time >= r.start_time and r.duration() != "—"


def test_render_temel_alanlar():
    r = TaskReport(request="a" * 200, steps=3, tokens=120, project_name="demo",
                   analysis_goal="hedef", result="bitti")
    out = r.render()
    assert "a" * 80 in out and "a" * 81 not in out      # istek 80 krk ile kesilir
    assert "📁 Proje: demo" in out and "🎯 hedef" in out
    assert "3 adım" in out and "~120 token" in out and "📌 bitti" in out


def test_render_komutlar_son_besi_ve_hata_yedek():
    r = TaskReport(request="x", commands=[f"cmd{i}" for i in range(8)], errors=2, backups=1)
    out = r.render()
    assert "8 komut çalıştırıldı" in out
    assert "cmd7" in out and "cmd3" in out and "cmd2" not in out
    assert "2 hata" in out and "1 yedek" in out


def test_render_hizli_kontrol_ikonlari_ve_sonuc_kesme():
    r = TaskReport(request="x", result="r" * 500,
                   quick_checks=[{"ok": True, "command": "ls", "output": "a\nb"},
                                 {"ok": False, "command": "nmap"}])
    out = r.render()
    assert "✅ ls" in out and "→ a b" in out and "❌ nmap" in out
    assert "r" * 300 in out and "r" * 301 not in out


def test_render_dizin_sonucu_kesilmez():
    uzun = "Dizin içeriği: " + "d" * 400
    assert uzun in TaskReport(request="x", result=uzun).render()
