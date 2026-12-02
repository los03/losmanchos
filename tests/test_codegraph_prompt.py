"""codegraph.prompt_context / impact_text — ajan prompt API."""
from agent import codegraph as cg


def test_prompt_context_mentions_graph():
    text = cg.prompt_context("distill", budget_chars=2000)
    assert "KOD GRAFI" in text
    assert "distill" in text.lower() or "tools/" in text


def test_impact_text_loop():
    text = cg.impact_text("agent/loop.py")
    assert "GRAF ETKİ" in text
    assert "agent/loop.py" in text
    assert "test" in text.lower() or "kullanan" in text


def test_find_nodes():
    nodes = cg.load_nodes()
    hits = cg.find_nodes(nodes, "codegraph", limit=5)
    assert any("codegraph" in h for h in hits)
