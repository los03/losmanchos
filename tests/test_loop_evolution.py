"""loop_evolution birim testleri: organizma evrim döngüsünün güvenli parçaları.

Tam döngü (LLM mutasyon + full_test + git) ağır; burada deterministik parçalar:
güvenli-hedef seçimi (_lean_candidates), git head/reset, los-good'a dönüş,
_evolve_once_lean erken-ret dalları (NONE / blok yok / çok kısa / syntax / yok)."""
import subprocess
import pytest
from agent.loop import AgentLoop


class FakeClient:
    def __init__(self, reply=""):
        self.reply = reply
        self.session_id = "fake"
    def create_session(self): return "fake"
    def get_last_message_id(self): return 0
    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        yield self.reply


@pytest.fixture
def loop(tmp_path, monkeypatch):
    import config
    base = tmp_path / "base"; base.mkdir()
    monkeypatch.setattr(config.CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(config.CONFIG, "work_dir", tmp_path / "work")
    monkeypatch.setattr(config.CONFIG, "base_dir", base)
    (tmp_path / "state").mkdir(); (tmp_path / "work").mkdir()
    monkeypatch.setattr(config.CONFIG, "prompt_refine", False)
    lp = AgentLoop(FakeClient())
    lp.compactor.threshold = 9999
    return lp


# ─── _lean_candidates: testli, hakem-olmayan hedefler ───

def test_lean_candidates(loop, monkeypatch, tmp_path):
    import config
    base = config.CONFIG.base_dir
    (base / "agent").mkdir()
    (base / "tests").mkdir()
    for n in ("iyi.py", "guard.py", "__init__.py", "testsiz.py"):
        (base / "agent" / n).write_text("x = 1\n", encoding="utf-8")
    (base / "tests" / "test_iyi.py").write_text("def test(): pass\n", encoding="utf-8")
    (base / "tests" / "test_guard.py").write_text("def test(): pass\n", encoding="utf-8")
    monkeypatch.setattr(config.CONFIG, "judge_files", ("agent/guard.py",))
    cands = loop._lean_candidates()
    assert "agent/iyi.py" in cands         # testli + hakem değil
    assert "agent/guard.py" not in cands   # hakem
    assert "agent/__init__.py" not in cands
    assert "agent/testsiz.py" not in cands # testi yok


# ─── git head / reset ───

@pytest.fixture
def gitbase(loop):
    import config
    base = config.CONFIG.base_dir
    def g(*a): subprocess.run(["git", *a], cwd=base, check=True, capture_output=True, text=True)
    try:
        g("init", "-q"); g("config", "user.email", "t@t"); g("config", "user.name", "t")
        (base / "f.txt").write_text("v1\n", encoding="utf-8")
        g("add", "-A"); g("commit", "-q", "-m", "ilk")
    except Exception:
        pytest.skip("git yok")
    return base


def test_git_head_ve_reset(loop, gitbase):
    head = loop._git_head()
    assert len(head) >= 7
    (gitbase / "f.txt").write_text("BOZULDU\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=gitbase, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "kötü"], cwd=gitbase, capture_output=True)
    loop._git_reset_hard(head)
    assert (gitbase / "f.txt").read_text(encoding="utf-8") == "v1\n"   # geri alındı


def test_git_head_bos_reset_noop(loop, gitbase):
    loop._git_reset_hard("")   # boş ref -> çökme yok, no-op
    assert (gitbase / "f.txt").read_text(encoding="utf-8") == "v1\n"


def test_revert_to_good_etiket_yok(loop, gitbase):
    assert "los-good" in loop.revert_to_good() and "yok" in loop.revert_to_good()


def test_revert_to_good_etiketli(loop, gitbase):
    subprocess.run(["git", "tag", "los-good"], cwd=gitbase, capture_output=True)
    (gitbase / "f.txt").write_text("sonra\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=gitbase, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "sonra"], cwd=gitbase, capture_output=True)
    out = loop.revert_to_good()
    assert "dönüldü" in out
    assert (gitbase / "f.txt").read_text(encoding="utf-8") == "v1\n"


# ─── _evolve_once_lean erken-ret dalları (full_test'e varmadan) ───

def _target(loop, content="# modül\n" + "x = 1\n" * 30):
    import config
    (config.CONFIG.base_dir / "agent").mkdir(exist_ok=True)
    p = config.CONFIG.base_dir / "agent" / "hedef.py"
    p.write_text(content, encoding="utf-8")
    return "agent/hedef.py", content


def test_evolve_lean_dosya_yok(loop):
    ok, msg = loop._evolve_once_lean("agent/olmayan.py")
    assert ok is False and "yok" in msg


def test_evolve_lean_none(loop):
    _target(loop)
    loop.client = FakeClient("NONE")
    ok, msg = loop._evolve_once_lean("agent/hedef.py")
    assert ok is False and "iyileştirme yok" in msg


def test_evolve_lean_blok_yok(loop):
    _target(loop)
    loop.client = FakeClient("düz metin, kod bloğu yok ama NONE da değil")
    ok, msg = loop._evolve_once_lean("agent/hedef.py")
    assert ok is False and "blok döndürmedi" in msg


def test_evolve_lean_cok_kisa(loop):
    rel, _ = _target(loop)
    loop.client = FakeClient("```python\nx = 1\n```")   # eskinin %60'ından kısa
    ok, msg = loop._evolve_once_lean(rel)
    assert ok is False and "kısal" in msg


def test_evolve_lean_syntax_hatasi(loop):
    rel, src = _target(loop)
    bozuk = "```python\n" + "# dolgu\n" * 30 + "def f(:\n  bozuk\n```"
    loop.client = FakeClient(bozuk)
    ok, msg = loop._evolve_once_lean(rel)
    assert ok is False and ("sözdizimi" in msg or "syntax" in msg.lower())
    # syntax kontrolü yazımdan ÖNCE -> dosya bozulmadı
    import config
    assert (config.CONFIG.base_dir / rel).read_text(encoding="utf-8") == src


# ─── NÖTR mutasyon geri alma (canlı koşu bug'ı) ───

def test_notr_mutasyon_geri_alinir(loop, gitbase, monkeypatch):
    """Test geçse bile fitness ARTMADIYSA mutasyon TUTULMAMALI (ağaç kirlenmesin).
    Canlı koşuda about.py nötr mutasyonla değişip diskte kalıyordu."""
    import config, agent.evolution_engine as EE
    # hedef dosya (commit'li)
    (gitbase / "agent").mkdir(exist_ok=True)
    tgt = gitbase / "agent" / "x.py"
    tgt.write_text("orijinal = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=gitbase, capture_output=True)
    subprocess.run(["git", "commit", "-q", "-m", "x ekle"], cwd=gitbase, capture_output=True)

    # fitness HEP aynı (iyileşme yok), test kırılmıyor
    monkeypatch.setattr(EE, "measure_fitness",
                        lambda base: {"score": 100, "tests_passed": 10, "tests_failed": 0})
    monkeypatch.setattr(loop, "_lean_candidates", lambda: ["agent/x.py"])
    # mutasyonu simüle et: dosyayı değiştir, "başarılı" (test geçti) de
    def _fake_lean(target_rel):
        (gitbase / target_rel).write_text("MUTASYON = 999\n", encoding="utf-8")
        return True, f"{target_rel} iyileştirildi"
    monkeypatch.setattr(loop, "_evolve_once_lean", _fake_lean)

    loop.evolve_generations(n=1, lean=True, time_budget_sec=60)
    # iyileşme olmadığı için NÖTR mutasyon geri alındı -> dosya orijinal
    assert tgt.read_text(encoding="utf-8") == "orijinal = 1\n"
    # çalışma ağacı temiz (commit'siz değişiklik yok)
    st = subprocess.run(["git", "status", "--short"], cwd=gitbase, capture_output=True, text=True).stdout
    assert "x.py" not in st


# ─── Bulgu 2: _evolve_add_test (fitness-ölçülebilir evrim: anlamlı test ekle) ───

def _mk_module(base):
    (base / "agent").mkdir(exist_ok=True)
    (base / "tests").mkdir(exist_ok=True)
    (base / "agent" / "x.py").write_text("def f():\n    return 1\n", encoding="utf-8")


def test_add_test_basari(loop, monkeypatch):
    import config, subprocess
    base = config.CONFIG.base_dir
    _mk_module(base)
    loop.client = FakeClient("```python\nfrom agent.x import f\ndef test_f():\n    assert f() == 1\n```")
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 0, "stdout": "", "stderr": ""})())
    ch, note = loop._evolve_add_test("agent/x.py")
    assert ch is True
    assert (base / "tests" / "test_x_evo.py").exists()


def test_add_test_anlamsiz_reddedilir(loop):
    import config
    _mk_module(config.CONFIG.base_dir)
    loop.client = FakeClient("```python\nimport agent.x\ndef test_x():\n    assert True\n```")
    ch, note = loop._evolve_add_test("agent/x.py")
    assert ch is False and "anlamsız" in note
    assert not (config.CONFIG.base_dir / "tests" / "test_x_evo.py").exists()


def test_add_test_gecmezse_silinir(loop, monkeypatch):
    import config, subprocess
    base = config.CONFIG.base_dir
    _mk_module(base)
    loop.client = FakeClient("```python\nfrom agent.x import f\ndef test_f():\n    assert f() == 999\n```")
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 1, "stdout": "FAILED", "stderr": ""})())
    ch, note = loop._evolve_add_test("agent/x.py")
    assert ch is False and "geçmedi" in note
    assert not (base / "tests" / "test_x_evo.py").exists()   # geçmeyen test silindi


