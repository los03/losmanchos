"""autopilot.run_once: koşunun traces çağrılarına görev düzeyi good/bad etiketi."""
import json
import time

import pytest

from agent import autopilot as ap
from config import CONFIG
from tools import distill


@pytest.fixture
def store(tmp_path, monkeypatch):
    monkeypatch.setattr(CONFIG, "state_dir", tmp_path / "state")
    monkeypatch.setattr(distill, "_store", None)
    s = distill.get_store()
    s.enabled = True
    yield s
    monkeypatch.setattr(distill, "_store", None)


def _call(store, tid, ts):
    store._append({"kind": "call", "id": tid + "c", "task_id": tid, "ts": ts, "response": "x", "ok": True})


def _labels(store):
    return [r for r in distill._read(store.file) if r.get("kind") == "label"]


def test_good_ve_bad_yalniz_kosu_sonrasi_cagrilara(store):
    t0 = time.time()
    _call(store, "eski", int(t0) - 100)      # koşudan önce: etiketlenmez
    _call(store, "yeni1", int(t0) + 1)
    _call(store, "yeni1", int(t0) + 2)       # aynı görev tek etiket
    _call(store, "yeni2", int(t0) + 3)
    ap._label_run(t0, "good")
    labs = _labels(store)
    assert sorted(r["task_id"] for r in labs) == ["yeni1", "yeni2"]
    assert {r["label"] for r in labs} == {"good"}
    ap._label_run(t0, "bad")
    assert distill._labels(list(distill._read(store.file)))[0]["yeni1"] == "bad"


def test_bos_ve_taskidsiz_cagri_sorun_cikarmaz(store):
    ap._label_run(time.time(), "good")        # dosya yok
    store._append({"kind": "call", "id": "a", "task_id": None, "ts": int(time.time()) + 5})
    ap._label_run(time.time(), "good")
    assert _labels(store) == []


def test_etiket_hatasi_otopiloti_bozmaz(monkeypatch):
    def boom():
        raise RuntimeError("x")
    monkeypatch.setattr(distill, "get_store", boom)
    ap._label_run(time.time(), "bad")         # istisna sızmamalı


def test_devre_disiyken_yazmaz(store):
    store.enabled = False
    _call_row = {"kind": "call", "id": "a", "task_id": "t", "ts": int(time.time()) + 5}
    store.file.parent.mkdir(parents=True, exist_ok=True)
    store.file.write_text(json.dumps(_call_row) + "\n", encoding="utf-8")
    ap._label_run(time.time(), "good")
    assert _labels(store) == []


# ---------- run_once bağlantısı ----------
from tests.test_autopilot import ortam  # noqa: E402,F401  (git sunucu+klon fixture'ı)


def test_run_once_done_good_yazar(ortam, monkeypatch):
    a, _, at = ortam
    at(a)
    got = []
    monkeypatch.setattr(ap, "_label_run", lambda t0, label: got.append(label))
    ap.add_task("[analiz] özetle")
    assert ap.run_once(runner=lambda p: (True, "ok"), gate=lambda: (True, ""), who="A")["action"] == "done"
    assert got == ["good"]


def test_run_once_fail_bad_yazar(ortam, monkeypatch):
    a, _, at = ortam
    at(a)
    got = []
    monkeypatch.setattr(ap, "_label_run", lambda t0, label: got.append(label))
    ap.add_task("[analiz] özetle")
    assert ap.run_once(runner=lambda p: (False, "x"), gate=lambda: (True, ""), who="A")["action"] == "fail"
    assert got == ["bad"]
