"""events birim testleri: EventBus (plugin'ler olayları dinler)."""
from agent.events import EventBus


def test_on_emit_cagirir():
    bus = EventBus()
    got = []
    bus.on("x", lambda **k: got.append(k.get("v")))
    bus.emit("x", v=42)
    assert got == [42]


def test_off_kaldirir():
    bus = EventBus()
    got = []
    h = lambda **k: got.append(1)
    bus.on("x", h); bus.off("x", h)
    bus.emit("x")
    assert got == []


def test_emit_handler_istisnasini_yutar():
    bus = EventBus()
    def patlar(**k): raise RuntimeError("boom")
    ok = []
    bus.on("x", patlar)
    bus.on("x", lambda **k: ok.append(1))
    bus.emit("x")                 # patlayan handler diğerini engellemez
    assert ok == [1]


def test_clear():
    bus = EventBus()
    got = []
    bus.on("x", lambda **k: got.append(1))
    bus.clear()
    bus.emit("x")
    assert got == []


def test_bilinmeyen_olay_sessiz():
    EventBus().emit("hic-dinlenmeyen")   # çökmemeli
