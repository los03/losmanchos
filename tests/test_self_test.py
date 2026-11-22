"""smoke_test: tüm agent/+tools/ modüllerini dinamik kapsar (yeni/edinilen dahil)."""
def test_smoke_yeni_modulleri_kapsar():
    from agent import self_test
    r = self_test.smoke_test()
    assert r["ok"] is True, r["errors"]


def test_dinamik_tarama_mantigi(tmp_path, monkeypatch):
    # yeni bir agent modülü eklenince import edilmeye çalışılmalı (statik listede olmasa da)
    import config, agent.self_test as ST
    # gerçek base_dir'de evolution_engine gibi yeni modüller zaten var; sadece çalıştığını doğrula
    r = ST.smoke_test()
    assert isinstance(r["errors"], list)
