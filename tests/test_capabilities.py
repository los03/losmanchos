"""Yetenekler (skill/kod grafı/gözlem/strateji) programa gerçekten bağlı mı? Canlı öz-denetim."""
from agent import capabilities, context_pack, skillbook


def test_selfcheck_hepsi_yesil():
    rows = capabilities.selfcheck()
    kirmizi = [(n, d) for n, ok, d in rows if not ok]
    assert not kirmizi, kirmizi


def test_awareness_kisa_ve_skill_listeler():
    a = capabilities.awareness()
    assert len(a) <= 520 and "YETENEKLERİM" in a
    for m in skillbook._skills()[:3]:
        assert m["name"] in a or "…" in a


def test_baglam_paketi_yetenek_ve_skill_tasir():
    context_pack.reset_stats()
    txt = context_pack.for_task("dosyaları arar mısın", budget_chars=4000)
    assert "YETENEKLERİM" in txt and "AKTİF SKILL: dosya-ara" in txt
    assert not any(context_pack.stats().values())


def test_gorev_yankisi_baglama_girmez():
    from agent.obsstore import ObsStore
    import tempfile, os
    with tempfile.TemporaryDirectory() as td:
        st = ObsStore(os.path.join(td, "o.db"))
        st.record("task_begin", "eşsizkelime görevi yankı")
        st.record("task_end", "OK eşsizkelime görevi tamam")
        import agent.obsstore as O
        old, O._STORE = O._STORE, st
        try:
            txt = context_pack.for_task("eşsizkelime görevi", budget_chars=4000)
        finally:
            O._STORE = old
    assert "OK eşsizkelime" in txt and "yankı" not in txt


def test_strateji_turkce_ekli_gorevde_bulunur(tmp_path, monkeypatch):
    import config
    from agent import strategy_memory as SM
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path)
    sm = SM.StrategyMemory()
    sm.record("masaüstündeki büyük dosyaları listele", ["ls"], ["find ~ -size +50M"], success=True)
    # çekimli/ekli ifade: 'dosyaları'/'dosyalar', 'büyük', 'listeler'
    assert sm.find_similar("büyük dosyalar nelerdir listeler misin")
    assert not sm.find_similar("hava durumu nasıl")
