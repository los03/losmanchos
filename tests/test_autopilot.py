"""Otopilot + ortak pano (agent/autopilot.py): fold kuralları, çoklu-ajan yarışı, tur akışı."""
import subprocess
from datetime import datetime, timedelta, timezone

import pytest

from agent import autopilot as ap
from config import CONFIG

UTC = timezone.utc


def sh(cwd, *a):
    return subprocess.run(a, cwd=str(cwd), capture_output=True, text=True, check=True).stdout


def ev(ev_, tid, who="x", mins=0, **kw):
    t = datetime(2026, 11, 26, 12, 0, tzinfo=UTC) + timedelta(minutes=mins)
    return {"ts": t.isoformat(timespec="seconds"), "ev": ev_, "id": tid, "who": who, **kw}


# ---------- fold ----------
def test_ilk_claim_kazanir():
    t = ap.fold([ev("add", "a", text="x"), ev("claim", "a", "A"), ev("claim", "a", "B")])["a"]
    assert (t["status"], t["owner"]) == ("claimed", "A")


def test_claim_suresi_dolunca_devralinir():
    t = ap.fold([ev("add", "a"), ev("claim", "a", "A"), ev("claim", "a", "B", mins=46)])["a"]
    assert t["owner"] == "B"


def test_sahip_olmayan_done_sayilmaz():
    t = ap.fold([ev("add", "a"), ev("claim", "a", "A"), ev("done", "a", "B")])["a"]
    assert t["status"] == "claimed"


def test_fail_tekrar_acar_ve_3te_failed():
    evs = [ev("add", "a")]
    for i in range(3):
        evs += [ev("claim", "a", "A", mins=i), ev("fail", "a", "A", mins=i, note="n")]
        st = ap.fold(evs)["a"]["status"]
        assert st == ("failed" if i == 2 else "open")


def test_cancel():
    assert ap.fold([ev("add", "a"), ev("cancel", "a")])["a"]["status"] == "cancelled"


# ---------- git: iki ajan, bir sunucu ----------
@pytest.fixture
def ortam(tmp_path, monkeypatch):
    bare = tmp_path / "srv.git"
    sh(tmp_path, "git", "init", "-q", "--bare", "-b", ap.BRANCH, str(bare))
    a = tmp_path / "a"
    sh(tmp_path, "git", "clone", "-q", str(bare), str(a))
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        sh(a, "git", "config", k, v)
    sh(a, "git", "checkout", "-q", "-b", ap.BRANCH)
    (a / ".gitattributes").write_text("board/events.jsonl merge=union\n")
    (a / "board").mkdir()
    (a / "board" / "events.jsonl").write_text("")
    (a / ".gitignore").write_text("state/\n")
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-q", "-m", "init")
    sh(a, "git", "push", "-q", "origin", ap.BRANCH)
    b = tmp_path / "b"
    sh(tmp_path, "git", "clone", "-q", "-b", ap.BRANCH, str(bare), str(b))
    for k, v in (("user.name", "t"), ("user.email", "t@t")):
        sh(b, "git", "config", k, v)
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path / "state")

    def at(p):
        monkeypatch.setattr(CONFIG, "base_dir", p)
    at(a)
    return a, b, at


def test_iki_ajan_ayni_gorevi_almaz(ortam):
    a, b, at = ortam
    at(a)
    tid = ap.add_task("tek görev", who="ben")
    at(a)
    ta = ap.claim_next("A")
    at(b)
    tb = ap.claim_next("B")
    assert ta and ta["id"] == tid and ta["owner"] == "A"
    assert tb is None                      # B kaybetti, çifte iş yok
    at(b)
    ap.pull()
    assert ap.fold(ap.read_events())[tid]["owner"] == "A"


def test_eszamanli_eklemeler_cakismaz(ortam):
    a, b, at = ortam
    at(a)
    ap.add_task("a işi", sync=False)
    at(b)
    ap.add_task("b işi", sync=False)
    at(b)
    assert ap.publish("b")
    at(a)
    assert ap.publish("a")                 # union merge: reddedilince rebase + yeniden it
    at(a)
    texts = {t["text"] for t in ap.fold(ap.read_events()).values()}
    assert texts == {"a işi", "b işi"}


# ---------- run_once ----------
def test_run_once_basari_commit_ve_done(ortam):
    a, _, at = ortam
    at(a)
    tid = ap.add_task("dosya yaz")
    runner = lambda p: ((a / "yeni.txt").write_text("x") or True, "ok")
    r = ap.run_once(runner=runner, gate=lambda: (True, ""), who="A")
    assert (r["action"], r["id"]) == ("done", tid)
    assert "autopilot(#" in sh(a, "git", "log", "-3", "--format=%s")
    assert (a / "yeni.txt").exists()
    assert ap.fold(ap.read_events())[tid]["status"] == "done"