def test_add_test_blok_yok(loop):
    import config
    _mk_module(config.CONFIG.base_dir)
    loop.client = FakeClient("düz metin, kod bloğu yok")
    assert loop._evolve_add_test("agent/x.py")[0] is False


def test_add_test_zaten_varsa_atlar(loop):
    import config
    base = config.CONFIG.base_dir
    _mk_module(base)
    (base / "tests" / "test_x_evo.py").write_text("def test_eski(): assert 1\n", encoding="utf-8")
    ch, note = loop._evolve_add_test("agent/x.py")
    assert ch is False and "zaten var" in note


def test_clean_evo_file(loop, monkeypatch):
    import config
    base = config.CONFIG.base_dir
    (base / "tests").mkdir(exist_ok=True)
    f = base / "tests" / "test_x_evo.py"
    f.write_text("x=1\n", encoding="utf-8")
    loop._last_evo_file = str(f)
    loop._clean_evo_file()
    assert not f.exists() and loop._last_evo_file is None


# ─── pytest yoksa evrim net dursun (CI'da yakalanan bug) ───

def test_measure_fitness_pytest_yok_isaretler(monkeypatch):
    import agent.evolution_engine as EE, subprocess
    monkeypatch.setattr(subprocess, "run",
                        lambda *a, **k: type("R", (), {"returncode": 1, "stdout": "",
                        "stderr": "No module named pytest"})())
    r = EE.measure_fitness()
    assert r["pytest_ok"] is False and r["tests_passed"] == 0


