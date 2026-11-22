"""Yatay gen orkestratörü: lisans→aday→karantina→terfi, uçtan uca (sahte LLM)."""
import pytest
from pathlib import Path


def _permissive_repo(d: Path):
    d.mkdir(parents=True, exist_ok=True)
    (d / "LICENSE").write_text("MIT License\n\nPermission is hereby granted, free of charge...\n")
    (d / "util.py").write_text("def ters_cevir(s):\n    \"\"\"metni ters çevir.\"\"\"\n    r = s[::-1]\n    return r\n")
    return d


def test_lisans_izinsizse_reddeder(tmp_path):
    from agent import feature_transplant as FT
    repo = tmp_path / "repo"; repo.mkdir()
    (repo / "LICENSE").write_text("GNU GENERAL PUBLIC LICENSE Version 3\n")
    (repo / "util.py").write_text("def f(x):\n    return x\n")
    res = FT.transplant_from_repo(repo, lambda p: "", tmp_path / "base", log=lambda s: None)
    assert res["ok"] is False and "lisans" in res["reason"].lower()


def test_ucdan_uca_edinme(tmp_path):
    from agent import feature_transplant as FT
    repo = _permissive_repo(tmp_path / "repo")
    base = tmp_path / "base"; (base / "agent").mkdir(parents=True); (base / "tests").mkdir()
    # sahte LLM: adaya ANLAMLI test yazar (gerçek assert)
    def fake_llm(prompt):
        return ("```python\nimport mod\n\n"
                "def test_ters_normal():\n    assert mod.ters_cevir(\"abc\") == \"cba\"\n\n"
                "def test_ters_bos():\n    assert mod.ters_cevir(\"\") == \"\"\n```")
    res = FT.transplant_from_repo(repo, fake_llm, base, repo_url="x", log=lambda s: None)
    assert res["ok"] is True and res["module"].startswith("agent.ext_")
    # terfi edilen dosya gerçekten yazıldı mı
    assert list((base / "agent").glob("ext_*.py"))
