import pytest
from agent.analyzer import analyze, Analysis, format_analysis, extract_file_path


class FakeClient:
    """Deterministik yanıt dönen sahte LLM istemcisi."""
    def __init__(self, response):
        self.response = response
        self.calls = []

    def complete(self, prompt, task_type="chat"):
        self.calls.append((prompt, task_type))
        yield self.response


def test_analyze_filters_slow_commands_and_parses_json():
    # LLM'in döndüreceği ham yanıt: geçerli JSON + yavaş komut + __version__ print
    raw = """İşte analiz:
{
  "goal": "Hedef sunucuda web zafiyetlerini tespit et",
  "domain": "web_vuln",
  "quick_checks": [
    "curl -sI http://example.com",
    "find / -name secret",
    "nmap -p 80 example.com",
    "python3 -c 'import qrcode; print(qrcode.__version__)'"
  ],
  "strategy": "Önce pasif keşif, sonra aktif test.",
  "risks": ["rate limit", "IP ban"]
}"""
    client = FakeClient(raw)
    result = analyze(client, "example.com üzerinde zafiyet tara")

    # Gerçek davranış: JSON ayrıştırılmış olmalı
    assert isinstance(result, Analysis)
    assert result.goal == "Hedef sunucuda web zafiyetlerini tespit et"
    assert result.domain == "web_vuln"
    assert result.strategy == "Önce pasif keşif, sonra aktif test."
    assert result.risks == ["rate limit", "IP ban"]
    assert result.is_valid() is True

    # Yavaş komutlar (find /, nmap) elenmeli
    joined = " ".join(result.quick_checks)
    assert "find /" not in joined
    assert "nmap " not in joined

    # __version__ print'i temizlenmeli
    assert not any("__version__" in c for c in result.quick_checks)

    # En fazla 3 komut ve geçerli olanlar korunmalı
    assert len(result.quick_checks) <= 3
    assert any("curl" in c for c in result.quick_checks)

    # client en az bir kez çağrılmış olmalı (reasoner)
    assert any(t == "reasoner" for _, t in client.calls)
