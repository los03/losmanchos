"""tools.distill: LLM cagrisi + gorev etiketi kaydi, gizli anahtar maskeleme, disari aktarim."""
import json

import pytest

from tools import distill as D
from agent.client import DeepSeekClient
from tests.test_run_flow import make_loop


@pytest.fixture
def ds(tmp_path, monkeypatch):
    s = D.DistillStore()
    s.enabled = True
    s.file = tmp_path / "traces.jsonl"
    monkeypatch.setattr(D, "_store", s)
    monkeypatch.setattr(D, "is_eval", lambda cid: False)   # rastgele id'ler testi dalgalandirmasin
    return s


def _client(raw):
    c = DeepSeekClient.__new__(DeepSeekClient)
    c._complete_raw = raw
    return c


def _rows(ds):
    return [json.loads(l) for l in ds.file.read_text().splitlines()]


def test_redact_patterns():
    t = "git clone https://u:ghp_" + "a" * 36 + "@github.com/x Bearer " + "b" * 30 + " api_key=" + "c" * 20
    r = D.redact(t)
    assert "ghp_" not in r and "b" * 30 not in r and "c" * 20 not in r
    assert "Bearer ***" in r and "api_key=***" in r
    assert D.redact("") == "" and D.redact("normal metin") == "normal metin"


def test_client_wrapper_records_call(ds):
    c = _client(lambda p, system_prompt="", parent_id=None, task_type="chat": iter(["ab", "cd"]))
    ds.begin_task()
    assert "".join(c.complete("soru", system_prompt="sis", task_type="plan")) == "abcd"
    call = _rows(ds)[0]
    assert call["kind"] == "call" and call["ok"] is True
    assert call["prompt"] == "soru" and call["system"] == "sis" and call["response"] == "abcd"
    assert call["task"] == "plan" and call["task_id"] == ds.task_id


def test_failed_call_recorded_not_ok(ds):
    def raw(p, system_prompt="", parent_id=None, task_type="chat"):
        yield "yarim"
        raise RuntimeError("ag koptu")
    c = _client(raw)
    with pytest.raises(RuntimeError):
        "".join(c.complete("s"))
    call = _rows(ds)[0]
    assert call["ok"] is False and call["response"] == "yarim"


def test_recording_error_never_breaks_client(ds, monkeypatch):
    monkeypatch.setattr(ds, "record_call", lambda *a, **k: 1 / 0)
    c = _client(lambda p, system_prompt="", parent_id=None, task_type="chat": iter(["x"]))
    assert "".join(c.complete("s")) == "x"


def test_disabled_writes_nothing(ds):
    ds.enabled = False
    assert ds.begin_task() is None
    assert ds.record_call("chat", "", "p", "r", 0.1, True) is None
    assert ds.end_task() is None and not ds.file.exists()


def test_task_labels(ds):
    ds.begin_task(); ds.mark_good()
    assert ds.end_task() == "good"
    ds.begin_task()
    assert ds.end_task() == "unknown"
    ds.begin_task(); ds.mark_good()
    assert ds.end_task(failed=True) == "bad"
    assert [r["label"] for r in _rows(ds)] == ["good", "unknown", "bad"]
    assert ds.task_id is None and ds.task_good is False


def test_rotation(ds):
    ds.max_bytes = 50
    ds.record_call("chat", "", "p" * 100, "r" * 100, 0.1, True)
    ds.record_call("chat", "", "yeni", "yeni cevap", 0.1, True)
    assert (ds.file.parent / "traces.1.jsonl").exists()
    assert len(_rows(ds)) == 1


def _seed(ds):
    ds.begin_task()
    ds.record_call("plan", "S", "p1", "cevap bir yeterince uzun metin", 1, True)
    ds.record_call("chat", "", "p2", "kisa", 1, True)             # cok kisa -> atlanir
    ds.record_call("chat", "", "p3", "basarisiz cagri cevabi uzun", 1, False)  # ok=False
    ds.mark_good(); ds.end_task()
    ds.begin_task()
    ds.record_call("chat", "", "p4", "belirsiz gorev cevabi uzun metin", 1, True)
    ds.end_task()
    ds.begin_task()
    ds.record_call("chat", "", "p5", "kotu gorev cevabi uzun metin ok", 1, True)
    ds.end_task(failed=True)


