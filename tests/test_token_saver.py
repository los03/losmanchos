"""Token tasarrufu degisiklikleri: smart_trim, max_iter, tek bellek blogu, akilli yansima."""
from types import SimpleNamespace as NS

import agent.loop as L
from agent import executor
from agent.outtrim import smart_trim, silent_failure
from tests.test_run_flow import make_loop


def test_smart_trim_short_unchanged():
    assert smart_trim("abc", 100) == "abc"


def test_smart_trim_keeps_error_in_middle_and_tail():
    text = "basla\n" + "\n".join(f"satir {i}" for i in range(400)) \
        + "\nFATAL: ortadaki hata\n" + "\n".join(f"devam {i}" for i in range(400)) + "\nson satir"
    out = smart_trim(text, 800)
    assert len(out) <= 900
    assert out.startswith("basla") and out.endswith("son satir")
    assert "FATAL: ortadaki hata" in out


def test_smart_trim_drops_repeats():
    text = "ayni satir\n" * 500 + "benzersiz hata: Traceback"
    out = smart_trim(text, 300)
    assert out.count("ayni satir") == 1 and "Traceback" in out


def test_silent_failure():
    assert silent_failure("Traceback (most recent call last):\n  x\nValueError: bad")
    assert silent_failure("bash: foo: command not found")
    assert silent_failure("her sey yolunda") == ""
    assert silent_failure("") == ""


def test_iterative_improve_honors_max_iter(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", [])
    del lp._iterative_improve            # gercek metodu test et
    n = []
    lp._self_critique = lambda s, f, t: n.append(1) or "- yeni aksiyon numara %d icin uzun yeterli metin" % len(n)
    lp._ask = lambda p, task_type="chat": "KOMUT_YOK: test"
    lp.on_info = lambda t: None
    lp._iterative_improve(task_summary="x", findings="y", max_iter=2)
    assert len(n) == 2


def test_continue_prompt_memory_block_once(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", [])
    del lp._continue_prompt
    lp.memory.data = {"errors": [{"error": "ozel-hata-izi", "solution": "s", "occurrences": 1}]}
    st = L.TaskState(request="x")
    st.plan, st.last_command, st.last_ok, st.current_step = ["a"], "ls", True, 1
    p = lp._continue_prompt(st, "fb")
    assert p.count("ozel-hata-izi") == 1


def _fail_loop(monkeypatch, replies, known=""):
    lp = make_loop(monkeypatch, "TASK", replies, plan=("a", "b", "c"), exec_ok=False)
    lp.memory.lookup_solution = lambda e: known
    calls = []
    monkeypatch.setattr(L.reflector, "reflect_on_failure",
                        lambda *a, **k: calls.append(1) or "daha basit komut dene")
    return lp, calls


def test_reflect_not_called_on_first_failure(monkeypatch):
    lp, calls = _fail_loop(monkeypatch, ["```bash\nfoo\n```", ""])
    lp.run("x")
    assert calls == []


def test_reflect_called_on_second_failure_and_injected(monkeypatch):
    lp, calls = _fail_loop(monkeypatch, ["```bash\nfoo\n```", "```bash\nbar\n```", ""])
    lp.run("x")
    assert len(calls) == 1
    assert any("ANALIZ: daha basit komut dene" in p for _, p in lp.asked)


def test_known_solution_skips_reflect_and_is_used(monkeypatch):
    lp, calls = _fail_loop(monkeypatch, ["```bash\nfoo\n```", "```bash\nbar\n```", ""], known="pkg install x")
    lp.run("x")
    assert calls == []
    assert any("BILINEN COZUM (gecmisten): pkg install x" in p for _, p in lp.asked)


def test_silent_failure_blocks_blind_done(monkeypatch):
    lp = make_loop(monkeypatch, "TASK", ["```bash\nls\n```", ""])
    monkeypatch.setattr(executor, "run", lambda cmd, timeout=None: NS(
        output="Traceback (most recent call last):\nValueError: x", ok=True, backups=[],
        skipped=None, exit_code=0, new_files=[], truncated=lambda n: "o"))
    lp.run("x")
    assert any("hata izi var" in p for _, p in lp.asked)
    assert not any("SADECE `DONE` yaz" in p for _, p in lp.asked)


def test_closing_critique_limit_is_two():
    assert L._CLOSING_CRITIQUE_ITERS == 2