def test_evrim_pytest_yoksa_durur(loop, monkeypatch):
    import agent.evolution_engine as EE
    monkeypatch.setattr(EE, "measure_fitness",
                        lambda base=None: {"score": 0, "tests_passed": 0, "tests_failed": 0,
                                           "skills": 0, "modules": 1, "trivial_tests": 0,
                                           "effective_tests": 0, "covered_modules": 0,
                                           "pytest_ok": False})
    out = loop.evolve_generations(n=1, time_budget_sec=30)
    assert "pytest" in out.lower() and ("yapılamadı" in out or "yapilamadi" in out.lower())


# ─── on_success/on_error eksikliği + iyileşme dalı crash'i (CI'da yakalandı) ───

def test_agentloop_on_success_error_var(loop):
    assert callable(getattr(loop, "on_success", None))
    assert callable(getattr(loop, "on_error", None))
    loop.on_success("x"); loop.on_error("y")   # çökmemeli


def test_evrim_iyilesme_dali_crashlemez(loop, monkeypatch):
    import agent.evolution_engine as EE
    vals = [
        {"score": 100, "tests_passed": 10, "tests_failed": 0, "pytest_ok": True},  # start
        {"score": 100, "tests_passed": 10, "tests_failed": 0, "pytest_ok": True},  # base
        {"score": 110, "tests_passed": 11, "tests_failed": 0, "pytest_ok": True},  # after (iyileşti)
        {"score": 110, "tests_passed": 11, "tests_failed": 0, "pytest_ok": True},  # final
    ]
    st = {"i": 0}
    def fake_mf(base=None):
        v = vals[min(st["i"], len(vals) - 1)]; st["i"] += 1; return v
    monkeypatch.setattr(EE, "measure_fitness", fake_mf)
    monkeypatch.setattr(EE, "accept_generation", lambda f, note="": {"generation": 1, "version": "0.1.1"})
    monkeypatch.setattr(EE, "summary", lambda: "")
    monkeypatch.setattr(loop, "_lean_candidates", lambda: ["agent/x.py"])
    monkeypatch.setattr(loop, "_evolve_add_test", lambda rel: (True, "test eklendi"))
    out = loop.evolve_generations(n=1, time_budget_sec=30)  # AttributeError VERMEMELİ
    assert "100" in out and "110" in out        # fitness 100 → 110 raporlandı


