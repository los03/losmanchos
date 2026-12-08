"""Orchestrator'a ajanları işleyici olarak bağlar. Her görev yeni ajan örneği alır (bütçe görev başına)."""
from .agents.impl import CEOAgent, QAAgent, DeveloperAgent
from .agents.faz10 import IDSAgent, VulnAgent, ResearchAgent, MalwareStaticAgent
from .agents.faz9 import IngestAgent, ForwardAgent, NetMonAgent, TriageAgent
from .agents.faz34 import MemoryAgent, SOCAgent, ThreatIntelAgent, ReportAgent
def wire(orch, llm, audit, cwd="."):
    factories = {"plan": lambda: CEOAgent(llm, audit, orch), "test": lambda: QAAgent(llm, audit, cwd), "propose": lambda: DeveloperAgent(llm, audit),
                 "remember": lambda: MemoryAgent(llm, audit, orch.db), "recall": lambda: MemoryAgent(llm, audit, orch.db),
                 "analyze_logs": lambda: SOCAgent(llm, audit, orch.db), "ioc_load": lambda: ThreatIntelAgent(llm, audit, orch.db),
                 "ingest_ids": lambda: IDSAgent(llm, audit, orch.db), "dep_audit": lambda: VulnAgent(llm, audit, orch.db),
                 "research_note": lambda: ResearchAgent(llm, audit, orch.db), "static_analyze": lambda: MalwareStaticAgent(llm, audit, orch.db),
                 "ingest_files": lambda: IngestAgent(llm, audit, orch.db), "forward_findings": lambda: ForwardAgent(llm, audit, orch.db),
                 "netmon": lambda: NetMonAgent(llm, audit, orch.db), "triage": lambda: TriageAgent(llm, audit, orch.db),
                 "health_check": lambda: ReportAgent(llm, audit, orch.db, orch.audit_log), "daily_report": lambda: ReportAgent(llm, audit, orch.db, orch.audit_log)}
    for kind, f in factories.items():
        orch.handlers[kind] = lambda t, f=f: f().run(t)
    return orch
