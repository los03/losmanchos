"""agent.route_gate: metrikler, esik + histerezis, terfi/geri alma, guvenli varsayilanlar."""
import json

import pytest

from agent import route_gate as G
from agent import router


def test_token_f1_and_empty():
    assert G.token_f1("a b c", "a b c") == 1.0
    assert G.token_f1("a b", "c d") == 0.0
    assert 0 < G.token_f1("a b c", "a b d") < 1
    assert G.token_f1("", "") == 1.0 and G.token_f1("a", "") == 0.0


def test_intent_score_json_and_plain():
    assert G.intent_score('{"category": "task", "why": "x"}', '```json\n{"category":"TASK"}\n```') == 1.0
    assert G.intent_score("CHAT", '{"category": "TASK"}') == 0.0
    assert G.intent_score("bilmem", '{"category": "TASK"}') == 0.0


def test_command_score_exact_vs_close():
    assert G.command_score("```bash\nls -la\n```", "```bash\nls  -la\n```") == 1.0
    s = G.command_score("```bash\nls -l /tmp\n```", "```bash\nls -la /tmp\n```")
    assert 0 < s <= 0.9


class FakeLocal:
    def __init__(self, fn=None, exc=None):
        self.fn, self.exc = fn or (lambda p: ""), exc

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        if self.exc:
            raise self.exc
        yield self.fn(prompt)


def _calls(n, purpose="intent"):
    return [{"prompt": f"p{i}", "response": '{"category": "TASK"}', "task": "chat", "system": "",
             "purpose": purpose} for i in range(n)]


def test_evaluate_scores_and_errors():
    res = G.evaluate(FakeLocal(lambda p: '{"category": "TASK"}'), _calls(10), "intent")
    assert res == {"n": 10, "errors": 0, "err_rate": 0.0, "mean": 1.0}
    res = G.evaluate(FakeLocal(exc=RuntimeError("x")), _calls(4), "intent")
    assert res["errors"] == 4 and res["mean"] == 0.0
    res = G.evaluate(FakeLocal(lambda p: "  "), _calls(2), "intent")
    assert res["errors"] == 2
    assert G.evaluate(FakeLocal(), _calls(10), "intent", limit=3)["n"] == 3


@pytest.mark.parametrize("purpose,cur,n,mean,err,expected", [
    ("intent", "deepseek", 30, 0.97, 0.0, "local"),        # terfi
    ("intent", "deepseek", 29, 0.99, 0.0, None),           # veri yetersiz
    ("intent", "deepseek", 30, 0.94, 0.0, None),           # esik alti
    ("intent", "deepseek", 30, 0.99, 0.2, None),           # cok hata
    ("chat",   "deepseek", 500, 1.0, 0.0, None),           # terfi edilemez amac
    ("intent", "local", 30, 0.92, 0.0, None),              # histerezis bandi: yerinde kal
    ("intent", "local", 30, 0.89, 0.0, "deepseek"),        # geri al
    ("intent", "local", 30, 0.99, 0.2, "deepseek"),        # hata artti: geri al
    ("intent", "local", 5, 0.0, 1.0, None),                # veri yetersiz: dokunma
])
def test_decide(purpose, cur, n, mean, err, expected):
    assert G.decide(purpose, cur, {"n": n, "mean": mean, "err_rate": err}) == expected


def _write_traces(path, n, purpose="intent"):
    rows = [{"kind": "call", "id": f"{i * 5:012x}", "task_id": "T", "task": "chat", "purpose": purpose,
             "prompt": f"p{i}", "system": "", "response": '{"category": "TASK"}', "ok": True}
            for i in range(n)]                      # id'ler 5'in kati => hepsi degerlendirme seti
    rows.append({"kind": "label", "task_id": "T", "label": "good"})
    path.write_text("\n".join(json.dumps(r) for r in rows))


def test_update_routes_promotes_and_writes_only_when_apply(tmp_path):
    t, r = tmp_path / "t.jsonl", tmp_path / "routing.json"
    _write_traces(t, 30)
    good = FakeLocal(lambda p: '{"category": "TASK"}')
    rep = G.update_routes(good, t, r, apply=False)
    assert rep[0]["to"] == "local" and not r.exists()          # kuru calisma: yazmaz
    G.update_routes(good, t, r, apply=True)
    assert router.load_routes(r) == {"intent": "local"}
    # model bozulursa geri alinir
    bad = FakeLocal(lambda p: "CHAT")
    rep = G.update_routes(bad, t, r, apply=True)
    assert rep[0]["from"] == "local" and rep[0]["to"] == "deepseek"
    assert router.load_routes(r) == {"intent": "deepseek"}


def test_update_routes_no_data_or_unpromotable_changes_nothing(tmp_path):
    t, r = tmp_path / "t.jsonl", tmp_path / "routing.json"
    _write_traces(t, 100, purpose="chat")                        # terfi edilemez amac
    assert G.update_routes(FakeLocal(lambda p: "x"), t, r, apply=True) == [] and not r.exists()
    assert G.update_routes(FakeLocal(), tmp_path / "yok.jsonl", r, apply=True) == []


def test_readiness_counts_eval_and_train(tmp_path):
    t = tmp_path / "t.jsonl"
    rows = []
    for i in range(40):                                  # 40 intent cagrisi, id'ler 5'in kati => eval
        rows.append({"kind": "call", "id": f"{i * 5:012x}", "task_id": "T", "task": "chat",
                     "purpose": "intent", "prompt": f"p{i}", "system": "",
                     "response": "yeterince uzun cevap metni " + str(i), "ok": True})
    for i in range(3):                                   # 3 egitim cagrisi (eval degil)
        rows.append({"kind": "call", "id": f"{i * 5 + 1:012x}", "task_id": "T", "task": "chat",
                     "purpose": "plan_steps", "prompt": f"q{i}", "system": "",
                     "response": "yeterince uzun cevap metni " + str(i), "ok": True})
    rows.append({"kind": "label", "task_id": "T", "label": "good"})
    t.write_text("\n".join(json.dumps(r) for r in rows))
    r = G.readiness(t, tmp_path / "routing.json")
    assert r["purposes"]["intent"] == {"eval_good": 40, "need": 30, "ready": True, "route": "deepseek"}
    assert r["purposes"]["plan_steps"]["eval_good"] == 0 and not r["purposes"]["command"]["ready"]
    assert r["train_examples"] == 3 and r["train_ready"] is False
