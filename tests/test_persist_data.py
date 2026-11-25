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