def test_run_once_test_kirmizi_geri_alir(ortam):
    a, _, at = ortam
    at(a)
    tid = ap.add_task("kötü değişiklik")
    runner = lambda p: ((a / "cop.txt").write_text("x") or True, "ok")
    r = ap.run_once(runner=runner, gate=lambda: (False, "1 failed"), who="A")
    assert r["action"] == "fail"
    assert not (a / "cop.txt").exists()
    assert ap.fold(ap.read_events())[tid]["status"] == "open"     # yeniden denenebilir


def test_run_once_hakem_dosyasi_degisirse_reddeder(ortam, monkeypatch):
    a, _, at = ortam
    (a / "guard.py").write_text("v1")
    sh(a, "git", "add", "-A")
    sh(a, "git", "commit", "-q", "-m", "g")
    monkeypatch.setattr(CONFIG, "judge_files", ("guard.py",))
    at(a)
    ap.add_task("hakemi boz")
    runner = lambda p: ((a / "guard.py").write_text("v2") or True, "ok")
    r = ap.run_once(runner=runner, gate=lambda: (True, ""), who="A")
    assert r["action"] == "fail" and "hakem" in r["msg"]
    assert (a / "guard.py").read_text() == "v1"


def test_yanlis_dalda_calismaz(ortam):
    a, _, at = ortam
    sh(a, "git", "checkout", "-q", "-b", "baska")
    at(a)
    assert ap.run_once(runner=lambda p: (True, ""), gate=lambda: (True, ""))["action"] == "hata"


def test_bos_panoda_kirik_test_gorev_olur_ve_tekrarlanmaz(ortam):
    a, _, at = ortam
    at(a)
    calisti = []
    runner = lambda p: (calisti.append(p) or True, "ok")
    r = ap.run_once(runner=runner, gate=lambda: (False, "x kırık"), who="A")
    assert r["action"] == "fail"           # runner koştu ama kapı kırmızı
    tasks = ap.fold(ap.read_events())
    assert any("Kırık testleri düzelt" in t["text"] for t in tasks.values())
    ap.run_once(runner=runner, gate=lambda: (False, "x kırık"), who="A")
    kirik = [t for t in ap.fold(ap.read_events()).values() if "Kırık testleri" in t["text"]]
    assert len(kirik) == 1                 # aynı metin 24 saat içinde tekrar eklenmez


def test_stop_dosyasi_dongüyu_durdurur(ortam):
    ap._stop_file().parent.mkdir(parents=True, exist_ok=True)
    ap._stop_file().touch()
    ap.loop(60)                            # hemen döner


def test_ikinci_dongu_reddedilir_ve_kimlik_pid_icerir(ortam, capsys, monkeypatch):
    import os
    monkeypatch.delenv("LOS_WHO", raising=False)
    assert str(os.getpid()) in ap.who_am_i()
    pf = ap._pid_file()
    pf.parent.mkdir(parents=True, exist_ok=True)
    pf.write_text(str(os.getppid()))          # canlı başka süreç
    ap.loop(60)
    assert "zaten çalışıyor" in capsys.readouterr().out
    pf.write_text("999999")                   # ölü süreç → kilit alınır
    assert ap._acquire_lock()


def test_kapi_onceden_kirik_testi_engel_saymaz_yenisini_sayar(ortam, monkeypatch):
    a, _, at = ortam
    at(a)
    seq = iter([{"t.py::eski"}, {"t.py::eski", "t.py::yeni"}])   # referans, sonra görev sonrası
    monkeypatch.setattr(ap, "failing_tests", lambda: next(seq))
    ap.add_task("iş 1")
    r = ap.run_once(runner=lambda p: ((a / "x.txt").write_text("1") or True, ""), who="A")
    assert r["action"] == "fail" and "t.py::yeni" in r["msg"]       # yeni kırık → geri al
    assert not (a / "x.txt").exists()
    seq2 = iter([{"t.py::eski"}, {"t.py::eski"}])
    monkeypatch.setattr(ap, "failing_tests", lambda: next(seq2))
    r = ap.run_once(runner=lambda p: ((a / "y.txt").write_text("1") or True, ""), who="A")
    assert r["action"] == "done"                                     # eski kırık engel değil


def test_failing_tests_ciktiyi_ayristirir(ortam, monkeypatch):
    out = "FAILED tests/a.py::t1 - AssertionError\nERROR tests/b.py - ImportError\n2 failed"
    monkeypatch.setattr(ap.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, 1, out, ""))
    assert ap.failing_tests() == {"tests/a.py::t1", "tests/b.py"}


def test_degisiklik_yoksa_done_degil_fail(ortam):
    a, _, at = ortam
    at(a)
    tid = ap.add_task("README'ye bölüm ekle")
    r = ap.run_once(runner=lambda p: (True, "bitti sandım"), gate=lambda: (True, ""), who="A")
    assert r["action"] == "fail" and "değişiklik yok" in r["msg"] and "bitti sandım" in r["msg"]
    assert ap.fold(ap.read_events())[tid]["status"] == "open"


