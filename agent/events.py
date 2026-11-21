"""Event bus — plugin'ler her şeyi dinleyebilir."""

from typing import Callable, Dict, List


class EventBus:
    def __init__(self):
        self._listeners: Dict[str, List[Callable]] = {}

    def on(self, event: str, handler: Callable):
        self._listeners.setdefault(event, []).append(handler)

    def off(self, event: str, handler: Callable):
        if event in self._listeners:
            self._listeners[event] = [h for h in self._listeners[event] if h != handler]

    def emit(self, event: str, **kwargs):
        try:
            from agent.heartbeat import beat
            beat()
        except Exception:
            pass
        for h in self._listeners.get(event, []):
            try:
                h(**kwargs)
            except Exception:
                pass

    def clear(self):
        self._listeners = {}


_BUS = EventBus()


def get_bus() -> EventBus:
    return _BUS
