"""config.Config: /sdcard yazılamayan ortamda (CI) import/oluşturma çökmemeli."""
from pathlib import Path


def test_config_survives_unwritable_dirs(monkeypatch):
    import config

    def boom(self, *a, **k):
        raise PermissionError(13, "Permission denied", str(self))

    monkeypatch.setattr(Path, "mkdir", boom)
    config.Config()  # fırlatmamalı
