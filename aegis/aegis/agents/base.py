"""Ajan tabanı: kimlik, yetki, LLM bütçesi (sonsuz döngü / sınırsız maliyet engeli), kayıt."""
from .. import policy
from . import registry
class BudgetExceeded(Exception): pass
class Agent:
    id = ""; max_llm_calls = 5
    def __init__(self, llm, audit):
        self.llm, self.audit, self.calls = llm, audit, 0
    @property
    def system(self): return f"Sen AEGIS {self.id} ajanısın. Rol: {registry.AGENTS[self.id][0]}. Yalnızca yetkili işleri yap."
    def ask(self, prompt):
        if self.calls >= self.max_llm_calls: raise BudgetExceeded(f"{self.id}: LLM çağrı bütçesi doldu")
        self.calls += 1
        self.audit.append(self.id, "llm.call", {"n": self.calls, "provider": self.llm.name})
        return self.llm.complete(self.system, prompt)
    def require(self, capability): policy.check_capability(registry.caps(self.id), capability)
    def run(self, task): raise NotImplementedError
