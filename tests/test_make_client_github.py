"""LOS_PROVIDER=github → GitHub Models (OpenAI-uyumlu) GH token ile; token yoksa DeepSeek'e düşer.
Temel fabrika (_make_client_base) sınanır — make_client ayrıca FailoverClient ile sarar."""
import os
from unittest.mock import patch


def test_github_token_ile_openai_client_github_models():
    from agent.client import _make_client_base
    captured = {}

    class FakeOAI:
        def __init__(self):
            captured["base"] = os.environ.get("LOS_OPENAI_BASE_URL")
            captured["model"] = os.environ.get("LOS_OPENAI_MODEL")
            captured["key"] = os.environ.get("LOS_OPENAI_API_KEY")

    with patch("agent.livesync.token", return_value="ghp_fake"), \
         patch("agent.openai_client.OpenAIClient", FakeOAI):
        os.environ.pop("GITHUB_TOKEN", None)
        os.environ.pop("GH_TOKEN", None)
        c = _make_client_base("github")
    assert isinstance(c, FakeOAI)
    assert captured["base"] == "https://models.github.ai/inference"
    assert captured["model"] == "openai/gpt-4o-mini"
    assert captured["key"] == "ghp_fake"
    assert os.environ.get("LOS_OPENAI_API_KEY") in (None, "")   # env geri temizlendi


def test_github_token_yoksa_deepseek():
    from agent.client import _make_client_base, DeepSeekClient
    sentinel = object()
    with patch("agent.livesync.token", return_value=""), \
         patch("agent.client.DeepSeekClient", return_value=sentinel):
        os.environ.pop("GITHUB_TOKEN", None)
        os.environ.pop("GH_TOKEN", None)
        c = _make_client_base("github")
    assert c is sentinel
