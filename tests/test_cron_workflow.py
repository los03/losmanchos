"""cron-tick workflow'u ve cron durumunun kalıcılığı."""
import subprocess
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows" / "cron-tick.yml"


def _wf():
    return yaml.safe_load(WF.read_text(encoding="utf-8"))


def test_zamanlama_ve_ortak_concurrency():
    w = _wf()
    on = w.get("on", w.get(True))                         # PyYAML 'on' anahtarını True yapabilir
    assert on["schedule"][0]["cron"] == "*/30 * * * *" and "workflow_dispatch" in on
    assert w["concurrency"]["group"] == "agent-work"      # batch/train ile aynı dalı yazar: yarışmasın
    assert w["permissions"] == {"contents": "write"}


def test_agir_adimlar_vade_kapisina_bagli():
    steps = _wf()["jobs"]["tick"]["steps"]
    gate_idx = next(i for i, s in enumerate(steps) if s.get("id") == "gate")
    gated = ("steps.gate.outputs.has_due == 'true'",)
    for s in steps[gate_idx + 1:]:
        assert any(g in s.get("if", "") for g in gated), s       # pip/token/koşu/kaydet hep kapılı
    # kapıdan ÖNCE pip kurulumu yok
    assert not any("pip install" in s.get("run", "") for s in steps[: gate_idx + 1])


def test_token_koşudan_sonra_silinir_ve_loga_yazilmaz():
    txt = WF.read_text(encoding="utf-8")
    run = txt.split("Vadesi gelenleri kos")[1].split("Kalici yap")[0]
    assert "rm -f state/token" in run and run.index("agent.cron run") < run.index("rm -f state/token")
    assert "echo \"$DEEPSEEK_TOKEN\"" not in txt and "echo $DEEPSEEK_TOKEN" not in txt


def test_kaydet_adimi_main_e_degil_agent_work_a_iter():
    txt = WF.read_text(encoding="utf-8")
    assert "git push origin HEAD:agent-work" in txt and "origin HEAD:main" not in txt


def test_cron_durumu_lineage_a_gider(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "cron_jobs.json").write_text('[{"id":"a1"}]', encoding="utf-8")
    (tmp_path / "state" / "cron_results.jsonl").write_text('{"id":"a1"}\n', encoding="utf-8")
    (tmp_path / "scripts").mkdir()
    for f in ("persist_data.sh", "persist_learning.py"):
        (tmp_path / "scripts" / f).write_bytes((ROOT / "scripts" / f).read_bytes())
    env = {"PATH": "/usr/bin:/bin:/usr/local/bin", "PYTHONPATH": str(ROOT)}
    subprocess.run(["bash", "scripts/persist_data.sh", "save"], cwd=tmp_path, env=env, capture_output=True)
    assert (tmp_path / "lineage" / "cron_jobs.json").exists()
    assert (tmp_path / "lineage" / "cron_results.jsonl").exists()
    (tmp_path / "state" / "cron_jobs.json").unlink()
    subprocess.run(["bash", "scripts/persist_data.sh", "restore"], cwd=tmp_path, env=env, capture_output=True)
    assert (tmp_path / "state" / "cron_jobs.json").read_text(encoding="utf-8") == '[{"id":"a1"}]'
