"""persist_data.sh: koşular arası veri birikimi + gizli anahtar sızıntı koruması."""
import subprocess
from pathlib import Path

SCRIPT = str(Path(__file__).resolve().parent.parent / "scripts" / "persist_data.sh")


def sh(cwd, arg, env=None):
    return subprocess.run(["bash", SCRIPT, arg], cwd=cwd, capture_output=True, text=True, env=env)


def test_kaydet_ve_geri_yukle(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state/traces.jsonl").write_text('{"kind":"call"}\n{"kind":"call"}\n')
    assert "kaydedildi" in sh(tmp_path, "save").stdout
    assert (tmp_path / "lineage/traces.jsonl").read_text().count("\n") == 2
    (tmp_path / "state/traces.jsonl").unlink()                       # yeni runner: state/ boş
    assert "geri yuklendi" in sh(tmp_path, "restore").stdout
    assert (tmp_path / "state/traces.jsonl").exists()


def test_gizli_anahtar_iceren_dosya_kaydedilmez(tmp_path):
    (tmp_path / "state").mkdir()
    (tmp_path / "state/traces.jsonl").write_text('{"p":"ghp_' + "A" * 36 + '"}\n')
    r = sh(tmp_path, "save")
    assert "ATLANDI" in r.stdout and not (tmp_path / "lineage/traces.jsonl").exists()


def test_deepseek_token_sizintisi_engellenir(tmp_path):
    import os
    (tmp_path / "state").mkdir()
    (tmp_path / "state/traces.jsonl").write_text('{"p":"benim-ozel-token-123"}\n')
    r = sh(tmp_path, "save", env={**os.environ, "DEEPSEEK_TOKEN": "benim-ozel-token-123"})
    assert "ATLANDI" in r.stdout and not (tmp_path / "lineage/traces.jsonl").exists()


def test_ogrenme_skill_ve_gozlem_birikir(tmp_path):
    import json
    import sqlite3
    (tmp_path / "state").mkdir()
    (tmp_path / "state/strategies.json").write_text(json.dumps({"strategies": [{"task": "x"}]}))
    iyi = tmp_path / "skills/oto-nginx-kur"
    iyi.mkdir(parents=True)
    (iyi / "SKILL.md").write_text("---\nname: oto-nginx-kur\ndescription: nginx kurulumu ve ayari\ntags: nginx\n---\n\n"
                                  "1. apt install nginx\n2. systemctl enable nginx\n")
    cop = tmp_path / "skills/oto-cop"
    cop.mkdir()
    (cop / "SKILL.md").write_text("---\nname: oto-cop\ndescription: bir görev\ntags: genel\n---\n\n1. echo A\n2. echo B\n")
    gizli = tmp_path / "skills/oto-sizinti"
    gizli.mkdir()
    (gizli / "SKILL.md").write_text("---\nname: oto-sizinti\ndescription: anahtarli beceri deneme\ntags: x\n---\n\n"
                                    "1. curl -H ghp_" + "A" * 36 + " x\n2. ls -la\n")
    from agent.obsstore import ObsStore
    st = ObsStore(str(tmp_path / "state/observations.db"))
    st.record("task_end", "OK nginx kuruldu", "d", "t")
    st.record("task_end", "ghp_" + "B" * 36 + " sizdi")
    st.close()
    out = sh(tmp_path, "save").stdout
    assert "1 skill, 1 gozlem" in out, out
    assert (tmp_path / "lineage/skills/oto-nginx-kur/SKILL.md").exists()
    assert not (tmp_path / "lineage/skills/oto-cop").exists() and not (tmp_path / "lineage/skills/oto-sizinti").exists()
    assert (tmp_path / "lineage/strategies.json").exists()
    # yeni runner: state/ ve skills/ boş
    import shutil
    shutil.rmtree(tmp_path / "state")
    shutil.rmtree(tmp_path / "skills")
    out = sh(tmp_path, "restore").stdout
    assert "1 skill, 1 gozlem" in out, out
    assert (tmp_path / "skills/oto-nginx-kur/SKILL.md").exists()
    assert json.loads((tmp_path / "state/strategies.json").read_text())["strategies"][0]["task"] == "x"
    con = sqlite3.connect(str(tmp_path / "state/observations.db"))
    assert con.execute("SELECT COUNT(*) FROM obs").fetchone()[0] == 1
    con.close()
    # ikinci restore tekrar eklemez
    sh(tmp_path, "restore")
    con = sqlite3.connect(str(tmp_path / "state/observations.db"))
    assert con.execute("SELECT COUNT(*) FROM obs").fetchone()[0] == 1


def test_traces_lineage_a_sikistirilmis_gider(tmp_path):
    import json
    (tmp_path / "state").mkdir()
    bos = {"kind": "call", "id": "a", "task_id": "t", "ts": 1, "task": "chat", "purpose": "chat", "model": "",
           "system": "S" * 5000, "prompt": "P" * 5000, "response": "", "secs": 1.0, "ok": False}
    iyi = dict(bos, id="b", system="s", prompt="soru", response="gecerli ve yeterince uzun bir cevap", ok=True)
    (tmp_path / "state/traces.jsonl").write_text(json.dumps(bos) + "\n" + json.dumps(iyi) + "\n")
    sh(tmp_path, "save")
    rows = [json.loads(l) for l in (tmp_path / "lineage/traces.jsonl").read_text().splitlines()]
    assert rows[0]["compact"] and rows[0]["system"] == "" and len(rows[0]["prompt"]) == 200
    assert rows[1]["response"].startswith("gecerli") and rows[1]["system"] == "s"
    assert (tmp_path / "lineage/traces.jsonl").stat().st_size < 2000
