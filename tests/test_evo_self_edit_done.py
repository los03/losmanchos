"""_run_evolution: Kind.SELF_EDIT ve Kind.DONE dallarının davranış kilidi.

Bu testler _run_evolution üzerinden sürülür (bölme öncesi/sonrası aynı sonuç)."""
import json
import subprocess
import types

import pytest

import agent.loop_evolution as le
from agent.parser import Kind
from agent.loop_evolution import EvolutionMixin


class _Ctx:
    def __init__(self):
        self.data = {}
        self.saved = 0

    def save(self):
        self.saved += 1


class _L(EvolutionMixin):
    def __init__(self, script):
        self.script = list(script)
        self.prompts = []
        self.infos = []
        self.successes = []
        self.context = _Ctx()

    def on_info(self, m, *a, **k):
        self.infos.append(str(m))

    def on_success(self, m, *a, **k):
        self.successes.append(str(m))

    def _evo_gather(self, user_message):
        return ("CTX", "MEM", "GIT", "GRAPH", "", "")

    def _ask(self, prompt, task_type="chat"):
        self.prompts.append(prompt)
        return f"RAW{len(self.prompts)}"


@pytest.fixture
def env(monkeypatch, tmp_path):
    import agent.self_model as sm
    import agent.self_tools as st
    import agent.test_runner as tr
    import agent.code_memory as cm
    import agent.acceptance as acc
    import agent.evolution_engine as ee

    e = types.SimpleNamespace(
        patches=[], tests=[], commits=[], mem=[], rollbacks=[], acc=[],
        test_result=(True, "ok"), commit_result=(True, "committed"),
        acc_result=(True, "rapor"), patch_exc=None, fit=None,
        script=None, accepted=[],
    )

    class _SM:
        def scan(self):
            return ["a.py"]

    monkeypatch.setattr(sm, "get_self_model", lambda: _SM())

    def _patch(p, o, n):
        if e.patch_exc:
            raise e.patch_exc
        e.patches.append((p, o, n))
    monkeypatch.setattr(st, "patch_file", _patch)

    def _full(target, base):
        e.tests.append(str(target))
        return e.test_result
    monkeypatch.setattr(tr, "full_test", _full)

    def _commit(target, base, msg):
        e.commits.append(msg)
        return e.commit_result
    monkeypatch.setattr(tr, "git_commit_file", _commit)

    class _Mem:
        def record_patch(self, **kw):
            e.mem.append(kw)
    monkeypatch.setattr(cm, "get_code_memory", lambda: _Mem())

    def _verify(base, info):
        e.acc.append(1)
        return e.acc_result
    monkeypatch.setattr(acc, "verify", _verify)

    monkeypatch.setattr(ee, "measure_fitness",
                        lambda base: e.fit or {"tests_failed": 0, "tests_passed": 7})

    def _accept(fit, note=""):
        e.accepted.append(note)
        return {"generation": 3, "version": "1.2", "fitness": 0.9}
    monkeypatch.setattr(ee, "accept_generation", _accept)

    def _run(cmd, **kw):
        e.rollbacks.append(cmd)
        return types.SimpleNamespace(returncode=0, stderr="")
    monkeypatch.setattr(subprocess, "run", _run)

    monkeypatch.setattr(le.CONFIG, "base_dir", tmp_path)
    monkeypatch.setattr(le.CONFIG, "evolution_base_steps", 4)
    monkeypatch.setattr(le.CONFIG, "max_steps", 4)

    def _install(items):
        """items: [(Kind, content)] — i. LLM çağrısı i. öğeyi döndürür."""
        def classify(raw):
            kind, content = items[int(raw[3:]) - 1]
            return types.SimpleNamespace(kind=kind, content=content)
        monkeypatch.setattr(le.parser, "classify", classify)
    e.install = _install
    return e


def _edit(path="agent/foo.py", old="a", new="b", **extra):
    d = {"path": path, "old": old, "new": new}
    d.update(extra)
    return (Kind.SELF_EDIT, json.dumps(d))


# ---------------- SELF_EDIT ----------------
def test_edit_diff_tam_basari(env):
    env.install([_edit(reason="neden")])
    L = _L([])
    out = L._run_evolution("kodu duzelt")
    assert out.startswith("✅ Evrim tamamlandi: agent/foo.py guncellendi")
    assert env.patches == [("agent/foo.py", "a", "b")]
    assert env.commits == ["evrim: agent/foo.py (diff)"]
    assert len(env.acc) == 1
    assert env.accepted == ["agent/foo.py (diff)"]
    assert any("NESİL 3" in s for s in L.successes)
    assert env.mem[0]["tested_ok"] is True
    assert env.mem[0]["reason"] == "neden" and env.mem[0]["action"] == "diff"


def test_edit_kabul_dogrulamasi_basarisiz(env):
    env.acc_result = (False, "KIRMIZI RAPOR")
    env.install([_edit()])
    out = _L([])._run_evolution("kodu duzelt")
    assert out.startswith("⚠ Evrim: agent/foo.py commit edildi AMA kabul doğrulaması BAŞARISIZ")
    assert "KIRMIZI RAPOR" in out


