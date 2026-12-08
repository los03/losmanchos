"""Beyin sohbeti isteğini GitHub Actions'ta (ask.yml -> tam ajan) çalıştırır; sonucu döndürür.

Kullanıcı kararı (2026-12-05): "sunucu ya da web, tüm istekler GitHub Actions'ta çalışsın".
Gerekçe: yerelde (Termux) DeepSeek kotası boş olabilir; Actions'ta çalışan LLM sırları var
(DEEPSEEK_TOKEN + EVREN/LOS_OPENAI_API_KEY). Böylece beyin, elinde çalışan beyin olan tek
yerde (Actions) düşünür; sonuç sohbete döner.

Akış: /ask -> dispatch(ask.yml, {q,id}) -> Actions tam ajanı çalıştırır (scripts/ask_once)
-> yanıtı `ask-results` dalındaki live/ask/<id>.json'a push eder (kod dalları kirlenmez)
-> burada o dosya poll edilir, geldiğinde sohbete yazılır.

Token yalnız livesync.token() / GH_TOKEN'dan; URL'ye/loga yazılmaz. Dispatch yetkisi yoksa
veya zaman aşımında ('fail', sebep) döner ve çağıran YEREL ajana düşer (asla 'yapamam' değil).
"""
from __future__ import annotations

import base64
import json
import os
import time
import uuid

REPO = os.environ.get("LOS_REPO", "los03/losmanchos")
WF = "ask.yml"
RESULT_BRANCH = "ask-results"
API = "https://api.github.com"


def _token() -> str:
    try:
        from agent import livesync
        t = livesync.token()
        if t:
            return t
    except Exception:  # noqa: BLE001
        pass
    return os.environ.get("GH_TOKEN") or os.environ.get("GITHUB_TOKEN") or ""


def enabled() -> bool:
    """Açık opt-in: LOS_ASK_ACTIONS=1 (webterm sunucusu main()'de varsayılan AÇIK yapar —
    kullanıcının 'her istek Actions'ta' kararı; kapat: LOS_ASK_ACTIONS=0). Yalnız içe aktarım/
    test gibi main() çalışmayan yerlerde KAPALI (yanlışlıkla gerçek dispatch olmasın). Token
    yoksa (dispatch edilemez) yine kapalı -> yerel yol."""
    return os.environ.get("LOS_ASK_ACTIONS", "0") == "1" and bool(_token())


def _ref() -> str:
    return os.environ.get("LOS_ASK_REF", "claude/continue")


def _client(timeout: float = 20.0):
    import httpx
    return httpx.Client(
        timeout=timeout,
        headers={
            "Authorization": "Bearer " + _token(),
            "Accept": "application/vnd.github+json",
            "X-GitHub-Api-Version": "2022-11-28",
            "User-Agent": "losmanchos-beyin",
        },
    )


def dispatch(q: str, aid: str, ref: str | None = None):
    """ask.yml'yi tetikle. (ok, hata_metni)."""
    with _client() as c:
        r = c.post(
            f"{API}/repos/{REPO}/actions/workflows/{WF}/dispatches",
            json={"ref": ref or _ref(), "inputs": {"q": q[:4000], "id": aid}},
        )
    if r.status_code in (201, 204):
        return True, ""
    return False, "HTTP %s %s" % (r.status_code, (r.text or "")[:160])


def fetch_result(aid: str):
    """ask-results dalında live/ask/<aid>.json varsa {'text':...} döndür; yoksa None."""
    path = "live/ask/%s.json" % aid
    try:
        with _client() as c:
            r = c.get(f"{API}/repos/{REPO}/contents/{path}", params={"ref": RESULT_BRANCH})
        if r.status_code != 200:
            return None
        raw = base64.b64decode(r.json().get("content", "")).decode("utf-8", "replace")
        return json.loads(raw)
    except Exception:  # noqa: BLE001
        return None


def run(q: str, timeout: float = 300.0, poll: float = 6.0):
    """Generator. Yield: ('s', durum) çalışırken; ('ok', yanıt) başarıda; ('fail', sebep)
    dispatch edilemez/zaman aşımında (çağıran YEREL ajana düşsün)."""
    tok = _token()
    if not tok:
        yield "fail", "GH token yok (dispatch edilemez)"
        return
    aid = uuid.uuid4().hex[:12]
    ok, err = dispatch(q, aid)
    if not ok:
        yield "fail", "dispatch başarısız: " + err
        return
    yield "s", "⚙ GitHub Actions tetiklendi (#%s) — ajan orada çalışıyor…" % aid
    t0 = time.time()
    while time.time() - t0 < timeout:
        time.sleep(poll)
        res = fetch_result(aid)
        if res is not None:
            yield "s", "✓ Actions sonucu geldi (%.0f sn)" % (time.time() - t0)
            yield "ok", (res.get("text") or "(boş yanıt)")
            return
        yield "s", "… Actions çalışıyor (%.0f sn)" % (time.time() - t0)
    yield "fail", "Actions zaman aşımı (%ds)" % int(timeout)
