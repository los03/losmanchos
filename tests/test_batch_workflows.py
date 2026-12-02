"""Toplu veri/CPU eğitim workflow'larının ve görev listesinin sağlamlığı."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
WF = ROOT / ".github" / "workflows"


def test_batch_tasks_unique_and_nonempty():
    lines = [l for l in (ROOT / "scripts" / "batch_tasks.txt").read_text(encoding="utf-8").splitlines() if l.strip()]
    assert len(lines) >= 50
    assert len(set(lines)) == len(lines)          # tekrar yok: eğitim verisi çeşitli kalsın


def test_workflows_parse_and_share_concurrency():
    b = yaml.safe_load((WF / "run-agent-batch.yml").read_text(encoding="utf-8"))
    assert b["concurrency"]["group"] == "agent-work"   # run-agent/train-cloud ile aynı dalı yazar
    yaml.safe_load((WF / "train-cpu.yml").read_text(encoding="utf-8"))


def test_train_cpu_never_releases_dry_run_or_below_threshold():
    txt = (WF / "train-cpu.yml").read_text(encoding="utf-8")
    assert "inputs.dry_run != true" in txt              # dry_run release'e gitmez
    assert '"$n" -lt 200' in txt                        # eşik kapısı
    assert '"$n" -lt 1 ]' in txt                        # 0 satırda dry_run bile eğitmez
    assert "--min-rows 1" in txt and "dry_run" in txt   # --min-rows 1 yalnız dry_run yolunda
    rel = txt.split("Release (yalniz")[1].split("Ozet")[0]
    assert "min-rows" not in rel


def test_batch_kota_devre_kesici_var():
    wf = (Path(__file__).resolve().parent.parent / ".github" / "workflows" / "run-agent-batch.yml").read_text(encoding="utf-8")
    assert "tools.distill streak --since" in wf and "KOTA BITTI" in wf


def test_run_agent_provider_secilebilir_varsayilan_deepseek():
    wf = (WF / "run-agent.yml").read_text(encoding="utf-8")
    y = yaml.safe_load(wf)
    inp = y[True]["workflow_dispatch"]["inputs"]          # PyYAML 'on' -> True
    assert inp["provider"]["default"] == "deepseek"
    assert "inputs.provider || 'deepseek'" in wf
    assert "LOS_OPENAI_API_KEY_HEADER: X-API-Key" in wf
