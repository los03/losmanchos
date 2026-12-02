"""APK inbox akışı: workflow geçerli YAML, gonder betiği kötü girdiyi reddeder, inbox/*.apk git'e girebilir."""
import subprocess, pathlib, yaml
R = pathlib.Path(__file__).resolve().parent.parent


def test_workflow_yaml_and_trigger():
    w = yaml.safe_load((R / ".github/workflows/apk.yml").read_text(encoding="utf-8"))
    trig = w.get("on") or w.get(True)
    assert trig["push"]["paths"] == ["inbox/**"]
    assert trig["push"]["branches"] == ["main"]


def test_gonder_rejects_non_apk_and_missing(tmp_path):
    s = str(R / "scripts/apk_gonder.sh")
    assert subprocess.run(["bash", s, str(tmp_path / "x.txt")], capture_output=True).returncode == 1
    assert subprocess.run(["bash", s, str(tmp_path / "yok.apk")], capture_output=True).returncode == 1


def test_inbox_apk_not_gitignored():
    r = subprocess.run(["git", "check-ignore", "inbox/x.apk"], cwd=R, capture_output=True)
    assert r.returncode == 1  # 1 = ignore EDİLMİYOR
    r2 = subprocess.run(["git", "check-ignore", "other/x.apk"], cwd=R, capture_output=True)
    assert r2.returncode == 0  # diğer yerlerde apk hâlâ ignore


def test_kaggle_report_log_not_gitignored():
    r = subprocess.run(["git", "check-ignore", "reports/kaggle-apk-last.log"], cwd=R, capture_output=True)
    assert r.returncode == 1  # CI bu logu commit'leyebilmeli (*.log ignore'una rağmen)
