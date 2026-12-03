#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Gerçek yürütme izleyici — beyin short videosu için "canlı kod" verisi.

sys.settrace ile deponun KENDİ .py dosyalarında yürütülen her satırı kaydeder:
zaman damgası, dosya, satır no, o satırın kaçıncı kez çalıştığı (döngü sayacı).
Prompt/yanıt METNİ ya da local değişken DEĞERLERİ asla kaydedilmez — yalnız
kaynak kod satırları ve akış. Çıktı beyin.json'a exec dizisi olarak gömülür;
sayfa bunu stage zaman çizelgesiyle senkron satır satır oynatır.

Kullanım:
  # 1) kod içinden (bağlam yöneticisi)
  from tools.tracer import Tracer
  with Tracer() as tr:
      agent.run("merhaba")
  tr.attach("reports/beyin.json")          # beyin.json["exec"] = {...}

  # 2) CLI — bir modülü/scripti izleyip JSON döndür
  python -I tools/tracer.py -m agent.loop  --out reports/exec.json
  python -I tools/tracer.py bir_script.py  --out reports/exec.json
"""
import argparse
import json
import runpy
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # depo kökü
_SKIP_DIRS = ("__pycache__", "tests", ".git", "node_modules", "reports")
_SELF = Path(__file__).resolve()


def _rel(fn: str):
    """Dosya depo içindeyse ve izlenmesi gerekiyorsa göreli yolu, değilse None."""
    try:
        p = Path(fn).resolve()
    except (OSError, ValueError):
        return None
    if p == _SELF:
        return None
    try:
        r = p.relative_to(ROOT)
    except ValueError:
        return None                                    # depo dışı (site-packages vb.)
    parts = r.parts
    if any(d in parts for d in _SKIP_DIRS) or r.suffix != ".py":
        return None
    return r.as_posix()


class Tracer:
    """Depo içi satır yürütmelerini kaydeden hafif, bağımlılıksız izleyici.

    cap: en fazla olay sayısı (json/token tedbiri; aşılınca kayıt durur, koşu sürer).
    include: yalnız bu alt-yolların altındaki dosyaları izle (ör. ("agent", "tools")).
    """

    def __init__(self, cap: int = 40_000, include=None):
        self.cap = cap
        self.include = tuple(include) if include else None
        self._files: dict[str, int] = {}               # rel -> index
        self._src: list[list[str]] = []                # index -> kaynak satırları
        self._hits: dict[tuple[int, int], int] = {}    # (fi, ln) -> kaç kez
        self.events: list[list[int]] = []              # [t_ms, fi, ln, hit]
        self._t0 = 0.0
        self._prev = None
        self._on = False

    def _fi(self, rel: str):
        i = self._files.get(rel)
        if i is None:
            i = len(self._src)
            self._files[rel] = i
            try:
                txt = (ROOT / rel).read_text(encoding="utf-8").split("\n")
            except (OSError, UnicodeDecodeError):
                txt = []
            self._src.append([l.rstrip()[:160] for l in txt])
        return i

    def _trace(self, frame, event, arg):
        if event == "call":
            rel = _rel(frame.f_code.co_filename)
            if rel is None:
                return None                            # bu çerçeveyi hiç izleme
            if self.include and not rel.startswith(self.include):
                return None
            return self._local
        return self._local if event == "call" else None

    def _local(self, frame, event, arg):
        if event != "line" or len(self.events) >= self.cap:
            return self._local
        rel = _rel(frame.f_code.co_filename)
        if rel is None:
            return self._local
        if self.include and not rel.startswith(self.include):
            return self._local
        fi = self._fi(rel)
        ln = frame.f_lineno
        h = self._hits.get((fi, ln), 0) + 1
        self._hits[(fi, ln)] = h
        self.events.append([int((time.perf_counter() - self._t0) * 1000), fi, ln, h])
        return self._local

    def __enter__(self):
        self._t0 = time.perf_counter()
        self._prev = sys.gettrace()
        self._on = True
        sys.settrace(self._trace)
        return self

    def __exit__(self, *exc):
        sys.settrace(self._prev)
        self._on = False
        return False

    def data(self):
        """beyin.json["exec"] için kompakt sözlük. files_order + satır kaynakları + olaylar."""
        order = sorted(self._files, key=self._files.get)
        loops = sorted(((fi, ln) for (fi, ln), h in self._hits.items() if h > 1),
                       key=lambda k: self._hits[k], reverse=True)
        return {
            "files": order,                            # index -> rel yol
            "src": self._src,                          # index -> [satırlar]
            "ev": self.events,                         # [t_ms, fi, ln, hit]
            "n": len(self.events),
            "dur_ms": self.events[-1][0] if self.events else 0,
            "loops": [{"f": order[fi], "ln": ln, "hits": self._hits[(fi, ln)]}
                      for fi, ln in loops[:20]],       # en sık dönen satırlar
        }

    def attach(self, beyin_json_path):
        """beyin.json'u oku, exec alanını ekleyip geri yaz (yoksa oluşturur)."""
        p = Path(beyin_json_path)
        obj = {}
        if p.exists():
            try:
                obj = json.loads(p.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                obj = {}
        obj["exec"] = self.data()
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(obj, ensure_ascii=False), encoding="utf-8")
        return p


def _cli(argv=None):
    ap = argparse.ArgumentParser(description="Depo içi yürütmeyi izle, exec JSON üret.")
    ap.add_argument("target", nargs="?", help="izlenecek .py script yolu")
    ap.add_argument("-m", "--module", help="izlenecek modül (ör. agent.loop)")
    ap.add_argument("--out", default="reports/exec.json", help="çıktı json")
    ap.add_argument("--attach", help="varsa bu beyin.json'a exec olarak göm")
    ap.add_argument("--cap", type=int, default=40_000)
    ap.add_argument("--include", help="virgüllü alt-yol filtresi, ör: agent,tools")
    a = ap.parse_args(argv)
    inc = tuple(a.include.split(",")) if a.include else None
    sys.argv = [a.target or a.module or "trace"]
    tr = Tracer(cap=a.cap, include=inc)
    with tr:
        if a.module:
            runpy.run_module(a.module, run_name="__main__", alter_sys=True)
        elif a.target:
            runpy.run_path(a.target, run_name="__main__")
        else:
            ap.error("target ya da -m gerekli")
    if a.attach:
        p = tr.attach(a.attach)
    else:
        p = Path(a.out)
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(json.dumps(tr.data(), ensure_ascii=False), encoding="utf-8")
    d = tr.data()
    print(f"izlendi: {d['n']} satır, {len(d['files'])} dosya, {d['dur_ms']} ms, "
          f"döngü satırı: {len(d['loops'])} -> {p}")


if __name__ == "__main__":
    _cli()
