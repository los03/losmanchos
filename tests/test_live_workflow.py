"""live.yml: push ile tetiklenir ve sonucu git-okunur reports/live-last.md'ye yazar.
Sandbox commit yorumunu API'siz okuyamaz; bu kopya tek token'sız okuma yoludur."""
from pathlib import Path
import yaml

WF = Path(__file__).resolve().parent.parent / ".github" / "workflows" / "live.yml"


def _wf():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def test_live_push_ile_tetiklenir():
    # PyYAML 'on:' anahtarini True'ya cevirebilir -> iki ihtimali de dene
    wf = _wf()
    on = wf.get("on", wf.get(True))
    push = on["push"]
    assert "main" in push["branches"]
    assert ".github/live-trigger" in push["paths"]


def test_live_sonucu_reports_a_yazar():
    raw = WF.read_text(encoding="utf-8")
    # git-okunur ozet kalici olmali ve commit'lenmeli
    assert "reports/live-last.md" in raw
    assert "git add reports/live-last.md" in raw
    assert "git push" in raw
