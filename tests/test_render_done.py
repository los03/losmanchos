"""İşlem bitti ayırıcısı: çizgi + durum basar, çökmez."""
def test_done_divider_calisir(capsys):
    from ui import render
    render.done_divider(ok=True, elapsed=5.0)
    out = capsys.readouterr().out
    assert "İŞLEM BİTTİ" in out and "─" in out and "5.0s" in out


def test_done_divider_hata():
    from ui import render
    render.done_divider(ok=False, note="iptal edildi")   # çökmemeli
