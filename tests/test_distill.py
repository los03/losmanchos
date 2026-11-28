"""tools.distill: LLM cagrisi + gorev etiketi kaydi, gizli anahtar maskeleme, disari aktarim."""
import json
import time

import pytest

from tools import distill as D
from agent.client import DeepSeekClient


@pytest.fixture
def ds(tmp_path, monkeypatch):
    s = D.DistillStore()
    s.enabled = True
    s.file = tmp_path / "traces.jsonl"
    monkeypatch.setattr(D, "_store", s)
    monkeypatch.setattr(D, "is_eval", lambda cid: False)   # rastgele id'ler testi dalgalandirmasin
    return s


def _client(raw):
    c = DeepSeekClient.__new__(DeepSeekClient)
    c._complete_raw = raw
    return c


def _rows(ds):
    return [json.loads(l) for l in ds.file.read_text().splitlines()]


def test_redact_patterns():
    t = "git clone https://u:ghp_" + "a" * 36 + "@github.com/x Bearer " + "b" * 30 + " api_key=" + "c" * 20
    r = D.redact(t)
    assert "ghp_" not in r and "b" * 30 not in r and "c" * 20 not in r
    assert "Bearer ***" in r and "api_key=***" in r
    assert D.redact("") == "" and D.redact("normal metin") == "normal metin"


def test_client_wrapper_records_call(ds):
    c = _client(lambda p, system_prompt="", parent_id=None, task_type="chat": iter(["ab", "cd"]))
    ds.begin_task()
    assert "".join(c.complete("soru", system_prompt="sis", task_type="plan")) == "abcd"
    call = _rows(ds)[0]
    assert call["kind"] == "call" and call["ok"] is True
    assert call["prompt"] == "soru" and call["system"] == "sis" and call["response"] == "abcd"
    assert call["task"] == "plan" and call["task_id"] == ds.task_id


def test_failed_call_recorded_not_ok(ds):
    def raw(p, system_prompt="", parent_id=None, task_type="chat"):
        yield "yarim"
        raise RuntimeError("ag koptu")
    c = _client(raw)
    with pytest.raises(RuntimeError):
        "".join(c.complete("s"))
    call = _rows(ds)[0]
    assert call["ok"] is False and call["response"] == "yarim"


def test_recording_error_never_breaks_client(ds, monkeypatch):
    monkeypatch.setattr(ds, "record_call", lambda *a, **k: 1 / 0)
    c = _client(lambda p, system_prompt="", parent_id=None, task_type="chat": iter(["x"]))
    assert "".join(c.complete("s")) == "x"


def test_disabled_writes_nothing(ds):
    ds.enabled = False
    assert ds.begin_task() is None
    assert ds.record_call("chat", "", "p", "r", 0.1, True) is None
    assert ds.end_task() is None and not ds.file.exists()


def test_task_labels(ds):
    ds.begin_task()
    ds.record_call("chat", "", "prompt", "cevap yeterince uzun", 0.1, True)
    ds.mark_good()
    assert ds.end_task() == "good"
    ds.begin_task()
    assert ds.end_task() == "unknown"
    # icerik yoksa mark_good yok sayilir; failed=True yine bad
    ds.begin_task(); ds.mark_good()
    assert ds.end_task(failed=True) == "bad"
    assert [r["label"] for r in _rows(ds) if r.get("kind")=="label"] == ["good", "unknown", "bad"]
    assert ds.task_id is None and ds.task_good is False


def test_mark_good_requires_content(ds):
    ds.begin_task()
    ds.record_call("chat", "", "p", "", 0.1, True)  # bos cevap
    ds.mark_good()
    assert ds.end_task() == "unknown"


def test_rotation(ds):
    ds.max_bytes = 50
    ds.record_call("chat", "", "p" * 100, "r" * 100, 0.1, True)
    ds.record_call("chat", "", "yeni", "yeni cevap", 0.1, True)
    assert (ds.file.parent / "traces.1.jsonl").exists()
    assert len(_rows(ds)) == 1


def _seed(ds):
    ds.begin_task()
    ds.record_call("plan", "S", "p1", "cevap bir yeterince uzun metin", 1, True)
    ds.record_call("chat", "", "p2", "kisa", 1, True)             # cok kisa -> atlanir
    ds.record_call("chat", "", "p3", "basarisiz cagri cevabi uzun", 1, False)  # ok=False
    ds.mark_good(); ds.end_task()
    ds.begin_task()
    ds.record_call("chat", "", "p4", "belirsiz gorev cevabi uzun metin", 1, True)
    ds.end_task()
    ds.begin_task()
    ds.record_call("chat", "", "p5", "kotu gorev cevabi uzun metin ok", 1, True)
    ds.end_task(failed=True)


