"""Damitma verisi: her LLM cagrisini ve gorev sonucunu kaydet (kendi modeline giden yolun 1. adimi).

Amac: DeepSeek'ten alinan cevaplari (prompt, cevap, gorev turu, SONUC etiketi) biriktirmek;
ileride kucuk bir yerel model bununla ince ayarlanir (LoRA, Colab/Kaggle GPU'da, telefonda DEGIL).

Kayit: state/traces.jsonl (gitignore'da). Satir turleri:
  {"kind":"call", "id", "task_id", "ts", "task", "purpose", "model", "system", "prompt", "response", "secs", "ok"}
  {"kind":"label", "task_id", "label": "good"|"bad"|"unknown", "ts"}        (gorev duzeyi)
  {"kind":"label", "call_ids":[...], "label": "good"|"bad", "ts"}            (cagri duzeyi)
Gorev duzeyi: gorev basariyla bittiyse (loop._record_success) o gorevin cagrilari "good" sayilir.
Basari sinyali olmayan akislar (sohbet, niyet) "unknown" kalir, disari aktarimda varsayilan
olarak ALINMAZ. Hata/istisna ile biten gorev "bad".
Cagri duzeyi etiket gorev etiketini EZER (son yazilan kazanir): basarisiz komutu uretmis cagri,
ya da sonucu belli olmus bir asama (method engine) sonradan gorev "good" bitse bile kendi
etiketini korur. Boylece "hata yapip sonra duzelten" gorevin hatali cagrilari egitime girmez.

Gizlilik: token/anahtar kaliplari kayittan once maskelenir. LOS_DISTILL=0 ile kapatilir.
Dosya LOS_DISTILL_MAX_MB (varsayilan 64) asilirsa traces.1.jsonl'e doner (eskisi ezilir).
Kayit hatasi ASLA ajani bozmaz.

CLI:  python -m tools.distill stats
      python -m tools.distill export out.jsonl [--include-unknown] [--min-chars N]
"""
import json
from pathlib import Path
import os
import re
import sys
import time
import uuid
from typing import Optional

from config import CONFIG
from agent.purpose import current as current_purpose

_SECRETS = [
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_\-]{20,}"),
    re.compile(r"(?i)(bearer\s+)[A-Za-z0-9._\-]{16,}"),
    re.compile(r"eyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}"),
    re.compile(r"(?i)((?:token|api[_-]?key|secret|passw(?:or)?d)\s*[=:]\s*['\"]?)[^\s'\"]{6,}"),
]


def redact(text: str) -> str:
    """Bilinen gizli anahtar kaliplarini maskele."""
    if not text:
        return text or ""
    out = text
    for rx in _SECRETS:
        if rx.groups:
            out = rx.sub(lambda m: m.group(1) + "***", out)
        else:
            out = rx.sub("***", out)
    return out


