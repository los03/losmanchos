"""Faz 2 ajanları: CEO (planlar), QA (izinli komut), Developer (yalnız ÖNERİR, uygulamaz)."""
import json, shlex, subprocess
from .base import Agent
from .. import policy
class CEOAgent(Agent):
    id = "ceo"
    def __init__(self, llm, audit, orch): super().__init__(llm, audit); self.orch = orch
    def run(self, task):
        self.require("orchestrate")
        goal = json.loads(task["payload"]).get("goal", "")
        raw = self.ask(f"Hedefi alt görevlere böl. Yalnızca JSON liste: [{{'kind','agent_id','capability'}}]. Hedef: {goal}")
        try: plan = json.loads(raw.replace("'", '"'))
        except Exception: plan = []
        ids = []
        for st in plan[:5]:  # üst sınır
            try: ids.append(self.orch.submit(st["kind"], st["agent_id"], st["capability"], "ceo", {"goal": goal}))
            except (policy.PolicyError, KeyError) as e:  # CEO bile yetki aşamaz; atlanır ve kaydedilir
                self.audit.append("ceo", "plan.step_rejected", {"step": str(st), "why": str(e)})
        return {"submitted": ids, "planned": len(plan)}
ALLOWED_TEST_CMDS = {("python", "-m", "pytest", "-q")}  # izin listesi
class QAAgent(Agent):
    id = "qa"
    def __init__(self, llm, audit, cwd="."): super().__init__(llm, audit); self.cwd = cwd
    def run(self, task):
        self.require("test.run")
        cmd = tuple(shlex.split(json.loads(task["payload"]).get("cmd", "python -m pytest -q")))
        if cmd not in ALLOWED_TEST_CMDS: raise policy.PolicyError(f"komut izin listesinde değil: {cmd}")
        p = subprocess.run(cmd, cwd=self.cwd, capture_output=True, text=True, timeout=300)
        return {"returncode": p.returncode, "tail": p.stdout[-500:]}
class DeveloperAgent(Agent):
    id = "developer"
    def run(self, task):
        self.require("code.propose")
        pl = json.loads(task["payload"]); path = pl.get("path", "")
        if not policy.may_modify(path): raise policy.PolicyError(f"korumalı yol: {path}")
        return {"proposal": self.ask(f"{path} için değişiklik öner (diff): {pl.get('goal','')}"), "applied": False}
