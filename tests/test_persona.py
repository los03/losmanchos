"""agent.persona testleri — kimlik yükle/kaydet, prompt bloğu, public güvenliği."""
import importlib

persona = importlib.import_module("agent.persona")


def test_default_tam_ad():
    assert persona.tam_ad() == (persona.DEFAULT["ad"] + " " + persona.DEFAULT["soyad"])


def test_prompt_block_karakteri_icerir():
    b = persona.prompt_block()
    assert persona.DEFAULT["ad"] in b
    assert "KİMLİK" in b
    # yapay-zekâ kalıbını bırakma talimatı olmalı
    assert "yapay zekâ" in b.lower() or "gibi konuş" in b


def test_save_load_round_trip(tmp_path):
    persona.save({"ad": "Ela", "lakap": "Elo"}, base=tmp_path)
    p = persona.load(base=tmp_path)
    assert p["ad"] == "Ela"
    assert p["lakap"] == "Elo"
    # dokunulmayan alan varsayılanda kalır
    assert p["soyad"] == persona.DEFAULT["soyad"]


def test_save_sadece_bilinen_alan(tmp_path):
    persona.save({"ad": "Can", "gizli": "x", "yetki": "admin"}, base=tmp_path)
    p = persona.load(base=tmp_path)
    assert p["ad"] == "Can"
    assert "gizli" not in p and "yetki" not in p


def test_save_bos_deger_yok_sayilir(tmp_path):
    persona.save({"ad": "   "}, base=tmp_path)
    p = persona.load(base=tmp_path)
    assert p["ad"] == persona.DEFAULT["ad"]


def test_save_dosyasi_sadece_farki_tutar(tmp_path):
    import json
    persona.save({"ad": "Nur"}, base=tmp_path)
    raw = json.loads((tmp_path / "state" / "persona.json").read_text(encoding="utf-8"))
    assert raw == {"ad": "Nur"}  # yalnız değişen alan


def test_public_tum_alanlar_ve_sir_yok(tmp_path):
    pub = persona.public(base=tmp_path)
    assert set(pub.keys()) == set(persona.DEFAULT.keys())
    # persona'da sır olmamalı (parola/token alanı yok)
    assert not any(k in pub for k in ("parola", "password", "token", "hash"))


def test_bozuk_dosya_varsayilana_duser(tmp_path):
    f = tmp_path / "state" / "persona.json"
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text("{bozuk json", encoding="utf-8")
    p = persona.load(base=tmp_path)
    assert p["ad"] == persona.DEFAULT["ad"]
