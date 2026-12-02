"""cloud_train.tick: durum makinesi Kaggle'a dokunmadan (sahte adımlarla) doğru ilerliyor mu."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import cloud_train as C  # noqa: E402
from agent import selftrain as S  # noqa: E402


def kur(monkeypatch, tmp_path, state, kernel="running", train_ok=(True, "ok")):
    box = {"st": dict(state), "log": []}
    monkeypatch.setattr(S, "creds", lambda: "u")
    monkeypatch.setattr(S, "load_state", lambda: dict(box["st"]))
    monkeypatch.setattr(S, "save_state", lambda st: box.update(st=dict(st)))
    monkeypatch.setattr(S, "log", lambda m: box["log"].append(m))
    monkeypatch.setattr(S, "should_train", lambda st, now=None: train_ok)
    monkeypatch.setattr(S, "step_upload", lambda st, u: {**st, "stage": "uploaded", "examples": 250, "dataset": "u/d"})
    monkeypatch.setattr(S, "step_push", lambda st, u: {**st, "stage": "training", "kernel": "u/k", "pushed_at": __import__("time").time()})
    monkeypatch.setattr(S, "kernel_state", lambda slug: kernel)
    g = tmp_path / "los.gguf"
    g.write_bytes(b"GGUF" + b"0" * 10)
    monkeypatch.setattr(S, "step_download", lambda st: {**st, "stage": "downloaded", "gguf": str(g)})
    monkeypatch.setattr(C, "OUT", tmp_path / "model-out")
    return box


def test_veri_yetersizse_beklemede(monkeypatch, tmp_path):
    kur(monkeypatch, tmp_path, {}, train_ok=(False, "veri yetersiz (4/200)"))
    assert C.tick().startswith("beklemede") and not (tmp_path / "model-out").exists()


def test_idle_veri_yeterse_kernel_gonderir(monkeypatch, tmp_path):
    box = kur(monkeypatch, tmp_path, {})
    assert "Kaggle'a gonderildi" in C.tick()
    assert box["st"]["stage"] == "training"


def test_egitim_suruyorsa_dokunmaz(monkeypatch, tmp_path):
    import time
    box = kur(monkeypatch, tmp_path, {"stage": "training", "kernel": "u/k", "pushed_at": time.time()}, kernel="running")
    assert C.tick() == "egitim suruyor" and box["st"]["stage"] == "training"


def test_bitince_model_cikar_ve_idle_olur(monkeypatch, tmp_path):
    import time
    box = kur(monkeypatch, tmp_path, {"stage": "training", "kernel": "u/k", "pushed_at": time.time(), "examples": 250}, kernel="complete")
    assert C.tick().startswith("MODEL HAZIR")
    assert (tmp_path / "model-out/los.gguf").read_bytes()[:4] == b"GGUF"
    assert box["st"]["stage"] == "idle" and box["st"]["last_train_examples"] == 250


def test_kernel_hatasi_geri_cekilme_koyar(monkeypatch, tmp_path):
    import time
    box = kur(monkeypatch, tmp_path, {"stage": "training", "kernel": "u/k", "pushed_at": time.time()}, kernel="error")
    assert C.tick().startswith("hata")
    assert box["st"]["fails"] == 1 and box["st"]["next_try"] > time.time()