def test_stats_and_export(ds, tmp_path):
    _seed(ds)
    s = D.stats(ds.file)
    assert s["calls"] == 5 and s["by_label"] == {"good": 3, "unknown": 1, "bad": 1}
    out = tmp_path / "sft.jsonl"
    assert D.export_sft(out, ds.file) == 1
    row = json.loads(out.read_text().splitlines()[0])
    assert [m["role"] for m in row["messages"]] == ["system", "user", "assistant"]
    assert row["task"] == "plan" and row["label"] == "good"
    assert D.export_sft(out, ds.file, include_unknown=True) == 2
    assert D.export_sft(out, ds.file, min_chars=1) == 2  # good: p1 + p2 (kisa ama min_chars=1)


def test_stats_empty(tmp_path):
    assert D.stats(tmp_path / "yok.jsonl")["calls"] == 0


def test_run_labels_good_task(ds, monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\necho hi\n```", "DONE", "OZET"])
    lp.run("bir sey yap")
    labels = [r for r in _rows(ds) if r["kind"] == "label"]
    assert labels and labels[-1]["label"] == "good"


def test_run_exception_labels_bad(ds, monkeypatch):
    lp = make_loop(monkeypatch, "TASK", [])
    monkeypatch.setattr(lp, "_run_task", lambda m: (_ for _ in ()).throw(ValueError("patladi")))
    with pytest.raises(ValueError):
        lp.run("x")
    assert [r["label"] for r in _rows(ds) if r["kind"] == "label"] == ["bad"]


def test_call_label_overrides_task_label(ds, tmp_path):
    ds.begin_task()
    ds.record_call("command", "", "p1", "kotu komut uretimi metni uzun", 1, True)
    ds.mark_last("bad")                                   # komut patladi
    ds.record_call("command", "", "p2", "duzeltilmis komut uretimi uzun", 1, True)
    ds.mark_good(); ds.end_task()                         # gorev sonunda basarili
    s = D.stats(ds.file)
    assert s["by_label"] == {"good": 1, "bad": 1, "unknown": 0}
    out = tmp_path / "o.jsonl"
    assert D.export_sft(out, ds.file) == 1
    assert json.loads(out.read_text().splitlines()[0])["messages"][-2]["content"] == "p2"


def test_settle_labels_pending_calls_once(ds):
    ds.begin_task()
    ds.record_call("chat", "", "a", "cevap a yeterince uzun", 1, True)
    ds.record_call("chat", "", "b", "cevap b yeterince uzun", 1, True)
    ds.settle("bad")                                      # method engine asamasi basarisiz
    ds.record_call("chat", "", "c", "cevap c yeterince uzun", 1, True)
    ds.mark_good(); ds.end_task()                         # eski akis basarili
    assert D.stats(ds.file)["by_label"] == {"good": 1, "bad": 2, "unknown": 0}
    ds.begin_task(); ds.settle("good")                    # bos settle: yazilmaz
    n = len(_rows(ds))
    ds.settle("good")
    assert len(_rows(ds)) == n


def test_failed_command_marks_generating_call_bad(ds, monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\nfoo\n```", ""], exec_ok=False)
    orig = lp._ask

    def ask(prompt, task_type="chat"):
        out = orig(prompt, task_type)
        ds.record_call(task_type, "", prompt, out or "bos", 0.1, True)
        return out
    lp._ask = ask
    lp.run("x")
    rows = _rows(ds)
    first = [r for r in rows if r["kind"] == "call"][0]
    assert any(r.get("call_ids") == [first["id"]] and r["label"] == "bad" for r in rows)


def _fake_runner(resolved_flags):
    from types import SimpleNamespace as NS
    return NS(results=[NS(observation=NS(kind="success" if f else "no_response"), resolved=f)
                       for f in resolved_flags])


@pytest.mark.parametrize("flags,expected", [([True, True], "good"), ([False, False], "bad"),
                                            ([True, False], None)])
def test_method_engine_settles(ds, monkeypatch, flags, expected):
    import agent.expert as E
    import agent.learn as LR
    import agent.method as M
    lp = make_loop(monkeypatch, "TASK", [])
    runner = _fake_runner(flags)
    runner.run = lambda: "RAPOR"
    runner.memory_notes = []
    monkeypatch.setattr(M, "MethodRunner", lambda **k: runner)
    monkeypatch.setattr(E, "get_expertise", lambda *a, **k: {"domain": "x", "steps": []})

    class StubLearner:
        def __init__(self, *a, **k): pass
        def check_scope(self, t): return True, ""
        def prepare(self, t): return ""
        def learn_from(self, *a, **k): return []
    monkeypatch.setattr(LR, "Learner", StubLearner)
    lp._green = lambda s: None
    ds.begin_task()
    cid = ds.record_call("chat", "", "p", "method engine cevabi yeterince uzun", 1, True)
    import agent.loop as L
    # make_loop genel motoru sahte ile degistirir; gercek metodu sinifdan cagir
    assert L.AgentLoop._run_with_method(lp, "gorev", target=None, recon=None) == "RAPOR"
    labels = [r for r in _rows(ds) if r["kind"] == "label"]
    if expected is None:                       # kismen cozuldu: asama etiketsiz, gorev karar verir
        assert labels == []
    else:
        assert labels == [{**labels[0], "call_ids": [cid], "label": expected}]


def test_eval_split_deterministic_and_excluded_from_export(tmp_path):
    assert D.is_eval("00000000000a") is True and D.is_eval("000000000001") is False
    assert D.is_eval("zz") is False and D.is_eval("00000000000a") == D.is_eval("00000000000a")
    f = tmp_path / "t.jsonl"
    rows = [{"kind": "call", "id": i, "task_id": "T", "task": "chat", "purpose": "intent",
             "prompt": "p" + i, "response": "cevap yeterince uzun " + i, "ok": True}
            for i in ("00000000000a", "000000000001", "000000000002")]
    rows.append({"kind": "label", "task_id": "T", "label": "good"})
    f.write_text("\n".join(json.dumps(r) for r in rows))
    out = tmp_path / "o.jsonl"
    assert D.export_sft(out, f) == 2                         # eval satiri (…0a) egitime girmedi
    assert [c["id"] for c in D.eval_calls(f)] == ["00000000000a"]
    assert D.eval_calls(f, purpose="baska") == []
    assert json.loads(out.read_text().splitlines()[0])["purpose"] == "intent"


def test_purpose_recorded_and_defaults_to_task(ds):
    from agent.purpose import purpose
    ds.record_call("chat", "", "p", "r", 1, True)
    with purpose("intent"):
        ds.record_call("chat", "", "p", "r", 1, True)
    rows = _rows(ds)
    assert rows[0]["purpose"] == "chat" and rows[1]["purpose"] == "intent"
    assert D.stats(ds.file)["by_task"] == {"chat": 1, "intent": 1}


def test_export_dedupes_pairs_and_caps_per_prompt(ds, tmp_path):
    ds.begin_task()
    for i in range(5):                       # ayni prompt, ayni cevap x5 -> 1
        ds.record_call("chat", "", "ayni", "ayni cevap yeterince uzun metin", 1, True)
    for i in range(4):                       # ayni prompt, 4 farkli cevap -> en fazla 2 (biri yukarida sayildi)
        ds.record_call("chat", "", "ayni", f"farkli cevap numara {i} yeterince uzun", 1, True)
    ds.record_call("chat", "", "baska", "baska prompt cevabi yeterince uzun", 1, True)
    ds.mark_good(); ds.end_task()
    out = tmp_path / "o.jsonl"
    assert D.export_sft(out, ds.file) == 3                      # ayni:2 + baska:1
    assert D.export_sft(out, ds.file, max_per_prompt=10) == 6   # 1 ortak + 4 farkli + baska
