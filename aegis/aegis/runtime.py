"""Orchestrator'a ajanları işleyici olarak bağlar. Her görev yeni ajan örneği alır (bütçe görev başına)."""
from .agents.impl import CEOAgent, QAAgent, DeveloperAgent
def wire(orch, llm, audit, cwd="."):
    factories = {"plan": lambda: CEOAgent(llm, audit, orch), "test": lambda: QAAgent(llm, audit, cwd), "propose": lambda: DeveloperAgent(llm, audit)}
    for kind, f in factories.items():
        orch.handlers[kind] = lambda t, f=f: f().run(t)
    return orch
