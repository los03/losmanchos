"""Cagri AMACI: task_type cok kaba ('chat' = niyet siniflandirma + sohbet + ozet...).

`with purpose("intent"): client.complete(...)` ile cagri sitesi amacini bildirir. Router (rota anahtari),
damitma kaydi (alan: purpose) ve hakem kapisi (amac bazinda olcum) bunu kullanir. Etiket yoksa amac
task_type'a esittir; boylece eski kod ve rota dosyalari aynen calisir. Thread-local degil ContextVar:
asyncio ve thread'lerde dogru.
"""
import contextlib
import contextvars

_cur = contextvars.ContextVar("los_purpose", default=None)


@contextlib.contextmanager
def purpose(name: str):
    tok = _cur.set(name)
    try:
        yield
    finally:
        _cur.reset(tok)


def current(task_type: str = "chat") -> str:
    return _cur.get() or task_type
