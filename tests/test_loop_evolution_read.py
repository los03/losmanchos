"""SELF_READ: dizin yolu çökmez, listelenir (Actions bulgusu: [Errno 21] Is a directory)."""
from agent import loop_evolution as LE


def test_dizin_okunursa_listelenir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg" / "a.py").write_text("x")
    (tmp_path / "pkg" / "sub").mkdir()
    out = LE._read_or_list("pkg", lambda p, max_lines=500: pytest_fail())
    assert "DİZİN" in out and "a.py" in out and "sub/" in out


def test_dosya_okunursa_reader_kullanilir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    (tmp_path / "f.py").write_text("print(1)")
    assert LE._read_or_list("f.py", lambda p, max_lines=500: f"OKUNDU {p} {max_lines}") == "OKUNDU f.py 500"


def pytest_fail():
    raise AssertionError("dizin için reader çağrılmamalı")
