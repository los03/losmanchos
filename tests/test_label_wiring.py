"""run() damitma etiketlerini baglar: dogrulanmis basari good, istisna bad, sinyal yok unknown."""
import json
from types import SimpleNamespace

import pytest

from tools import distill


@pytest.fixture
def store(tmp_path, monkeypatch):
    st = distill.DistillStore()
    st.file = tmp_path / "traces.jsonl"
    st.enabled = True
    monkeypatch.setattr(distill, "_store", st)
    return st


def _labels(st):
    rows = [json.loads(x) for x in st.file.read_text().splitlines()] if st.file.exists() else []
    return [r["label"] for r in rows if r.get("kind") == "label" and "task_id" in r]


def _loop():
    from agent.loop import AgentLoop
    lp = AgentLoop.__new__(AgentLoop)
    return lp


def test_good_after_mark(store):
    lp = _loop()
    lp._distill_begin(); lp._distill_good(); lp._distill_end(False)
    assert _labels(store) == ["good"]


def test_unknown_without_signal(store):
    lp = _loop()
    lp._distill_begin(); lp._distill_end(False)
    assert _labels(store) == ["unknown"]


def test_bad_on_failure(store):
    lp = _loop()
    lp._distill_begin(); lp._distill_good(); lp._distill_end(True)
    assert _labels(store) == ["bad"]


def test_bad_last_labels_call(store):
    lp = _loop()
    lp._distill_begin()
    cid = store.record_call("command", "s", "p", "r", 0.1, True)
    lp._distill_bad_last(); lp._distill_end(False)
    rows = [json.loads(x) for x in store.file.read_text().splitlines()]
    assert any(r.get("call_ids") == [cid] and r["label"] == "bad" for r in rows)
