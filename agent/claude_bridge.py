"""Claude köprüsü: ajan, LLM hatasında git üzerinden Claude'a (sohbetteki Claude) soru sorar.

Akış (hepsi claude/continue dalında, redakte):
  ajan  -> live/claude_inbox.jsonl  {id, ts, task_type, system, prompt}   (son 20 satır)
  Claude -> live/claude_outbox.jsonl {id, ts, text}                        (tools/claude_watch.py)
Claude "bağlı" mı? Claude, `claude-presence` etiketini (tag) her ~40 sn ileri alır; etiketin commit
zamanı TTL (varsayılan 120 sn) içindeyse bağlıdır. Bağlı değilse köprü ANINDA hata verir ve
FailoverClient zincirde sıradaki yedeğe (claude CLI -> evren) geçer. Kapat: LOS_FALLBACK_BRIDGE=0."""
import json
import os
import time
import uuid

from agent.client import DeepSeekError

INBOX = "live/claude_inbox.jsonl"
OUTBOX = "live/claude_outbox.jsonl"
TAG = "claude-presence"
KEEP = 20
MAX_PROMPT = 20000
MAX_SYSTEM = 6000


class ClaudeBridgeError(DeepSeekError):
    pass


def _ls():
    from agent import livesync
    return livesync


def _num(env, default):
    try:
        return float(os.environ.get(env, default))
    except ValueError:
        return float(default)


def presence_age():
    """Claude'un son nabzından beri geçen sn; bilinmiyorsa None."""
    g = _ls()._git
    if g("fetch", "-q", "--force", "origin", f"+refs/tags/{TAG}:refs/tags/{TAG}",
         auth=True, timeout=30).returncode != 0:
        return None
    try:
        return time.time() - int(g("log", "-1", "--format=%ct", TAG).stdout.strip())
    except ValueError:
        return None


def _remote_outbox():
    ls = _ls()
    if ls._git("fetch", "-q", "--force", "origin", f"+{ls.BRANCH}:refs/bridge/head",
               auth=True, timeout=40).returncode != 0:
        return []
    out = ls._git("show", f"refs/bridge/head:{OUTBOX}").stdout
    rows = []
    for ln in out.splitlines():
        try:
            rows.append(json.loads(ln))
        except ValueError:
            pass
    return rows


def _append_inbox(row) -> bool:
    ls = _ls()
    p = ls._root() / INBOX
    p.parent.mkdir(parents=True, exist_ok=True)
    try:
        lines = [x for x in p.read_text(encoding="utf-8").splitlines() if x.strip()]
    except OSError:
        lines = []
    lines.append(json.dumps(row, ensure_ascii=False))
    p.write_text("\n".join(lines[-KEEP:]) + "\n", encoding="utf-8")
    ls._git("add", INBOX)
    ls._git("commit", "-q", "-m", f"bridge: soru {row['id']}", "--", INBOX)
    return ls._push()


class ClaudeBridgeClient:
    """complete() = soruyu git'e yaz, Claude'un cevabını (outbox) bekle. Yoksa/gecikirse hata."""

    def __init__(self):
        self.session_id = "claude-bridge"
        self.model = "claude-bridge"
        self.timeout = _num("LOS_BRIDGE_TIMEOUT", 150)
        self.poll = _num("LOS_BRIDGE_POLL", 6)
        self.ttl = _num("LOS_BRIDGE_PRESENCE_TTL", 120)

    def create_session(self):
        return self.session_id

    def complete(self, prompt, system_prompt="", parent_id=None, task_type="chat"):
        age = presence_age()
        if age is None or age > self.ttl:
            raise ClaudeBridgeError("Claude şu an bağlı değil")
        ls = _ls()
        rid = uuid.uuid4().hex[:10]
        row = {"id": rid, "ts": int(time.time()), "task_type": task_type,
               "system": ls._redact((system_prompt or "")[:MAX_SYSTEM]),
               "prompt": ls._redact((prompt or "")[-MAX_PROMPT:])}
        if not _append_inbox(row):
            raise ClaudeBridgeError("soru git'e gönderilemedi")
        deadline = time.time() + self.timeout
        while time.time() < deadline:
            time.sleep(self.poll)
            for r in _remote_outbox():
                if r.get("id") == rid:
                    txt = (r.get("text") or "").strip()
                    if not txt:
                        raise ClaudeBridgeError("Claude boş yanıt verdi")
                    yield txt
                    return
        raise ClaudeBridgeError("Claude zamanında yanıtlamadı")
