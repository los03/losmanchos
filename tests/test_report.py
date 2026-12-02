"""report birim testleri: görev raporu (TaskReport) oluşturma/biçimleme."""
from agent.report import TaskReport


def test_duration_formatlari():
    r = TaskReport(request="test")
    assert r.duration() == "—"              # bitmeden
    r.start_time = 1000.0
    r.end_time = 1045.0
    assert r.duration() == "45s"
    r.end_time = 1000.0 + 125
    assert r.duration() == "2dk 5s"


def test_finish_end_time_yazar():
    r = TaskReport(request="x")
    assert r.end_time == 0
    r.finish()
    assert r.end_time > 0


def test_render_temel_alanlar():
    r = TaskReport(request="bir görev yap", steps=3, tokens=1500)
    r.project_name = "losmanchos"
    r.analysis_goal = "kod analizi"
    r.finish()
    out = r.render()
    assert "bir görev yap" in out and "losmanchos" in out
    assert "kod analizi" in out and "3 adım" in out and "1500 token" in out


def test_render_komut_hata_yedek():
    r = TaskReport(request="x", errors=2, backups=1)
    r.commands = [f"cmd{i}" for i in range(8)]
    out = r.render()
    assert "8 komut çalıştırıldı" in out
    assert "cmd7" in out and "cmd2" not in out   # son 5 gösterilir
    assert "2 hata" in out and "1 yedek" in out


def test_render_quick_checks_ikonlari():
    r = TaskReport(request="x")
    r.quick_checks = [{"command": "ls", "output": "dosyalar", "ok": True},
                      {"command": "cat yok", "output": "hata", "ok": False}]
    out = r.render()
    assert "✅ ls" in out and "❌ cat yok" in out and "dosyalar" in out


def test_render_sonuc_kirpilir():
    r = TaskReport(request="x", result="S" * 500)
    out = r.render()
    assert "📌" in out and ("S" * 300) in out and ("S" * 301) not in out
