"""12 ajan tanımı. Faz 1: hepsi 'stub' (kimlik+izin var, zekâ Faz 2'de)."""
AGENTS = {
 "ceo": ("Ana yönetici, görev dağıtıcı", {"orchestrate", "report"}),
 "developer": ("Yazılım geliştirme", {"code.read", "code.propose"}),
 "self_improvement": ("Sistemi geliştirme önerileri", {"code.read", "code.propose", "metrics.read"}),
 "cybersecurity": ("Güvenlik analizi", {"scan.authorized", "report"}),
 "soc": ("Sürekli tehdit izleme", {"logs.read", "alert"}),
 "threat_intel": ("Tehdit istihbaratı", {"feeds.read", "report"}),
 "vulnerability": ("Zafiyet analizi", {"scan.authorized", "report"}),
 "malware": ("İzole ortamda dosya analizi", {"sandbox.analyze", "report"}),
 "devsecops": ("Güvenli dağıtım", {"ci.read", "deploy"}),
 "qa": ("Test ve kalite", {"code.read", "test.run"}),
 "research": ("Araştırma", {"feeds.read", "report"}),
 "memory": ("Bilgi/deneyim yönetimi", {"memory.read", "memory.write"}),
}
def all_agents():
    return [{"id": k, "role": v[0], "capabilities": sorted(v[1]), "status": "stub"} for k, v in AGENTS.items()]
def caps(agent_id): return AGENTS[agent_id][1]