def test_stats_and_export(ds, tmp_path):
    _seed(ds)
    s = D.stats(ds.file)
    assert s["calls"] == 5 and s["by_label"] == {"good": 3, "unknown": 1, "bad": 1}
    out = tmp_path / "sft.jsonl"
    assert D.export_sft(out, ds.file) == 1
    row = json.loads(out.read_text().splitlines()[0])
    assert [m["role"] for m in row["messages"]] == ["system", "user", "assistant"]
    assert row["task"] == "plan" and row["label"] == "good"
    assert D.export_sft(out, ds.file, include_unknown=True) == 2
    assert D.export_sft(out, ds.file, min_chars=1) == 2  # good: p1 + p2 (kisa ama min_chars=1)


def test_stats_empty(tmp_path):
    assert D.stats(tmp_path / "yok.jsonl")["calls"] == 0






def test_call_label_overrides_task_label(ds, tmp_path):
    ds.begin_task()
    ds.record_call("command", "", "p1", "kotu komut uretimi metni uzun", 1, True)
    ds.mark_last("bad")                                   # komut patladi
    ds.record_call("command", "", "p2", "duzeltilmis komut uretimi uzun", 1, True)
    ds.mark_good(); ds.end_task()                         # gorev sonunda basarili
    s = D.stats(ds.file)
    assert s["by_label"] == {"good": 1, "bad": 1, "unknown": 0}
    out = tmp_path / "o.jsonl"
    assert D.export_sft(out, ds.file) == 1
    assert json.loads(out.read_text().splitlines()[0])["messages"][-2]["content"] == "p2"


def test_settle_labels_pending_calls_once(ds):
    ds.begin_task()
    ds.record_call("chat", "", "a", "cevap a yeterince uzun", 1, True)
    ds.record_call("chat", "", "b", "cevap b yeterince uzun", 1, True)
    ds.settle("bad")                                      # method engine asamasi basarisiz
    ds.record_call("chat", "", "c", "cevap c yeterince uzun", 1, True)
    ds.mark_good(); ds.end_task()                         # eski akis basarili
    assert D.stats(ds.file)["by_label"] == {"good": 1, "bad": 2, "unknown": 0}
    ds.begin_task(); ds.settle("good")                    # bos settle: yazilmaz
    n = len(_rows(ds))
    ds.settle("good")
    assert len(_rows(ds)) == n




def _fake_runner(resolved_flags):
    from types import SimpleNamespace as NS
    return NS(results=[NS(observation=NS(kind="success" if f else "no_response"), resolved=f)
                       for f in resolved_flags])




def test_eval_split_deterministic_and_excluded_from_export(tmp_path):
    assert D.is_eval("00000000000a") is True and D.is_eval("000000000001") is False
    assert D.is_eval("zz") is False and D.is_eval("00000000000a") == D.is_eval("00000000000a")
    f = tmp_path / "t.jsonl"
    rows = [{"kind": "call", "id": i, "task_id": "T", "task": "chat", "purpose": "intent",
             "prompt": "p" + i, "response": "cevap yeterince uzun " + i, "ok": True}
            for i in ("00000000000a", "000000000001", "000000000002")]
    rows.append({"kind": "label", "task_id": "T", "label": "good"})
    f.write_text("\n".join(json.dumps(r) for r in rows))
    out = tmp_path / "o.jsonl"
    assert D.export_sft(out, f) == 2                         # eval satiri (…0a) egitime girmedi
    assert [c["id"] for c in D.eval_calls(f)] == ["00000000000a"]
    assert D.eval_calls(f, purpose="baska") == []
    assert json.loads(out.read_text().splitlines()[0])["purpose"] == "intent"


def test_purpose_recorded_and_defaults_to_task(ds):
    from agent.purpose import purpose
    ds.record_call("chat", "", "p", "r", 1, True)
    with purpose("intent"):
        ds.record_call("chat", "", "p", "r", 1, True)
    rows = _rows(ds)
    assert rows[0]["purpose"] == "chat" and rows[1]["purpose"] == "intent"
    assert D.stats(ds.file)["by_task"] == {"chat": 1, "intent": 1}


def test_export_dedupes_pairs_and_caps_per_prompt(ds, tmp_path):
    ds.begin_task()
    for i in range(5):                       # ayni prompt, ayni cevap x5 -> 1
        ds.record_call("chat", "", "ayni", "ayni cevap yeterince uzun metin", 1, True)
    for i in range(4):                       # ayni prompt, 4 farkli cevap -> en fazla 2 (biri yukarida sayildi)
        ds.record_call("chat", "", "ayni", f"farkli cevap numara {i} yeterince uzun", 1, True)
    ds.record_call("chat", "", "baska", "baska prompt cevabi yeterince uzun", 1, True)
    ds.mark_good(); ds.end_task()
    out = tmp_path / "o.jsonl"
    assert D.export_sft(out, ds.file) == 3                      # ayni:2 + baska:1
    assert D.export_sft(out, ds.file, max_per_prompt=10) == 6   # 1 ortak + 4 farkli + baska


