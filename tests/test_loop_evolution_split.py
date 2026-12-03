"""agent/loop_evolution.py bölünmesi: method.py -> method_types/exec/parse ile AYNI
İLKE. EvolutionMixin = GeneticsMixin (nesil/fitness) + DialogMixin (self-edit diyalogu),
geri-uyum isimleri (CONFIG/parser/parse_tool_call/wants_web_search/...) duruyor."""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
EVO_PARTS = ["loop_evolution.py", "loop_evolution_types.py",
             "loop_evolution_genetics.py", "loop_evolution_dialog.py"]


def test_evolutionmixin_tum_metotlara_sahip():
    from agent.loop_evolution import EvolutionMixin
    for m in ("_git_head", "_lean_candidates", "_evolve_once_lean", "_evolve_add_test",
              "revert_to_good", "_horizontal_gene_once", "evolve_generations",
              "_evo_gather", "_evo_read_range", "_evo_self_read", "_evo_tool",
              "_evo_apply_edit", "_evo_verify_patch", "_evo_self_edit", "_evo_done",
              "_evo_dispatch", "_run_evolution"):
        assert callable(getattr(EvolutionMixin, m)), m


def test_geri_uyum_isimleri_duruyor():
    """agent.loop_evolution.X eskisi gibi erisilebilir olmali (loop.py / testler onu kullanir)."""
    from agent import loop_evolution as le
    for name in ("CONFIG", "parser", "parse_tool_call", "wants_web_search",
                 "compute_evo_max", "build_evo_prompt", "_read_or_list"):
        assert hasattr(le, name), name


def test_metot_adi_tekrari_yok():
    seen = {}
    for p in EVO_PARTS:
        for n in ast.walk(ast.parse((ROOT / "agent" / p).read_text(encoding="utf-8"))):
            if isinstance(n, ast.ClassDef):
                for m in n.body:
                    if isinstance(m, ast.FunctionDef):
                        assert m.name not in seen, f"{m.name}: {seen.get(m.name)} ve {p}"
                        seen[m.name] = p


def test_genetics_dialog_sinir_calisma_sinifina_karismiyor():
    """GeneticsMixin'in nesil kodu self_edit diyalog adimlarini, DialogMixin'in de
    nesil/fitness motorunu tasimadigini dogrula (sinir net kalsin)."""
    from agent.loop_evolution_genetics import GeneticsMixin
    from agent.loop_evolution_dialog import DialogMixin
    assert not hasattr(GeneticsMixin, "_run_evolution")
    assert not hasattr(DialogMixin, "evolve_generations")