def test_edit_kabul_istisna_yine_tamamlandi_mesaji(env, monkeypatch):
    import agent.acceptance as acc

    def boom(b, i):
        raise RuntimeError("x")
    monkeypatch.setattr(acc, "verify", boom)
    env.install([_edit()])
    out = _L([])._run_evolution("kodu duzelt")
    assert out == "Evrim tamamlandi: agent/foo.py guncellendi, test edildi ve commit edildi."


def test_edit_commit_basarisiz_yine_devam(env):
    env.commit_result = (False, "commit yok")
    env.install([_edit()])
    L = _L([])
    out = L._run_evolution("kodu duzelt")
    assert out.startswith("✅ Evrim tamamlandi")
    assert env.accepted == []                      # commit yoksa nesil kaydı yok
    assert any("Commit: commit yok" in s for s in L.infos)


def test_edit_nesil_testi_kirik_kabul_edilmez(env):
    env.fit = {"tests_failed": 2, "tests_passed": 5}
    env.install([_edit()])
    _L([])._run_evolution("kodu duzelt")
    assert env.accepted == []


def test_edit_test_basarisiz_rollback_ve_devam(env):
    env.test_result = (False, "HATA METNI")
    env.install([_edit(), (Kind.DONE, "bitti")])
    L = _L([])
    out = L._run_evolution("sadece incele")          # değişiklik kelimesi yok
    assert env.rollbacks and env.rollbacks[0][:3] == ["git", "checkout", "--"]
    assert env.rollbacks[0][3] == "agent/foo.py"
    assert env.mem[0]["tested_ok"] is False and env.mem[0]["reason"] == "test failed"
    assert env.commits == []
    # 2. turun promptunda TEST HATASI geçmişi var
    assert len(L.prompts) == 2
    assert "### TEST HATASI: agent/foo.py patch uygulandi ama testler gecmedi" in L.prompts[1]
    assert "HATA METNI" in L.prompts[1]
    assert out  # DONE son mesajı


