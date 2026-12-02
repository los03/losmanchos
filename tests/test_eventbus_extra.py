"""agent/events.py: EventBus abone ol/çık/yayınla, hatalı dinleyici diğerlerini bozmaz."""
from agent.events import EventBus, get_bus


def test_emit_kwargs_ile_dinleyiciyi_cagirir():
    bus, got = EventBus(), []
    bus.on("x", lambda a, b: got.append((a, b)))
    bus.emit("x", a=1, b=2)
    assert got == [(1, 2)]


def test_birden_cok_dinleyici_sirayla_calisir():
    bus, got = EventBus(), []
    bus.on("x", lambda: got.append("ilk"))
    bus.on("x", lambda: got.append("ikinci"))
    bus.emit("x")
    assert got == ["ilk", "ikinci"]


def test_hatali_dinleyici_digerini_engellemez():
    bus, got = EventBus(), []

    def bozuk():
        raise RuntimeError("patladi")

    bus.on("x", bozuk)
    bus.on("x", lambda: got.append("calisti"))
    bus.emit("x")
    assert got == ["calisti"]


def test_off_sadece_o_dinleyiciyi_cikarir():
    bus, got = EventBus(), []
    a = lambda: got.append("a")
    b = lambda: got.append("b")
    bus.on("x", a)
    bus.on("x", b)
    bus.off("x", a)
    bus.emit("x")
    assert got == ["b"]


def test_off_ve_emit_bilinmeyen_olayda_sessiz():
    bus = EventBus()
    bus.off("yok", lambda: None)
    bus.emit("yok", a=1)


def test_clear_hepsini_siler_ve_get_bus_tekil():
    bus, got = EventBus(), []
    bus.on("x", lambda: got.append(1))
    bus.clear()
    bus.emit("x")
    assert got == []
    assert get_bus() is get_bus()
