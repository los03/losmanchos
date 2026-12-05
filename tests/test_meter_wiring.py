"""Token olcumu DeepSeekClient ve gorev sinirlarina bagli mi (meter.jsonl dolsun)."""
import json

from agent.client import DeepSeekClient
from tools import meter as mt


def _client(monkeypatch, chunks):
    c = DeepSeekClient.__new__(DeepSeekClient)
    monkeypatch.setattr(c, "_complete_raw", lambda *a, **k: iter(chunks), raising=False)
    return c


def test_complete_cagriyi_meter_a_yazar(monkeypatch, tmp_path):
    m = mt.Meter()
    m.file = tmp_path / "meter.jsonl"
    monkeypatch.setattr(mt, "_meter", m)
    m.begin_task("deneme")
    c = _client(monkeypatch, ["abc", "de"])
    assert "".join(c.complete("merhaba", "sistem", task_type="chat")) == "abcde"
    assert len(m.task["calls"]) == 1
    h = m.task["calls"][0]
    assert h["type"] == "chat" and h["out"] == 5 and h["in"] >= len("merhaba") + len("sistem")
    m.end_task()
    row = json.loads(m.file.read_text().splitlines()[-1])
    assert row["calls"] == 1 and row["label"] == "deneme" and row["est_tokens"] > 0


def test_meter_hatasi_ajani_bozmaz(monkeypatch):
    class Bozuk:
        def start(self, *a, **k):
            raise RuntimeError("x")
    monkeypatch.setattr(mt, "get_meter", lambda: Bozuk())
    c = _client(monkeypatch, ["ok"])
    assert "".join(c.complete("p")) == "ok"
