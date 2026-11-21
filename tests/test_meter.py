"""tools.meter: cagri/token sayaci, client sarmalayicisi, run() ozet satiri."""
import json

import pytest

from tools import meter as M
from agent.client import DeepSeekClient
from tests.test_run_flow import make_loop


@pytest.fixture
def mt(tmp_path, monkeypatch):
    m = M.Meter()
    m.enabled = True
    m.file = tmp_path / "meter.jsonl"
    monkeypatch.setattr(M, "_meter", m)
    return m


def test_find_usage_variants():
    assert M._find_usage({"accumulated_token_usage": 123}) == 123
    assert M._find_usage({"v": {"response": {"usage": {"total_tokens": 7}}}}) == 7
    assert M._find_usage({"a": [{"token_usage": 5}]}) == 5
    assert M._find_usage({"v": "metin", "p": "x"}) is None


def test_client_wrapper_counts_calls_and_chars(mt):
    c = DeepSeekClient.__new__(DeepSeekClient)
    def raw(prompt, system_prompt="", parent_id=None, task_type="chat"):
        mt.note_usage(c._meter_call, {"accumulated_token_usage": 42})
        yield "abc"
        yield "de"
    c._complete_raw = raw
    mt.begin_task("g")
    assert "".join(c.complete("pppp", system_prompt="ss", task_type="command")) == "abcde"
    line = mt.end_task()
    row = json.loads(mt.file.read_text().splitlines()[0])
    assert row["calls"] == 1 and row["in_chars"] == 6 and row["out_chars"] == 5
    assert row["real_tokens"] == 42 and row["by_type"] == {"command": 1}
    assert "1 LLM cagrisi" in line and "gercek: 42" in line


def test_disabled_writes_nothing(mt):
    mt.enabled = False
    mt.begin_task("x")
    assert mt.end_task() == "" and not mt.file.exists()


def test_aggregate(mt):
    for n in (300, 900):
        mt.begin_task("t")
        h = mt.start("chat", n)
        mt.finish(h)
        mt.end_task()
    a = M.aggregate(mt.file)
    assert a["tasks"] == 2 and a["avg_est_tokens"] == 200 and a["total_est_tokens"] == 400


def test_aggregate_empty(tmp_path):
    assert M.aggregate(tmp_path / "yok.jsonl") == {"tasks": 0}


def test_run_prints_summary_line(mt, monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\necho hi\n```", "DONE", "OZET"])
    lp._ask = (lambda orig: lambda p, task_type="chat": (mt.finish(mt.start(task_type, len(p))), orig(p, task_type))[1])(lp._ask)
    lp.run("bir sey yap")
    assert any(i.startswith("📊 ") for i in lp.infos)
    assert json.loads(mt.file.read_text().splitlines()[-1])["calls"] >= 3