class DistillStore:
    def __init__(self):
        self.enabled = os.environ.get("LOS_DISTILL", "1") != "0"
        self.file = CONFIG.state_dir / "traces.jsonl"
        try:
            self.max_bytes = int(float(os.environ.get("LOS_DISTILL_MAX_MB", "64")) * 1024 * 1024)
        except ValueError:
            self.max_bytes = 64 * 1024 * 1024
        self.task_id: Optional[str] = None
        self.task_good = False
        self.task_had_content = False
        self.last_call_id: Optional[str] = None
        self.pending: list = []   # son settle()'dan beri kaydedilen cagri id'leri

    # -- dosya --
    def _append(self, row: dict) -> None:
        try:
            self.file.parent.mkdir(parents=True, exist_ok=True)
            if self.file.exists() and self.file.stat().st_size > self.max_bytes:
                os.replace(self.file, self.file.with_name("traces.1.jsonl"))
            with open(self.file, "a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
        except Exception:
            pass

    # -- cagri duzeyi --
    def record_call(self, task: str, system: str, prompt: str, response: str,
                    secs: float, ok: bool, err: str = "") -> Optional[str]:
        if not self.enabled:
            return None
        try:
            from agent.router import pick_model
            model = pick_model(task)
        except Exception:
            model = ""
        cid = uuid.uuid4().hex[:12]
        self.last_call_id = cid
        self.pending.append(cid)
        if (response or "").strip():
            self.task_had_content = True
        usable = bool((response or "").strip())   # boş cevap = eğitimde yeri yok (yarım ama dolu cevap olduğu gibi kalır)
        row = {
            "kind": "call", "id": cid, "task_id": self.task_id, "ts": int(time.time()),
            "task": task, "purpose": current_purpose(task), "model": model,
            "system": redact(system or ""),
            "prompt": redact(prompt or ""), "response": redact(response or ""),
            "secs": round(secs, 2), "ok": bool(ok),
        }
        if not usable:
            # Boş çağrı eğitime GİRMEZ: tam system+prompt yazma (kota günlerinde dosyanın %90'ı bunlardı).
            row.update(system="", prompt=row["prompt"][:FAIL_KEEP_CHARS], response="", compact=True,
                       err=(err or ("bos_yanit" if ok else "bilinmeyen"))[:200])
        self._append(row)
        return cid

    # -- cagri duzeyi etiket --
    def _label_calls(self, ids, label: str) -> None:
        if self.enabled and ids:
            self._append({"kind": "label", "call_ids": list(ids), "label": label,
                          "ts": int(time.time())})

    def mark_last(self, label: str) -> None:
        """Son LLM cagrisini etiketle (ornek: komutu uretmis cagri, komut basarisiz oldu -> bad)."""
        if self.last_call_id:
            self._label_calls([self.last_call_id], label)

    def settle(self, label: str) -> None:
        """Son settle()'dan beri biriken tum cagrilari etiketle (bir asama sonucu belli oldu)."""
        ids, self.pending = self.pending, []
        self._label_calls(ids, label)

    # -- gorev duzeyi --
    def begin_task(self) -> Optional[str]:
        self.task_id = uuid.uuid4().hex[:12] if self.enabled else None
        self.task_good = False
        self.task_had_content = False
        self.last_call_id = None
        self.pending = []
        return self.task_id

    def mark_good(self) -> None:
        """Gorev dogrulanmis sekilde basarili bitti.
        Bos LLM cevabi yoksa good yazma (kota/hata ile bos cagrilari egitime sokma)."""
        if self.task_had_content:
            self.task_good = True

    def end_task(self, failed: bool = False) -> Optional[str]:
        tid, good = self.task_id, self.task_good
        self.task_id, self.task_good = None, False
        self.task_had_content = False
        self.last_call_id, self.pending = None, []
        if not self.enabled or not tid:
            return None
        label = "bad" if failed else ("good" if good else "unknown")
        self._append({"kind": "label", "task_id": tid, "label": label, "ts": int(time.time())})
        return label


_store: Optional[DistillStore] = None


def get_store() -> DistillStore:
    global _store
    if _store is None:
        _store = DistillStore()
    return _store


# -- okuma / disari aktarim --
def _read(path=None):
    p = path or get_store().file
    try:
        with open(p, encoding="utf-8") as f:
            for ln in f:
                ln = ln.strip()
                if not ln:
                    continue
                try:
                    yield json.loads(ln)
                except json.JSONDecodeError:
                    continue
    except FileNotFoundError:
        return


def _labels(rows):
    """(gorev_etiketleri, cagri_etiketleri). Ikisinde de son yazilan kazanir."""
    task_lab, call_lab = {}, {}
    for r in rows:
        if r.get("kind") != "label":
            continue
        if r.get("call_ids"):
            for cid in r["call_ids"]:
                call_lab[cid] = r["label"]
        elif r.get("task_id"):
            task_lab[r["task_id"]] = r["label"]
    return task_lab, call_lab


def label_of(call: dict, labels) -> str:
    """Cagrinin gecerli etiketi: once cagri duzeyi, yoksa gorev duzeyi, yoksa unknown."""
    task_lab, call_lab = labels
    return call_lab.get(call.get("id")) or task_lab.get(call.get("task_id")) or "unknown"


EVAL_MOD = 5   # cagri id'sinin ~%20'si DEGERLENDIRME setidir: egitime GIRMEZ (veri sizintisi olmasin)


def is_eval(call_id: str) -> bool:
    """Deterministik ayrim: ayni cagri her zaman ayni tarafta kalir (yeniden aktarimda degismez)."""
    try:
        return int(str(call_id), 16) % EVAL_MOD == 0
    except ValueError:
        return False


def eval_calls(path=None, purpose: Optional[str] = None) -> list:
    """Degerlendirme setindeki, 'good' etiketli, basarili cagrilar (ogretmen cevabi = referans)."""
    rows = list(_read(path))
    lab = _labels(rows)
    out = []
    for c in rows:
        if c.get("kind") != "call" or not c.get("ok") or not is_eval(c.get("id")):
            continue
        if label_of(c, lab) != "good" or not (c.get("response") or "").strip():
            continue
        if purpose and (c.get("purpose") or c["task"]) != purpose:
            continue
        out.append(c)
    return out


def stats(path=None) -> dict:
    rows = list(_read(path))
    lab = _labels(rows)
    calls = [r for r in rows if r.get("kind") == "call"]
    by_label = {"good": 0, "bad": 0, "unknown": 0}
    by_task = {}
    chars = 0
    failed = sum(1 for c in calls if not c.get("ok") or not (c.get("response") or "").strip())
    for c in calls:
        l = label_of(c, lab)
        by_label[l] = by_label.get(l, 0) + 1
        k = c.get("purpose") or c["task"]
        by_task[k] = by_task.get(k, 0) + 1
        chars += len(c.get("prompt", "")) + len(c.get("response", ""))
    son = calls[-RECENT_N:]           # güncel durum: eski kota kesintileri toplam oranı şişirir
    son_failed = sum(1 for c in son if not c.get("ok") or not (c.get("response") or "").strip())
    return {"calls": len(calls), "by_label": by_label, "by_task": by_task,
            "est_tokens": chars // 3, "failed": failed,
            "fail_rate": round(failed / len(calls), 3) if calls else 0.0,
            "recent_n": len(son), "recent_failed": son_failed,
            "recent_fail_rate": round(son_failed / len(son), 3) if son else 0.0}


RECENT_N = 50   # stats(): 'güncel' başarısız oranı son bu kadar çağrıdan
FAIL_KEEP_CHARS = 200   # başarısız çağrının prompt'undan saklanan kısım (tanı için)
MAX_PER_PROMPT = 2   # ayni (system+prompt) icin en fazla bu kadar FARKLI cevap egitime girer


def export_sft(out_path, path=None, include_unknown: bool = False, min_chars: int = 20,
               max_per_prompt: int = MAX_PER_PROMPT) -> int:
    """SFT jsonl: {"messages":[system?,user,assistant], "task", "purpose", "label"}. Satir sayisini dondurur.
    Tekrar ayiklama: birebir ayni (prompt, cevap) bir kez; ayni prompt'a en fazla `max_per_prompt` cevap
    (bir prompt yuzlerce kez tekrarlanip modeli o kaliba kilitlemesin)."""
    rows = list(_read(path))
    lab = _labels(rows)
    allowed = {"good"} | ({"unknown"} if include_unknown else set())
    seen_pairs, per_prompt = set(), {}
    n = 0
    with open(out_path, "w", encoding="utf-8") as f:
        for c in rows:
            if c.get("kind") != "call" or not c.get("ok"):
                continue
            l = label_of(c, lab)
            resp = (c.get("response") or "").strip()
            if l not in allowed or len(resp) < min_chars or not (c.get("prompt") or "").strip():
                continue
            # Ogretmen hatasi / kota mesaji egitime girmez
            low = resp.lower()
            if any(x in low for x in ("kullanım sınırına ulaşıldı", "rate limit", "sunucu meşgul",
                                       "usage limit", "429", "empty response")) and len(resp) < 200:
                continue
            if is_eval(c.get("id")):      # degerlendirme seti egitime girmez
                continue
            pk = (c.get("system") or "") + "\x00" + c["prompt"]
            if (pk, resp) in seen_pairs or per_prompt.get(pk, 0) >= max_per_prompt:
                continue
            seen_pairs.add((pk, resp))
            per_prompt[pk] = per_prompt.get(pk, 0) + 1
            msgs = []
            if c.get("system"):
                msgs.append({"role": "system", "content": c["system"]})
            msgs.append({"role": "user", "content": c["prompt"]})
            msgs.append({"role": "assistant", "content": resp})
            f.write(json.dumps({"messages": msgs, "task": c["task"],
                                "purpose": c.get("purpose") or c["task"], "label": l},
                               ensure_ascii=False) + "\n")
            n += 1
    return n


def progress(path=None, target: int = 200, width: int = 30) -> str:
    """Egitime hazirlik cubugu. Olculen: tekrarlar ayiklandiktan sonra egitime GERCEKTEN girecek
    satir sayisi (export_sft), ham 'good' sayisi degil. target = agent.selftrain.MIN_TRAIN."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        usable = export_sft(os.path.join(d, "p.jsonl"), path)
    st = stats(path)
    frac = min(1.0, usable / target) if target else 1.0
    fill = int(round(frac * width))
    bar = "█" * fill + "░" * (width - fill)
    durum = "HAZIR - egitim baslatilabilir" if usable >= target else f"{target - usable} satir daha lazim"
    return (f"[{bar}] {usable}/{target} (%{int(frac * 100)})  {durum}\n"
            f"  toplam cagri {st['calls']} | good {st['by_label']['good']} | bad {st['by_label']['bad']} "
            f"| etiketsiz {st['by_label']['unknown']}\n"
            f"  basarisiz/bos cagri {st['failed']} (%{int(st['fail_rate'] * 100)})"
            + ("  <- kota/hata: egitime girmez" if st["fail_rate"] >= 0.5 else "")
            + f"\n  guncel (son {st['recent_n']} cagri): {st['recent_failed']} basarisiz (%{int(st['recent_fail_rate'] * 100)})")


def compact_file(path=None) -> tuple:
    """Başarısız/boş çağrı satırlarını yerinde sıkıştırır (system'i at, prompt'u kısalt, response boş).
    Eğitime girenler (ok + içerik) ve etiket satırları DOKUNULMAZ. Yeniden çalıştırmak zararsız.
    Dönüş: (önceki_bayt, sonraki_bayt)."""
    p = Path(path) if path else get_store().file
    if not p.exists():
        return 0, 0
    before = p.stat().st_size
    out = []
    for r in _read(p):
        if r.get("kind") == "call" and not r.get("compact") and not (r.get("response") or "").strip():
            r.update(system="", prompt=(r.get("prompt") or "")[:FAIL_KEEP_CHARS], response="", compact=True,
                     err=r.get("err") or ("bos_yanit" if r.get("ok") else "bilinmeyen"))
        out.append(json.dumps(r, ensure_ascii=False))
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text("\n".join(out) + ("\n" if out else ""), encoding="utf-8")
    os.replace(tmp, p)
    return before, p.stat().st_size


def streak(path=None, since: float = 0) -> int:
    """Dosyanın SONUNDAKİ ardışık başarısız/boş çağrı sayısı (yalnız ts >= since olanlar).
    Batch koşusu bunu kota bitti sinyali olarak kullanır; since = koşu başlangıcı."""
    n = 0
    for r in reversed(list(_read(path))):
        if r.get("kind") != "call" or float(r.get("ts", 0)) < since:
            continue
        if r.get("ok") and (r.get("response") or "").strip():
            break
        n += 1
    return n


if __name__ == "__main__":
    a = sys.argv[1:]
    if a[:1] == ["progress"]:
        print(progress())
    elif a[:1] == ["compact"]:
        b, af = compact_file()
        print(f"sikistirildi: {b} -> {af} bayt")
    elif a[:1] == ["streak"]:
        print(streak(since=float(a[a.index("--since") + 1]) if "--since" in a else 0))
    elif a[:1] == ["stats"]:
        print(json.dumps(stats(), ensure_ascii=False, indent=2))
    elif a[:1] == ["export"] and len(a) >= 2:
        mc = int(a[a.index("--min-chars") + 1]) if "--min-chars" in a else 20
        print(export_sft(a[1], include_unknown="--include-unknown" in a, min_chars=mc), "satir")
    else:
        print("kullanim: python -m tools.distill progress | stats | export out.jsonl [--include-unknown] [--min-chars N]")