def test_edit_test_basarisiz_rollback_hatasi_bildirilir(env, monkeypatch):
    env.test_result = (False, "x")

    def _run(cmd, **kw):
        return types.SimpleNamespace(returncode=1, stderr="rb hata")
    monkeypatch.setattr(subprocess, "run", _run)
    env.install([_edit(), (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert any("Rollback basarisiz: rb hata" in s for s in L.infos)


def test_edit_bozuk_json_hata_gecmisi_ve_devam(env):
    env.install([(Kind.SELF_EDIT, "{bozuk"), (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert env.patches == [] and env.tests == []
    assert "HATA: self_edit uygulanamadi. Dogru format:" in L.prompts[1]


def test_edit_patch_istisnasi_uygulanamadi(env):
    env.patch_exc = ValueError("eslesmedi")
    env.install([_edit(), (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert any("self_edit hata: eslesmedi" in s for s in L.infos)
    assert "HATA: self_edit uygulanamadi" in L.prompts[1]


def test_edit_eksik_alan_uygulanamadi(env):
    env.install([(Kind.SELF_EDIT, json.dumps({"path": "a.py", "old": "x"})),
                 (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert env.patches == []
    assert "HATA: self_edit uygulanamadi" in L.prompts[1]


def test_edit_test_asamasi_istisna_test_atlandi(env, monkeypatch):
    import agent.test_runner as tr

    def boom(t, b):
        raise RuntimeError("runner coktu")
    monkeypatch.setattr(tr, "full_test", boom)
    env.install([_edit()])
    L = _L([])
    out = L._run_evolution("kodu duzelt")
    assert out == "Evrim tamamlandi: agent/foo.py guncellendi (test atlandi)"
    assert any("Test/commit hatasi: runner coktu" in s for s in L.infos)


def test_edit_content_modu_kesik_icerik_reddedilir(env, tmp_path):
    f = tmp_path / "agent"
    f.mkdir()
    (f / "foo.py").write_text("x = 1\n" * 100, encoding="utf-8")
    env.install([(Kind.SELF_EDIT, json.dumps({"path": "agent/foo.py", "content": "x"})),
                 (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert env.patches == []
    assert any("icerik kesik" in s for s in L.infos)
    assert "HATA: self_edit uygulanamadi" in L.prompts[1]


def test_edit_content_modu_diff_bloklariyla_uygulanir(env, tmp_path):
    d = tmp_path / "agent"
    d.mkdir()
    old = "a = 1\nb = 2\nc = 3\n"
    new = "a = 1\nb = 99\nc = 3\n"
    (d / "foo.py").write_text(old, encoding="utf-8")
    env.install([(Kind.SELF_EDIT, json.dumps({"path": "agent/foo.py", "content": new}))])
    out = _L([])._run_evolution("kodu duzelt")
    assert out.startswith("✅ Evrim tamamlandi")
    assert env.patches == [("agent/foo.py", "b = 2\n", "b = 99\n")]
    assert env.commits == ["evrim: agent/foo.py (" + "" + ")"]   # content modunda _mode boş


def test_edit_content_modu_blok_patch_hatasi(env, tmp_path):
    d = tmp_path / "agent"
    d.mkdir()
    (d / "foo.py").write_text("a = 1\nb = 2\nc = 3\n", encoding="utf-8")
    env.patch_exc = ValueError("yama yok")
    env.install([(Kind.SELF_EDIT, json.dumps(
        {"path": "agent/foo.py", "content": "a = 1\nb = 9\nc = 3\n"})),
        (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert any("patch hata: yama yok" in s for s in L.infos)
    assert "HATA: self_edit uygulanamadi" in L.prompts[1]


# ---------------- DONE ----------------
def test_done_degisiklik_istenmediyse_son_mesaj_ve_baglam_kaydi(env):
    env.install([(Kind.DONE, "Analiz sonucu su")])
    L = _L([])
    out = L._run_evolution("sadece incele")
    assert out and len(L.prompts) == 1
    assert L.context.data["last_assistant_msg"] == out[:2000]
    assert L.context.saved == 1


def test_done_degisiklik_istendi_edit_yok_tekrar_ister(env):
    env.install([(Kind.DONE, "bitti")] * 4)          # 4 tur: son turda yine döner
    L = _L([])
    L._run_evolution("dosyaya satir ekle")
    # 1. tur: uyarı + continue; 2. tur promptunda zorunlu self_edit hatası
    assert len(L.prompts) == 4
    assert "### HATA: Onceki cevabinda <self_edit> yoktu." in L.prompts[1]
    assert any("self_edit yapilmadi, tekrar" in s for s in L.infos)


def test_done_uc_okuma_sonrasi_yasak(env, monkeypatch):
    import agent.self_tools as st
    monkeypatch.setattr(st, "self_read_file", lambda p, max_lines=500: "KOD")
    env.install([(Kind.SELF_READ, "a.py"), (Kind.SELF_READ, "b.py"),
                 (Kind.SELF_READ, "c.py"), (Kind.DONE, "bitti")] + [(Kind.DONE, "bitti")] * 4)
    monkeypatch.setattr(le.CONFIG, "evolution_base_steps", 8)
    monkeypatch.setattr(le.CONFIG, "max_steps", 8)
    L = _L([])
    L._run_evolution("dosyaya satir ekle")
    assert any("3+ okuma yapildi, DONE yasak" in s for s in L.infos)
    assert "### HATA: En az 3 okuma yaptin. ARTIK DONE YAZAMAZSIN." in L.prompts[4]


def test_done_son_turda_degisiklik_istenmis_olsa_da_doner(env, monkeypatch):
    monkeypatch.setattr(le.CONFIG, "evolution_base_steps", 1)
    monkeypatch.setattr(le.CONFIG, "max_steps", 1)
    env.install([(Kind.DONE, "bitti")])
    L = _L([])
    out = L._run_evolution("dosyaya satir ekle")
    assert out and len(L.prompts) == 1


# ---------------- REGRESYON: content modu ----------------
def test_content_modu_salt_ekleme_sessizce_basarili_sayilmaz(env, tmp_path):
    """Yalnız satır ekleyen content hiçbir yama uygulamaz; 'OK' denip commit edilmemeli."""
    d = tmp_path / "agent"
    d.mkdir()
    (d / "foo.py").write_text("a = 1\nb = 2\n", encoding="utf-8")
    env.install([(Kind.SELF_EDIT, json.dumps(
        {"path": "agent/foo.py", "content": "a = 1\nb = 2\nc = 3\n"})),
        (Kind.DONE, "bitti")])
    L = _L([])
    out = L._run_evolution("sadece incele")
    assert env.patches == []
    assert env.commits == [] and env.tests == []
    assert not out.startswith("✅") and "guncellendi" not in out
    assert "HATA: self_edit uygulanamadi" in L.prompts[1]


def test_content_modu_yarim_kalan_yama_geri_alinir(env, tmp_path, monkeypatch):
    """2 bloktan 2.si patlarsa 1. blok dosyada kalmamalı."""
    import agent.self_tools as st
    d = tmp_path / "agent"
    d.mkdir()
    f = d / "foo.py"
    orig = "a = 1\nb = 2\nc = 3\nd = 4\ne = 5\n"
    f.write_text(orig, encoding="utf-8")
    calls = []

    def _patch(p, o, n):
        calls.append((o, n))
        if len(calls) == 2:
            raise ValueError("ikinci blok yok")
        f.write_text(f.read_text(encoding="utf-8").replace(o, n, 1), encoding="utf-8")
    monkeypatch.setattr(st, "patch_file", _patch)
    new = "a = 1\nb = 22\nc = 3\nd = 44\ne = 5\n"
    env.install([(Kind.SELF_EDIT, json.dumps({"path": "agent/foo.py", "content": new})),
                 (Kind.DONE, "bitti")])
    L = _L([])
    L._run_evolution("sadece incele")
    assert len(calls) == 2
    assert f.read_text(encoding="utf-8") == orig
    assert env.commits == []
