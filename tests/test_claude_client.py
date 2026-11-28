"""Claude Code istemcisi: stream-json parse, hata yolları, DeepSeek uyumluluğu.
Sahte bir `claude` scripti ile ağsız test edilir (gerçek CLI gerekmez)."""
import os
import stat
import sys
import textwrap
import pytest

from agent.claude_client import ClaudeCodeClient, ClaudeCodeError, CMD_RULE
from agent.client import DeepSeekError, make_client


def _fake_claude(tmp_path, body: str):
    """stdin'i okuyup verilen gövdeyi (python) çalıştıran sahte `claude`."""
    p = tmp_path / "claude"
    p.write_text("#!/usr/bin/env python3\n" + textwrap.dedent(body))
    p.chmod(p.stat().st_mode | stat.S_IEXEC)
    return p


def _client_with(tmp_path, monkeypatch, body):
    _fake_claude(tmp_path, body)
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    import importlib, shutil
    assert shutil.which("claude") == str(tmp_path / "claude")
    return ClaudeCodeClient()


STREAM_OK = r'''
import sys, json
sys.stdin.read()
for t in ["Mer", "haba ", "dunya"]:
    print(json.dumps({"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":t}}}))
print(json.dumps({"type":"result","is_error":False,"result":"Merhaba dunya"}))
'''


def test_streaming_parcalari_birlesir(tmp_path, monkeypatch):
    c = _client_with(tmp_path, monkeypatch, STREAM_OK)
    out = "".join(c.complete("selam"))
    assert out == "Merhaba dunya"
    assert c.session_id == "claude-code" and c.create_session() == "claude-code"


def test_prompt_stdin_e_gider(tmp_path, monkeypatch):
    body = r'''
import sys, json
data = sys.stdin.read()
print(json.dumps({"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":data}}}))
'''
    c = _client_with(tmp_path, monkeypatch, body)
    assert "".join(c.complete("UZUN" * 5000)) == "UZUN" * 5000   # argv değil stdin


def test_hata_yukseltilir(tmp_path, monkeypatch):
    body = r'''
import sys, json
sys.stdin.read()
print(json.dumps({"type":"result","is_error":True,"result":"kota doldu"}))
'''
    c = _client_with(tmp_path, monkeypatch, body)
    with pytest.raises(DeepSeekError) as ei:    # ClaudeCodeError, DeepSeekError'dan türer
        list(c.complete("x"))
    assert "kota doldu" in str(ei.value)


def test_cikis_kodu_hatasi(tmp_path, monkeypatch):
    body = "import sys; sys.stdin.read(); sys.stderr.write('patladi'); sys.exit(3)"
    c = _client_with(tmp_path, monkeypatch, body)
    with pytest.raises(ClaudeCodeError) as ei:
        list(c.complete("x"))
    assert "3" in str(ei.value)


def test_command_modu_sistem_prompta_kural_ekler(tmp_path, monkeypatch):
    # claude argümanlarını dosyaya döken sahte script
    body = r'''
import sys, json, os
sys.stdin.read()
open(os.environ["ARGDUMP"], "w").write("\x00".join(sys.argv[1:]))
print(json.dumps({"type":"stream_event","event":{"type":"content_block_delta","delta":{"type":"text_delta","text":"ok"}}}))
'''
    dump = tmp_path / "args.txt"
    monkeypatch.setenv("ARGDUMP", str(dump))
    c = _client_with(tmp_path, monkeypatch, body)
    list(c.complete("disk doluluğu", task_type="command"))
    args = dump.read_text().split("\x00")
    assert '--tools' in args and args[args.index('--tools') + 1] == ""
    sys_idx = args.index("--append-system-prompt")
    assert "KOMUT URETICISISIN" in args[sys_idx + 1]


def test_claude_yoksa_hata(tmp_path, monkeypatch):
    monkeypatch.setenv("PATH", str(tmp_path))     # claude yok
    with pytest.raises(ClaudeCodeError):
        ClaudeCodeClient()


def test_make_client_secimi(tmp_path, monkeypatch):
    monkeypatch.setenv("LOS_FALLBACK_BRIDGE", "0")
    _fake_claude(tmp_path, "import sys; sys.stdin.read()")
    monkeypatch.setenv("PATH", str(tmp_path) + os.pathsep + os.environ["PATH"])
    assert type(make_client("claude")).__name__ == "ClaudeCodeClient"
    assert type(make_client("auto")).__name__ == "ClaudeCodeClient"
    # deepseek seçimi gerçek token gerektirir (sandbox'ta yok); fabrika yolunu
    # doğrulamak için claude'u PATH'ten çıkar -> auto deepseek'e düşmeli
    monkeypatch.setenv("PATH", "/nonexistent-only")
    import agent.client as C
    monkeypatch.setattr(C, "DeepSeekClient", lambda: "DS-STUB")
    assert make_client("auto") == "DS-STUB"
    assert make_client("deepseek") == "DS-STUB"