# ─── yatay gen (feature_transplant) evrim bağlantısı ───

def test_hgt_kuyruk_yoksa_noop(loop):
    r = loop._horizontal_gene_once()
    assert r["ok"] is False and "kuyruk" in r["reason"]


def test_hgt_yerel_repo_basarili(loop, tmp_path, monkeypatch):
    import config
    from agent import evolution_engine as EE

    repo = tmp_path / "src_repo"
    repo.mkdir()
    (repo / "LICENSE").write_text("MIT License\n\nPermission is hereby granted, free of charge...\n")
    (repo / "util.py").write_text(
        'def ters_cevir(s):\n    """metni ters çevir."""\n    return s[::-1]\n')
    base = config.CONFIG.base_dir
    (base / "agent").mkdir(exist_ok=True)
    (base / "tests").mkdir(exist_ok=True)
    q = config.CONFIG.state_dir / "hgt_queue.txt"
    q.write_text(str(repo) + "\n", encoding="utf-8")

    def fake_llm(prompt):
        return ("```python\nimport mod\n\n"
                "def test_ters_normal():\n    assert mod.ters_cevir('ab') == 'ba'\n\n"
                "def test_ters_bos():\n    assert mod.ters_cevir('') == ''\n```")

    loop.client = FakeClient()
    # complete çağrılmayacak — transplant llm enjekte; yine de client.complete yedek
    monkeypatch.setattr(loop, "client", type("C", (), {
        "complete": lambda self, p, **k: iter([fake_llm(p)]),
    })())
    # transplant_from_repo kendi llm'ini kullanır; _llm self.client.complete
    # Fake yield tek parça yeterli
    monkeypatch.setattr(EE, "measure_fitness", lambda base=None: {
        "score": 50, "tests_passed": 5, "tests_failed": 0, "pytest_ok": True})
    monkeypatch.setattr(EE, "accept_generation", lambda f, note="": {
        "generation": 2, "version": "0.2.0", "fitness": 50})

    r = loop._horizontal_gene_once()
    assert r.get("ok") is True, r
    assert list((base / "agent").glob("ext_*.py"))
    # kuyruk tüketildi
    assert q.read_text(encoding="utf-8").strip() == ""


