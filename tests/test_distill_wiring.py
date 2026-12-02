"""loop.py damıtma etiketlemesi bağlı mı? (begin/good/end yolları)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LOOP = (ROOT / "agent" / "loop.py").read_text(encoding="utf-8")


def test_distill_helpers_defined():
    assert "def _distill_begin" in LOOP
    assert "def _distill_good" in LOOP
    assert "def _distill_end" in LOOP


def test_distill_begin_in_run_task():
    # _run_task gövdesinde begin çağrısı olmalı
    idx = LOOP.index("def _run_task")
    body = LOOP[idx:idx + 800]
    assert "_distill_begin" in body


def test_distill_good_on_success_paths():
    # En az iki success yolunda mark_good benzeri çağrı
    assert LOOP.count("_distill_good()") >= 3
    assert LOOP.count("_distill_end") >= 4


def test_syntax():
    ast.parse(LOOP)


def test_run_task_sarmalayici_acik_gorevi_kapatir():
    # _run_task: begin -> gövde -> finally close_if_open (erken return/istisna etiketsiz kalmasın)
    assert "def _run_task_body" in LOOP and "_distill_close_if_open(failed=not ok)" in LOOP


def test_good_yalniz_dogrulanmis_hukumle():
    assert 'if "HÜKÜM: TAMAMLANDI" in _res' in LOOP


def test_close_if_open_davranisi(tmp_path, monkeypatch):
    import tools.distill as D
    monkeypatch.setattr(D, "_store", None)
    st = D.get_store()
    st.enabled = True
    rows = []
    monkeypatch.setattr(st, "_append", lambda row: rows.append(row))   # gerçek traces.jsonl'e yazma
    st.begin_task()
    assert st.task_id
    from agent.loop import AgentLoop
    loop = AgentLoop.__new__(AgentLoop)
    loop._distill_close_if_open(failed=True)
    assert st.task_id is None            # kapandı
    assert rows and rows[-1]["label"] == "bad"
    loop._distill_close_if_open(failed=True)   # ikinci çağrı zararsız (açık görev yok)
