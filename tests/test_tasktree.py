"""agent/tasktree.py: alt görev bağımlılık sırası ve LLM yanıtı ayrıştırma."""
import agent.tasktree as TT
from agent.tasktree import SubTask, next_ready


class _C:
    def __init__(self, text): self.text = text
    def complete(self, prompt, task_type=""):
        yield self.text[:10]
        yield self.text[10:]


def test_next_ready_bagimlilik():
    s = [SubTask(1, "a"), SubTask(2, "b", [1]), SubTask(3, "c")]
    assert next_ready(s).id == 1
    s[0].status = "done"
    assert next_ready(s).id == 2
    s[1].status = "running"
    assert next_ready(s).id == 3


def test_next_ready_biten_bagimlilik_yoksa_none():
    s = [SubTask(1, "a", [2]), SubTask(2, "b", [1])]   # döngü
    assert next_ready(s) is None
    assert next_ready([]) is None


def test_decompose_json():
    txt = 'işte: {"subtasks":[{"id":1,"title":"a"},{"id":2,"title":"b","depends_on":[1]}]} bitti'
    out = TT.decompose(_C(txt), "büyük görev")
    assert [(x.id, x.depends_on) for x in out] == [(1, []), (2, [1])]


def test_decompose_en_fazla_10_ve_baslik_kirpilir():
    import json
    items = [{"id": i, "title": "x" * 300} for i in range(1, 15)]
    out = TT.decompose(_C(json.dumps({"subtasks": items})), "g")
    assert len(out) == 10 and len(out[0].title) == 100


def test_decompose_bozuk_yanit_tek_gorev():
    for txt in ["json yok", "{bozuk json", '{"subtasks": []}']:
        out = TT.decompose(_C(txt), "asıl görev")
        assert len(out) == 1 and out[0].title == "asıl görev"