def test_redact_anahtar_deger_parolalari_maskelenir():
    """password=/secret=/api_key= gibi anahtar=deger sirlari egitim verisine SIZMAMALI."""
    from tools.distill import redact
    for t in ("password=hunter2xyz", "PASSWD: s3cr3tvalue", "api_key = abcd1234efgh",
              "secret=\"topsecretvalue\"", "token: zzzz1111yyyy"):
        out = redact("giris " + t + " bitti")
        assert "hunter2xyz" not in out and "s3cr3tvalue" not in out, out
        assert "abcd1234efgh" not in out and "topsecretvalue" not in out, out
        assert "zzzz1111yyyy" not in out, out
    # normal metin bozulmamali
    assert redact("sifre degistirme adimlari anlatilir") == "sifre degistirme adimlari anlatilir"


def test_progress_cubugu(tmp_path):
    from tools import distill
    p = tmp_path / "t.jsonl"
    p.write_text("")
    out = distill.progress(str(p), target=200)
    assert "0/200" in out and "%0" in out and "░" in out and "daha lazim" in out


def test_basarisiz_cagri_sikistirilir_ve_nedeni_yazilir(ds):
    ds.record_call("chat", "S" * 3000, "P" * 3000, "", 1.0, False, err="QuotaExceeded: kota")
    ds.record_call("chat", "sys", "soru " * 10, "yeterince uzun gecerli bir cevap metni", 1.0, True)
    r = _rows(ds)
    assert r[0]["compact"] and r[0]["system"] == "" and len(r[0]["prompt"]) == D.FAIL_KEEP_CHARS
    assert r[0]["err"].startswith("QuotaExceeded") and r[0]["response"] == ""
    assert "compact" not in r[1] and r[1]["system"] == "sys"          # başarılı çağrı olduğu gibi


def test_client_hata_nedenini_kaydeder(ds):
    def raw(*a, **k):
        raise RuntimeError("Sunucu meşgul")
        yield
    with pytest.raises(RuntimeError):
        list(_client(raw).complete("merhaba"))
    assert _rows(ds)[-1]["err"].startswith("RuntimeError: Sunucu")


def test_compact_file_idempotent_ve_egitim_etkilenmez(ds, tmp_path):
    ds.begin_task()
    ds._append({"kind": "call", "id": "legacy1", "task_id": ds.task_id, "ts": int(time.time()), "task": "chat",
                "purpose": "chat", "model": "", "system": "S" * 800, "prompt": "p" * 500, "response": "",
                "secs": 1.0, "ok": False})          # eski (sıkıştırılmamış) başarısız satır
    ds.record_call("chat", "s", "bir soru burada", "gecerli ve yeterince uzun bir cevap", 1.0, True)
    ds.mark_good(); ds.end_task()
    onceki = D.export_sft(tmp_path / "a.jsonl")
    b, a = D.compact_file(ds.file)
    assert a < b
    assert D.compact_file(ds.file)[0] == a                      # tekrar çalıştırmak zararsız
    assert D.export_sft(tmp_path / "b.jsonl") == onceki == 1
    assert D.stats()["failed"] == 1 and D.stats()["fail_rate"] == 0.5


def test_streak_yalniz_kosu_icindeki_ardisik_hatalar(ds):
    ds.record_call("chat", "", "p", "iyi cevap yeterince uzun mu", 1.0, True)
    for _ in range(3):
        ds.record_call("chat", "", "p", "", 1.0, False)
    assert D.streak() == 3
    assert D.streak(since=time.time() + 100) == 0               # önceki koşunun hataları sayılmaz
    ds.record_call("chat", "", "p", "tekrar iyi cevap burada", 1.0, True)
    assert D.streak() == 0


def test_stats_guncel_basarisiz_orani_eski_kesintiyi_saymaz(ds, monkeypatch):
    monkeypatch.setattr(D, "RECENT_N", 4)
    for _ in range(6):                       # eski kota kesintisi
        ds.record_call("chat", "", "p", "", 1.0, False, err="QuotaExceeded: x")
    for _ in range(4):                       # güncel: hepsi sağlam
        ds.record_call("chat", "", "p", "yeterince uzun gecerli bir cevap", 1.0, True)
    st = D.stats()
    assert st["fail_rate"] == 0.6                                   # toplam hâlâ yüksek
    assert st["recent_n"] == 4 and st["recent_failed"] == 0 and st["recent_fail_rate"] == 0.0
    assert "guncel (son 4 cagri): 0 basarisiz (%0)" in D.progress()
