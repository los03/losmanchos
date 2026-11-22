import json
import os
import time
from typing import Iterator, Optional

CHAT_MODEL = "deepseek-chat"
REASONER_MODEL = "deepseek-reasoner"


def pick_model(task_type: str) -> str:
    return {
        "chat": CHAT_MODEL,
        "plan": REASONER_MODEL,
        "command": CHAT_MODEL,
        "debug": REASONER_MODEL,
        "reflect": REASONER_MODEL,
    }.get(task_type, CHAT_MODEL)


# ---------------------------------------------------------------------------
# Backend secimi: gorev turu -> "deepseek" | "local"   (state/routing.json)
# {"intent": "local", "chat": "local", "*": "deepseek"}   ('*' = belirtilmeyen turler)
# Anahtar once cagri AMACI (agent.purpose: intent, plan_steps...), amac etiketsizse task_type.
# Dosya yoksa/bozuksa HER SEY DeepSeek'e gider (davranis degismez).
# Yerel model hata verirse ya da bos donerse o cagri DeepSeek'e duser (fallback).
# ---------------------------------------------------------------------------
def routes_path():
    from config import CONFIG
    return CONFIG.state_dir / "routing.json"


def load_routes(path=None) -> dict:
    p = path or routes_path()
    try:
        d = json.loads(open(p, encoding="utf-8").read())
    except (OSError, ValueError):
        return {}
    if not isinstance(d, dict):
        return {}
    return {str(k): v for k, v in d.items() if v in ("local", "deepseek")}


def save_routes(routes: dict, path=None) -> None:
    p = path or routes_path()
    p.parent.mkdir(parents=True, exist_ok=True)
    tmp = p.with_name(p.name + ".tmp")
    tmp.write_text(json.dumps(routes, ensure_ascii=False, indent=2), encoding="utf-8")
    os.replace(tmp, p)


class RoutedClient:
    """DeepSeekClient'in yerine gecer; gorev turune gore yerel modele ya da DeepSeek'e gonderir.
    Bilinmeyen ozellik/atamalar (session_id, create_session...) DeepSeek istemcisine gecer."""

    _OWN = ("remote", "local", "routes", "stats", "on_info")

    def __init__(self, remote, local, routes: dict, on_info=None):
        object.__setattr__(self, "remote", remote)
        object.__setattr__(self, "local", local)
        object.__setattr__(self, "routes", dict(routes))
        object.__setattr__(self, "stats", {})        # gorev turu -> {"local":n,"fallback":n,"remote":n}
        object.__setattr__(self, "on_info", on_info)

    def __getattr__(self, name):
        return getattr(self.remote, name)

    def __setattr__(self, name, value):
        if name in self._OWN:
            object.__setattr__(self, name, value)
        else:
            setattr(self.remote, name, value)

    def backend_for(self, task_type: str) -> str:
        from agent.purpose import current
        key = current(task_type)
        return self.routes.get(key) or self.routes.get(task_type) or self.routes.get("*") or "deepseek"

    def _count(self, task_type: str, key: str) -> None:
        from agent.purpose import current
        d = self.stats.setdefault(current(task_type), {"local": 0, "fallback": 0, "remote": 0})
        d[key] += 1

    def complete(self, prompt: str, system_prompt: str = "", parent_id: Optional[int] = None,
                 task_type: str = "chat") -> Iterator[str]:
        if self.backend_for(task_type) != "local":
            self._count(task_type, "remote")
            yield from self.remote.complete(prompt, system_prompt=system_prompt,
                                            parent_id=parent_id, task_type=task_type)
            return
        yielded = False
        try:
            for chunk in self.local.complete(prompt, system_prompt=system_prompt,
                                             parent_id=parent_id, task_type=task_type):
                yielded = True
                yield chunk
            if yielded:
                self._count(task_type, "local")
                return
            reason = "bos cevap"
        except Exception as e:
            if yielded:      # yarim metin gitti: temiz yeniden baslatma yok, hatayi yukari ver
                raise
            reason = f"{type(e).__name__}: {e}"
        self._count(task_type, "fallback")
        if self.on_info:
            try:
                self.on_info(f"↩ yerel model ({task_type}) -> DeepSeek: {reason[:80]}")
            except Exception:
                pass
        yield from self.remote.complete(prompt, system_prompt=system_prompt,
                                        parent_id=parent_id, task_type=task_type)


def build_client(remote, local=None, routes: Optional[dict] = None, on_info=None):
    """Rota yoksa/yerel sunucu kapaliysa DeepSeek istemcisini AYNEN dondurur."""
    routes = load_routes() if routes is None else routes
    if "local" not in routes.values():
        return remote
    if local is None:
        from agent.local_client import LocalClient
        local = LocalClient()
    try:
        if not local.healthy():
            if on_info:
                on_info("⚠ yerel model sunucusu kapali: her sey DeepSeek'e gidecek")
            return remote
    except Exception:
        return remote
    return RoutedClient(remote, local, routes, on_info=on_info)
