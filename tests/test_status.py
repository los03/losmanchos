"""Durum panosu: parçaları toplar, eksikte çökmez."""
import importlib


def test_build_status_calisir(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path)
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    (tmp_path / "state").mkdir()
    import agent.status as S
    importlib.reload(S)
    out = S.build_status()
    assert "LOS DURUM" in out and "Skill:" in out and "Hafıza:" in out


def test_status_bos_ortamda_coketmez(tmp_path, monkeypatch):
    import config
    monkeypatch.setattr(config.CONFIG, "base_dir", tmp_path / "yok")
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "yok2")
    import agent.status as S
    importlib.reload(S)
    out = S.build_status()   # hiçbir şey yokken bile çalışmalı
    assert "DURUM" in out
