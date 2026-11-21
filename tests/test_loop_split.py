"""loop.py bölündükten sonra AgentLoop API'si ve preflight bozulmamış olmalı."""
import ast
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent

METHODS = ["__init__", "_ask", "_ask_with_retry", "run", "_green",
           "_system_prompt", "_identity_prefix", "_get_history", "_initial_prompt", "_continue_prompt",
           "_run_bugbounty_shortcut", "_self_critique", "_iterative_improve",
           "_handle_ui_command", "_run_evolution", "_run_with_method"]


def test_agentloop_keeps_all_methods():
    from agent.loop import AgentLoop
    missing = [m for m in METHODS if not hasattr(AgentLoop, m)]
    assert not missing, missing


def test_backward_compatible_names():
    import agent.loop as L
    for name in ("_final_clean", "TaskState", "SYSTEM_BASE", "log"):
        assert hasattr(L, name), name


def test_no_duplicate_method_definitions():
    seen = {}
    for f in sorted((BASE / "agent").glob("loop*.py")):
        tree = ast.parse(f.read_text(encoding="utf-8"))
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            for fn in [n for n in cls.body if isinstance(n, ast.FunctionDef)]:
                if fn.name in ("__init__",) and cls.name != "AgentLoop":
                    continue
                assert fn.name not in seen, f"{fn.name} hem {seen[fn.name]} hem {f.name} içinde"
                seen[fn.name] = f.name


def test_loop_py_stays_small():
    n = len((BASE / "agent" / "loop.py").read_text(encoding="utf-8").splitlines())
    assert n < 1200, f"loop.py tekrar şişti: {n} satır"


def test_preflight_does_not_report_moved_methods():
    from agent.preflight import check_loop
    out, _ = check_loop()
    msgs = " | ".join(s.message for s in out)
    assert "metodu yok" not in msgs and "dongusu yok" not in msgs, msgs


def test_final_clean_unchanged_behavior():
    from agent.loop import _final_clean
    assert _final_clean("merhaba FINISHED") == "merhaba"
    assert "kind" not in _final_clean('{"kind": "chat", "x": 1}')


def test_run_is_decomposed():
    """AgentLoop.run() tekrar dev bir fonksiyona donmesin."""
    tree = ast.parse((BASE / "agent" / "loop.py").read_text(encoding="utf-8"))
    cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "AgentLoop")
    fn = next(n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "_run_task")
    assert fn.end_lineno - fn.lineno < 100, fn.end_lineno - fn.lineno
    for name in ("_begin_task", "_dispatch_intent", "_prepare_task", "_make_plan",
                 "_dispatch_step", "_step_done", "_step_chat", "_step_command"):
        assert any(isinstance(n, ast.FunctionDef) and n.name == name for n in cls.body), name
