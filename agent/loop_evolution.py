# -*- coding: utf-8 -*-
"""AgentLoop parcasi: Kendi kodunu gelistirme (evrim) dongusu.

agent/loop.py'den ayrildi (evrim yamalari tek dev dosyada cakismasin diye).
Icerik ayrica ikiye bolundu (agent/method.py -> method_types/exec/parse ile
AYNI ILKE): saf fonksiyonlar agent/loop_evolution_types.py'de, nesil/fitness
motoru agent/loop_evolution_genetics.py'de (GeneticsMixin), diyalog/self-edit
dongusu agent/loop_evolution_dialog.py'de (DialogMixin). Bu dosya sadece
ikisini birlestirir ve geri-uyum icin eski adlari (agent.loop_evolution.X)
re-export eder. Metotlar AgentLoop'a mixin olarak eklenir; self.* ayni nesnedir."""
from config import CONFIG  # noqa: F401 (geri uyum: agent.loop_evolution.CONFIG)
from agent import parser  # noqa: F401 (geri uyum: agent.loop_evolution.parser)
from agent.tools import parse_tool_call  # noqa: F401 (geri uyum; loop_evolution_dialog gec-baglanir)
from agent.loop_evolution_types import (  # noqa: F401 (geri uyum: agent.loop_evolution.X)
    wants_web_search, compute_evo_max, build_evo_prompt, _read_or_list, _WEB_TRIGGERS,
)
from agent.loop_evolution_genetics import GeneticsMixin
from agent.loop_evolution_dialog import DialogMixin


class EvolutionMixin(GeneticsMixin, DialogMixin):
    pass
