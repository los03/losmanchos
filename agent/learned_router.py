# -*- coding: utf-8 -*-
"""Öğrenme-katmanı-önce yönlendirme: LLM'i olabildiğince AZ kullan.

Vizyon: "günün sonunda kendi öğrenme katmanımız LLM'in yerini alsın." Bir görev
geldiğinde ÖNCE öğrenilmiş stratejilere bak; görev geçmişte çözülene ÇOK benziyorsa
(yüksek eşik), o işe yarayan komutları LLM'e hiç sormadan DOĞRUDAN çalıştır.
Komutlar yine executor'dan (güvenlik zemini) geçer. Zayıf eşleşmede None döner →
normal LLM yolu. Böylece tekrar eden işlerde LLM kullanımı zamanla azalır.

Sadece stdlib + strategy_memory.
"""
import re

_STOP = {"için", "bir", "ile", "olan", "yap", "ve", "bu", "şu", "da", "de",
         "the", "a", "to", "of", "http", "https", "www"}


def _words(s: str) -> set:
    return {w for w in re.findall(r"[a-zA-Z0-9ğüşıöçĞÜŞİÖÇ.]{3,}", (s or "").lower())
            if w not in _STOP}


def match_score(task: str, past_task: str) -> float:
    """Görev ne kadar benziyor? Hedef belirteci (nokta içeren token: domain/dosya)
    HARİÇ — çünkü genelleme tam da hedef farklıyken gerekir; yapı benzerliğine bak."""
    tw = {w for w in _words(task) if "." not in w}
    pw = {w for w in _words(past_task) if "." not in w}
    if not tw or not pw:
        return 0.0
    return len(tw & pw) / len(tw)


_ERR_SIG = re.compile(
    r"(: No such file or directory|: command not found|: Permission denied|"
    r"^Traceback \(most recent call last\):)", re.M)


def _output_looks_failed(output: str) -> bool:
    """Çıkış kodu 0 olsa bile çıktı açık bir kabuk hatası basıyorsa True
    (örn. `find yok | wc -l` -> 'No such file or directory' + '0', exit 0).
    Yalnız net imzalar; True -> öğrenme/tek-atış bunu BAŞARI saymaz."""
    return bool(_ERR_SIG.search(output or ""))


def _needs_tool_path(task: str) -> bool:
    """MCP/registry aracı isteyen görev kabuk komutu olarak ezberlenip tekrarlanamaz
    (geçmiş kabuk çözümü 'araç yok' yazıp exit 0 verebilir) -> öğrenilen katmanı atla."""
    return bool(re.search(r"\bmcp[_\s]|\bmcp\b|/mcp\b", (task or "").lower()))


def find_learned_solution(task: str, min_score: float = 0.7):
    """Görev yüksek güvenle (>=min_score) geçmiş bir stratejiyle eşleşiyorsa
    {commands, past_task, score, uses} döndür; yoksa None (→ LLM yoluna git)."""
    if _needs_tool_path(task):
        return None
    try:
        from agent.strategy_memory import get_strategy
        strategies = get_strategy().data.get("strategies", [])
    except Exception:
        return None
    best, best_score = None, 0.0
    for s in strategies:
        cmds = s.get("commands") or []
        if not cmds:
            continue
        if s.get("fails", 0) >= 2:      # güvenilmez (replay'de 2+ kez başarısız) -> atla
            continue
        sc = match_score(task, s.get("task", ""))
        if sc > best_score:
            best, best_score = s, sc
    if best and best_score >= min_score:
        _cmds = generalize(best.get("commands", [])[:6], best.get("task", ""), task)
        return {"commands": _cmds,
                "past_task": best.get("task", ""),
                "score": round(best_score, 2),
                "uses": best.get("uses", 1),
                "generalized": _cmds != best.get("commands", [])[:6]}
    return None


def _stats_file():
    from config import CONFIG
    return CONFIG.state_dir / "llm_stats.json"


def record(llm_free: bool):
    """Bir görev LLM'siz mi (öğrenilen katman) yoksa LLM ile mi çözüldü — say."""
    import json
    f = _stats_file()
    try:
        d = json.loads(f.read_text(encoding="utf-8"))
    except Exception:
        d = {"llm_free": 0, "llm_used": 0}
    d["llm_free" if llm_free else "llm_used"] = d.get("llm_free" if llm_free else "llm_used", 0) + 1
    try:
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d), encoding="utf-8")
    except Exception:
        pass


def stats_summary() -> str:
    import json
    try:
        d = json.loads(_stats_file().read_text(encoding="utf-8"))
    except Exception:
        return ""
    free, used = d.get("llm_free", 0), d.get("llm_used", 0)
    tot = free + used
    if not tot:
        return ""
    return f"⚡ LLM'siz çözülen: {free}/{tot} görev (%{int(100*free/tot)})"


_TARGET_RE = re.compile(r"(https?://[^\s]+|[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}(?:/\S*)?)")


def _target_of(text: str):
    """Metindeki hedef belirteci (URL/domain/yol) — genelleme için."""
    m = _TARGET_RE.search(text or "")
    return m.group(1).rstrip(".,;)") if m else None


def _single_number(text: str):
    """Metinde TAM bir sayı varsa onu döndür (yoksa/çok sayıdaysa None)."""
    nums = re.findall(r"(?<![\w.])(\d{1,6})(?![\w.])", text or "")
    return nums[0] if len(nums) == 1 else None


def generalize(commands: list, past_task: str, new_task: str) -> list:
    """Öğrenilen komutları YENİ göreve uyarla (çok-parametreli, KORUMACI):
    1) Hedef belirteci (URL/domain/yol) geçmiş→yeni değiştirilir.
    2) Her iki görevde de TEK ve FARKLI bir sayı varsa (port/adet), o da uyarlanır —
       ama yalnızca o sayı komutlarda birebir geçiyorsa (yanlış ikame olmasın).
    Emin olunmayan hiçbir şey değiştirilmez → birebir kalır."""
    out = list(commands)
    old_t, new_t = _target_of(past_task), _target_of(new_task)
    if old_t and new_t and old_t != new_t:
        out = [c.replace(old_t, new_t) for c in out]
    on, nn = _single_number(past_task), _single_number(new_task)
    if on and nn and on != nn and any(re.search(rf"(?<![\w.]){re.escape(on)}(?![\w.])", c) for c in out):
        out = [re.sub(rf"(?<![\w.]){re.escape(on)}(?![\w.])", nn, c) for c in out]
    return out


def record_outcome(past_task: str, ok: bool):
    """Öğrenilen bir çözümün replay sonucu: başarısızsa 'fails'++ (2'de güvenilmez),
    başarılıysa sıfırla. Böylece bozulan önbellek kendini eler."""
    try:
        from agent.strategy_memory import get_strategy
        sm = get_strategy()
        for s in sm.data.get("strategies", []):
            if s.get("task") == past_task:
                if ok:
                    s["fails"] = 0
                else:
                    s["fails"] = s.get("fails", 0) + 1
                sm._save()
                return
    except Exception:
        pass