def test_hgt_stall_sirasinda_cagrilir(loop, monkeypatch):
    """stall>=1 iken evolve_generations _horizontal_gene_once çağırır."""
    from agent import evolution_engine as EE
    calls = {"hgt": 0}
    monkeypatch.setattr(loop, "_horizontal_gene_once", lambda: (calls.__setitem__("hgt", calls["hgt"] + 1) or {"ok": False, "reason": "yok"}))
    vals = [
        {"score": 10, "tests_passed": 1, "tests_failed": 0, "pytest_ok": True},  # start
        {"score": 10, "tests_passed": 1, "tests_failed": 0, "pytest_ok": True},  # base gen1
        {"score": 10, "tests_passed": 1, "tests_failed": 0, "pytest_ok": True},  # after gen1 (no improve)
        {"score": 10, "tests_passed": 1, "tests_failed": 0, "pytest_ok": True},  # base gen2
        {"score": 10, "tests_passed": 1, "tests_failed": 0, "pytest_ok": True},  # after gen2
        {"score": 10, "tests_passed": 1, "tests_failed": 0, "pytest_ok": True},  # final
    ]
    st = {"i": 0}
    def fake_mf(base=None):
        v = vals[min(st["i"], len(vals) - 1)]; st["i"] += 1; return v
    monkeypatch.setattr(EE, "measure_fitness", fake_mf)
    monkeypatch.setattr(EE, "summary", lambda: "")
    monkeypatch.setattr(loop, "_lean_candidates", lambda: ["agent/x.py"])
    monkeypatch.setattr(loop, "_evolve_add_test", lambda rel: (False, "yok"))
    monkeypatch.setattr(loop, "_evolve_once_lean", lambda rel: (False, "yok"))
    monkeypatch.setattr(loop, "_git_head", lambda: "")
    loop.evolve_generations(n=2, stall_stop=2, time_budget_sec=60)
    assert calls["hgt"] >= 1


# ─── _evo_done: wants_change tespiti (gercek canli hata, 2026-11-26) ───
# Canli EVREN testinde "kendini gelistir: ... en onemli tek bir iyilestirmeyi
# sec ve uygula" komutu hic <self_edit> yazilmadan 1. turda DONE kabul edildi,
# cunku "uygula" change_words listesinde yoktu. Bu test o regresyonu sabitler.

def test_evo_done_uygula_kelimesi_degisiklik_zorlar(loop):
    """'...sec ve uygula' gibi acik eylem istekleri, self_edit yapilmadan DONE'u reddetmeli."""
    msg = "kendini gelistir: kod tabanini incele, en onemli tek bir iyilestirmeyi sec ve uygula"
    res = loop._evo_done("Analiz tamamlandi.", msg, step=1, evo_max=23, read_count={}, history=[])
    assert res is None  # None -> zorla devam ettirir, DONE'u kabul etmez


def test_evo_done_analiz_sorusu_hemen_bitebilir(loop):
    """Saf analiz/oneri sorulari (degisiklik fiili yok) ilk turda DONE kabul edilebilmeli."""
    msg = "kodlarini incele, ne iyilestirebilirim?"
    res = loop._evo_done("Su 3 noktayi iyilestirebilirsin: ...", msg, step=1, evo_max=23, read_count={}, history=[])
    assert res is not None  # analiz-only -> ilk turda bitebilir


def test_evo_done_yap_ve_olustur_da_degisiklik_sayilir(loop):
    """'yap' ve 'olustur' da acik eylem fiilleri; self_edit yapilmadan DONE reddedilmeli."""
    for msg in (
        "agent/foo.py icin bir yardimci fonksiyon olustur",
        "su iyilestirmeyi yap",
    ):
        res = loop._evo_done("Tamamdir.", msg, step=1, evo_max=23, read_count={}, history=[])
        assert res is None, msg