def test_analiz_gorevi_degisiklik_olmadan_done(ortam):
    a, _, at = ortam
    at(a)
    ap.add_task("[analiz] testlerin durumunu özetle")
    r = ap.run_once(runner=lambda p: (True, "özet"), gate=lambda: (True, ""), who="A")
    assert r["action"] == "done"


def test_koşucu_kendi_commitini_atip_kapi_kirmiziysa_head_geri_alinir(ortam):
    a, _, at = ortam
    at(a)
    ap.add_task("kodu değiştir")

    def runner(p):
        (a / "k.py").write_text("x=1")
        sh(a, "git", "add", "-A")
        sh(a, "git", "commit", "-q", "-m", "evrim: k.py")
        return True, "ok"
    head_once = sh(a, "git", "rev-parse", "HEAD").strip()
    r = ap.run_once(runner=runner, gate=lambda: (False, "yeni kırık"), who="A")
    assert r["action"] == "fail"
    assert not (a / "k.py").exists()
    assert "evrim: k.py" not in sh(a, "git", "log", "-5", "--format=%s")
    assert head_once


# ---------- token soğuması (DeepSeek tasarrufu) ----------
def test_tokdead_cooldown_yardimcilari(ortam):
    a, _, at = ortam
    at(a)
    assert ap._tokdead_active() is False
    ap._mark_tokdead(600)
    assert ap._tokdead_active() is True
    ap._tokdead_path().write_text("1")          # 1970 -> geçmiş -> pasif
    assert ap._tokdead_active() is False


def test_run_once_invalid_token_isaretler_ve_birakir(ortam):
    a, _, at = ortam
    at(a)
    tid = ap.add_task("iş")
    runner = lambda p: (False, "hata: INVALID_TOKEN döndü")
    r = ap.run_once(runner=runner, gate=lambda: (True, ""), who="A")
    assert r["action"] == "atla"                 # token suçlu, görev değil
    assert ap._tokdead_active() is True          # soğuma işaretlendi
    assert ap.fold(ap.read_events())[tid]["status"] == "open"   # görev açık bırakıldı


def test_run_once_soguma_varken_doomed_cagriyi_atlar(ortam):
    a, _, at = ortam
    at(a)
    ap.add_task("iş")
    ap._mark_tokdead(600)
    r = ap.run_once(runner=None, who="A")        # gerçek yol: runner=None -> soğumada atla
    assert r["action"] == "atla" and "soğuma" in r["msg"]


# ---------- discover: #5a1e62 (yarım HANDOFF + kırık test + ölü kod) ----------
def test_discover_handoff_tilde_kirik_test_ve_oksuz(tmp_path, monkeypatch):
    (tmp_path / "HANDOFF.md").write_text(
        "<!-- OPEN:BEGIN -->\n- [~] yarim is: X modulu bitmedi\n<!-- OPEN:END -->\n",
        encoding="utf-8")
    monkeypatch.setattr(ap, "_root", lambda: tmp_path)
    import agent.codegraph as cg
    monkeypatch.setattr(cg, "load_nodes", lambda root: {"a.py": {}})
    monkeypatch.setattr(cg, "orphans", lambda nodes: ["eski_modul.py"])
    out = ap.discover(gate=lambda: (False, "tests/test_x.py::t failed"))
    j = "\n".join(out)
    assert "yarim is: X modulu bitmedi" in j                 # güncel [~] biçimi yakalanır
    assert "Kırık testleri düzelt" in j and "test_x.py" in j
    assert "Ölü kod" in j and "eski_modul.py" in j           # öksüz kaynağı eklendi


def test_ayni_bulgu_zaman_damgali_yolla_tekrar_eklenmez(ortam):
    a, b, at = ortam
    t1 = ap.add_task("[bugbounty] t.io: olası bulgu (2 kritik, rapor: reports/bugbounty/t.io-20261203120000.md)", sync=False)
    t2 = ap.add_task("[bugbounty] t.io: olası bulgu (2 kritik, rapor: reports/bugbounty/t.io-20261209083000.md)", sync=False)
    assert t1 == t2
    assert len([t for t in ap.fold(ap.read_events()).values() if t["status"] == "open"]) == 1
    t3 = ap.add_task("[bugbounty] baska.io: olası bulgu (1 kritik, rapor: reports/bugbounty/baska.io-20261209083000.md)", sync=False)
    assert t3 != t1


def test_kapanan_gorev_yeniden_eklenebilir(ortam):
    a, b, at = ortam
    t1 = ap.add_task("[oto-evrim] küçük iyileştirme", sync=False)
    ap.finish("claim", t1, who="x", sync=False)
    ap.finish("done", t1, who="x", sync=False)
    assert ap.add_task("[oto-evrim] küçük iyileştirme", sync=False) != t1
