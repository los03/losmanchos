"""scripts/train_lora.py veri dogrulama kismi + local_model.sh sozdizimi (egitimin kendisi GPU ister, test disi)."""
import json
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import train_lora as T  # noqa: E402


def row(*pairs):
    return {"messages": [{"role": r, "content": c} for r, c in pairs]}


def test_validate_accepts_with_and_without_system():
    T.validate_row(row(("user", "a"), ("assistant", "b")))
    T.validate_row(row(("system", "s"), ("user", "a"), ("assistant", "b")))


@pytest.mark.parametrize("bad", [
    row(("assistant", "b"), ("user", "a")),               # rol sirasi
    row(("user", "a")),                                   # eksik
    row(("user", " "), ("assistant", "b")),               # bos icerik
    {"messages": "yok"}, {},
])
def test_validate_rejects(bad):
    with pytest.raises(ValueError):
        T.validate_row(bad)


def test_load_rows_and_check_only(tmp_path, capsys):
    f = tmp_path / "d.jsonl"
    f.write_text(json.dumps(row(("user", "a"), ("assistant", "b"))) + "\n\n" +
                 json.dumps({**row(("system", "s"), ("user", "c"), ("assistant", "d")), "task": "x"}) + "\n")
    assert len(T.load_rows(f)) == 2
    assert T.main(["--data", str(f), "--check-only"]) == 0
    assert "2 ornek" in capsys.readouterr().out


def test_too_few_rows_refuses_before_importing_heavy_libs(tmp_path, capsys):
    f = tmp_path / "d.jsonl"
    f.write_text(json.dumps(row(("user", "a"), ("assistant", "b"))) + "\n")
    assert T.main(["--data", str(f)]) == 2                # torch/trl yuklenmeden durur
    assert "min-rows" in capsys.readouterr().err


def test_export_output_is_valid_training_input(tmp_path):
    from tools import distill as D
    f, out = tmp_path / "t.jsonl", tmp_path / "sft.jsonl"
    rows = [{"kind": "call", "id": "000000000001", "task_id": "T", "task": "plan", "purpose": "plan",
             "system": "S", "prompt": "p", "response": "yeterince uzun bir cevap", "ok": True},
            {"kind": "label", "task_id": "T", "label": "good"}]
    f.write_text("\n".join(json.dumps(r) for r in rows))
    assert D.export_sft(out, f) == 1
    assert len(T.load_rows(out)) == 1


def test_local_model_script_syntax_and_usage():
    sh = ROOT / "scripts" / "local_model.sh"
    assert subprocess.run(["sh", "-n", str(sh)]).returncode == 0
    r = subprocess.run(["sh", str(sh), "bogus"], capture_output=True, text=True)
    assert r.returncode == 2 and "kullanim" in r.stdout
