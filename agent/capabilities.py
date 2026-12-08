# -*- coding: utf-8 -*-
"""Canlı yetenek envanteri + öz-denetim.

Ajan YETENEKLERİNİN farkında mı, bunlar gerçekten kablolu mu? Burada ölçülür:
  inventory()  -> canlı sayılar (skill, kod grafı, gözlem, strateji, araçlar)
  awareness()  -> prompt'a giren KISA 'yeteneklerim' bloğu (ana motor bunu görür)
  selfcheck()  -> her yeteneğin bağlı/çalışır olduğunu sınar (CI + /yetenek)
  python -m agent.capabilities   -> rapor; kırmızı varsa çıkış kodu 1
"""
from __future__ import annotations

import inspect
import sys
import tempfile
from pathlib import Path

from config import CONFIG


def _skills() -> list:
    try:
        from agent import skillbook
        return skillbook._usable()
    except Exception:
        return []


def inventory() -> dict:
    inv = {"skills": [(m.get("name", ""), m.get("description", "")) for m in _skills()],
           "codemap": (CONFIG.base_dir / "CODEMAP.md").exists(), "obs": 0, "strategy": 0, "tools": []}
    try:
        from agent.obsstore import get_store
        inv["obs"] = get_store().count()
    except Exception:
        pass
    try:
        from agent.strategy_memory import get_strategy
        inv["strategy"] = len(get_strategy().data.get("strategies", []))
    except Exception:
        pass
    try:
        from tools.registry import get_registry
        inv["tools"] = sorted(t["name"] for t in get_registry().list_tools(respect_toolsets=False))
    except Exception:
        pass
    return inv


def awareness(max_chars: int = 520) -> str:
    """Ana motorun (MethodRunner) prompt'una giren kısa, canlı yetenek özeti. Boşsa ''."""
    inv = inventory()
    names = [n for n, _ in inv["skills"] if n]
    lines = ["## YETENEKLERİM (canlı)"]
    if names:
        lines.append(f"- skill ({len(names)}): " + ", ".join(names)
                     + " — ilgili görevde otomatik yüklenir; elle: load_skill(ad)")
    if inv["codemap"]:
        lines.append("- kod haritası hazır (CODEMAP.md): dosyaları kör okuma, önce haritaya bak")
    lines.append(f"- geçmiş gözlem: {inv['obs']} kayıt (search_memory) · strateji: {inv['strategy']} yöntem")
    text = "\n".join(lines)
    if len(text) > max_chars:
        text = text[: max_chars - 1].rstrip(",: ") + "…"
    return text if len(lines) > 1 else ""


def _probe_for(name: str, tags: str) -> str:
    """Skill'in KENDİ etiketinden Türkçe ekli bir sorgu üret (eşleşme + köklemeyi sınar).
    Jenerik dolgu (ile ilgili yardım…) YOK: kütüphane büyüyünce o kelimeler uzun-açıklamalı
    skill'lere n-gram gürültüsü verip ilgili skill'i alt sıraya itiyordu; sadece köklenen etiket."""
    words = [w.strip() for w in (tags or "").split(",") if len(w.strip()) >= 5] or [name.split("-")[0]]
    return f"{words[0]}ları"


def selfcheck() -> list:
    """[(ad, ok, ayrıntı)] — kırmızı satır = bir yetenek programa bağlı değil/bozuk."""
    rows = []

    def add(name, ok, detail=""):
        rows.append((name, bool(ok), detail))

    try:
        from agent import skillbook as _sb
        junk = [m.get("name", "?") for m in _sb._skills() if _sb.is_junk(m)]
    except Exception:
        junk = []
    add("skill_kalitesi", not junk, ("değersiz oto-skill (sil): " + ", ".join(junk)) if junk else "çöp skill yok")

    sk = _skills()
    bad = [m.get("name", "?") for m in sk if not m.get("description") or not m.get("tags") or not m.get("body")]
    add("skill_dizini", sk and not bad, f"{len(sk)} skill" + (f"; eksik meta/gövde: {bad}" if bad else ""))

    try:
        from agent import skillbook
        miss = [m["name"] for m in sk
                if m["name"] not in skillbook.match(_probe_for(m["name"], m.get("tags", "")), k=3)]
        add("skill_eslesme", sk and not miss, "eşleşmeyen: " + ", ".join(miss) if miss else "hepsi kendi etiketiyle bulunur")
    except Exception as e:
        add("skill_eslesme", False, str(e)[:120])

    try:
        from tools.registry import get_registry
        names = {t["name"] for t in get_registry().list_tools(respect_toolsets=False)}
        need = {"load_skill", "save_skill", "list_skills", "search_memory"}
        add("araclar_kayitli", need <= names, "eksik: " + ", ".join(sorted(need - names)) if need - names else "load/save/list_skills + search_memory")
    except Exception as e:
        add("araclar_kayitli", False, str(e)[:120])

    try:
        from agent import context_pack
        context_pack.reset_stats()
        probe = _probe_for(sk[0]["name"], sk[0].get("tags", "")) if sk else "dosya ara"
        txt = context_pack.for_task(probe, budget_chars=4000)
        add("baglam_paketi", "YETENEKLERİM" in txt and (not sk or "AKTİF SKILL" in txt),
            f"{len(txt)} karakter; skill+yetenek bloğu " + ("var" if "AKTİF SKILL" in txt else "YOK"))
        fails = {k: v for k, v in context_pack.stats().items() if v}
        add("sessiz_hata_yok", not fails, f"sessizce yutulan hata: {fails}" if fails else "0")
    except Exception as e:
        add("baglam_paketi", False, str(e)[:120])

    try:
        from agent.obsstore import ObsStore
        with tempfile.TemporaryDirectory() as td:
            st = ObsStore(str(Path(td) / "o.db"))
            st.record("probe", "kapasite probu denetim", "d", "t")
            hit = st.search("kapasite denetim", k=3)
            st.close()
        add("gozlem_gidis_donus", bool(hit), f"{len(hit)} isabet")
    except Exception as e:
        add("gozlem_gidis_donus", False, str(e)[:120])

    try:
        from agent import codegraph as cg
        g = cg.prompt_context("loop", budget_chars=600)
        add("kod_grafi", (CONFIG.base_dir / "CODEMAP.md").exists() and "kod grafı yok" not in g,
            f"{len(g)} karakter özet")
    except Exception as e:
        add("kod_grafi", False, str(e)[:120])

    try:
        from agent.method import MethodRunner
        src = inspect.getsource(MethodRunner.__init__)
        add("method_kablolu", "context_pack" in src, "MethodRunner bağlam paketini yüklüyor")
    except Exception as e:
        add("method_kablolu", False, str(e)[:120])

    try:
        from agent.loop import AgentLoop
        add("loop_kablolu",
            hasattr(AgentLoop, "_distill_close_if_open") and "skillbook" in inspect.getsource(AgentLoop._system_prompt),
            "sistem promptu skill indeksi + damıtma kapanışı")
    except Exception as e:
        add("loop_kablolu", False, str(e)[:120])
    return rows


def format_report(rows) -> str:
    out = ["## YETENEK ÖZ-DENETİMİ"]
    for name, ok, detail in rows:
        out.append(f"{'✓' if ok else '✗'} {name}: {detail}")
    return "\n".join(out)


def main(argv=None) -> int:
    rows = selfcheck()
    print(format_report(rows))
    print()
    print(awareness() or "(yetenek bloğu boş)")
    return 0 if all(ok for _, ok, _ in rows) else 1


if __name__ == "__main__":
    sys.exit(main())
