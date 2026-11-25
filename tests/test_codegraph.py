"""agent/codegraph: düğüm/kenar çıkarımı, artımlı güncelleme, etki analizi."""
import json
from pathlib import Path

from agent import codegraph as cg


def _mk(root: Path):
    (root / "agent").mkdir()
    (root / "tests").mkdir()
    (root / "agent" / "__init__.py").write_text("")
    (root / "agent" / "a.py").write_text('"""A modülü."""\nfrom agent import b\n\nclass K:\n    def m(self): pass\n')
    (root / "agent" / "b.py").write_text('"""B modülü."""\nimport config\n\ndef f(): pass\n')
    (root / "config.py").write_text('"""cfg"""\njudge_files = ["agent/b.py"]\n')
    (root / "tests" / "test_a.py").write_text("from agent.a import K\n")


def test_nodes_edges_and_judge(tmp_path):
    _mk(tmp_path)
    n = cg.update(tmp_path)["nodes"]
    assert n["agent/a.py"]["summary"] == "A modülü."
    assert "agent/b.py" in n["agent/a.py"]["imports"]
    assert "agent/a.py" in n["agent/b.py"]["imported_by"]
    assert n["agent/b.py"]["judge"] is True and n["agent/a.py"]["judge"] is False
    assert n["tests/test_a.py"]["kind"] == "test"
    assert [s["name"] for s in n["agent/a.py"]["symbols"]] == ["K"]


def test_incremental_only_changed(tmp_path):
    _mk(tmp_path)
    cg.update(tmp_path)
    assert cg.update(tmp_path)["changed"] == []
    (tmp_path / "agent" / "b.py").write_text('"""B yeni."""\ndef g(): pass\n')
    r = cg.update(tmp_path)
    assert r["changed"] == ["agent/b.py"]
    assert r["nodes"]["agent/b.py"]["summary"] == "B yeni."


def test_removed_and_new_file(tmp_path):
    _mk(tmp_path)
    cg.update(tmp_path)
    (tmp_path / "agent" / "b.py").unlink()
    r = cg.update(tmp_path)
    assert "agent/b.py" in r["removed"]
    assert "agent/b.py" not in r["nodes"]["agent/a.py"]["imports"]


def test_impact_lists_transitive_and_tests(tmp_path):
    _mk(tmp_path)
    n = cg.update(tmp_path)["nodes"]
    r = cg.impact(n, "agent/b.py")
    assert r["affected_src"] == ["agent/a.py"]
    assert r["tests"] == ["tests/test_a.py"]


def test_syntax_error_does_not_crash(tmp_path):
    _mk(tmp_path)
    (tmp_path / "agent" / "bad.py").write_text("def (:\n")
    n = cg.update(tmp_path)["nodes"]
    assert n["agent/bad.py"]["error"].startswith("syntax")


def test_codemap_renders_and_marks_judge(tmp_path):
    _mk(tmp_path)
    md = cg.render_codemap(cg.update(tmp_path)["nodes"])
    assert "b.py🔒" in md and "a.py" in md
    assert "test_a.py" not in md  # testler haritayı şişirmez


def test_real_repo_graph_has_core_nodes():
    n = cg.update(cg.ROOT)["nodes"]
    assert "agent/loop.py" in n and "agent/method.py" in n
    assert "agent/loop.py" in n["agent/method.py"]["imported_by"] or n["agent/loop.py"]["imports"]


def test_orphans_ignore_dynamic_entry_and_tests(tmp_path):
    _mk(tmp_path)
    (tmp_path / "tools").mkdir()
    (tmp_path / "tools" / "autoloaded.py").write_text('"""registry yükler"""\ndef f():\n    """x"""\n')
    (tmp_path / "dead.py").write_text('"""kimse kullanmıyor"""\n')
    (tmp_path / "cli.py").write_text('if __name__ == "__main__":\n    pass\n')
    n = cg.update(tmp_path)["nodes"]
    assert n["tools/autoloaded.py"]["dynamic"] is True
    assert cg.orphans(n) == ["dead.py"]
