"""agent/loop.py bölünmesi: AgentLoop tüm metotlarına sahip, geri uyumlu isimler duruyor,
preflight parçaları da okuyor (yoksa açılışta gereksiz otomatik upgrade tetiklenir)."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PARTS = ["loop.py", "loop_prompts.py", "loop_bugbounty.py", "loop_evolution.py", "loop_evolution_types.py", "loop_evolution_genetics.py", "loop_evolution_dialog.py", "loop_ui.py", "loop_legacy.py"]


def test_agentloop_metotlari_tam():
    from agent.loop import AgentLoop, SYSTEM_BASE, TaskState, _final_clean  # noqa: F401
    for m in ("run", "_ask", "_ask_with_retry", "_initial_prompt", "_continue_prompt",
              "_run_bugbounty_shortcut", "_self_critique", "_iterative_improve",
              "_run_with_method", "_handle_ui_command", "_run_evolution", "_green"):
        assert callable(getattr(AgentLoop, m)), m


def test_metot_adi_tekrari_yok():
    seen = {}
    for p in PARTS:
        for n in ast.walk(ast.parse((ROOT / "agent" / p).read_text(encoding="utf-8"))):
            if isinstance(n, ast.ClassDef):
                for m in n.body:
                    if isinstance(m, ast.FunctionDef):
                        assert m.name not in seen, f"{m.name}: {seen.get(m.name)} ve {p}"
                        seen[m.name] = p


def test_preflight_parcalari_okur():
    from agent.preflight import check_loop
    out, _ = check_loop()
    assert out == [], [s.__dict__ for s in out]


def test_legacy_setup_cikarildi():
    """_legacy_task_loop kurulum fazı _legacy_setup'a çıkarıldı;
    seam = (state, project, _task_target). Davranış birebir, sadece ayrıştırma."""
    import inspect
    from agent.loop import AgentLoop
    assert callable(getattr(AgentLoop, "_legacy_setup", None))
    body = inspect.getsource(AgentLoop._legacy_task_loop)
    helper = inspect.getsource(AgentLoop._legacy_setup)
    # _legacy_task_loop artık yardımcıyı çağırıyor
    assert "self._legacy_setup(user_message, report)" in body
    # yardımcı 3'lü seam döndürüyor
    assert "return state, project, _task_target" in helper
    # kurulum gövdesi tek yerde (ana döngüde tekrar yok)
    assert "state = TaskState(request=user_message)" not in body
    assert "state = TaskState(request=user_message)" in helper
