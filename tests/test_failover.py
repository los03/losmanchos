import pytest

from agent.failover import FailoverClient


class Fake:
    def __init__(self, chunks=("a", "b"), err=None, err_after=None):
        self.chunks, self.err, self.err_after, self.calls = chunks, err, err_after, 0

    def complete(self, prompt, system_prompt="", **kw):
        self.calls += 1
        if self.err and self.err_after is None:
            raise self.err
        for i, c in enumerate(self.chunks):
            if self.err and self.err_after == i:
                raise self.err
            yield c

    def history_text(self, limit=10):
        return "hist"


class Clock:
    t = 1000.0

    def __call__(self):
        return self.t


def run(c, p="x"):
    return "".join(c.complete(p))


def test_primary_ok_no_fallback():
    p, f = Fake(), Fake(("z",))
    c = FailoverClient(p, lambda: f)
    assert run(c) == "ab" and f.calls == 0


def test_error_before_first_chunk_uses_fallback():
    p, f = Fake(err=RuntimeError("x")), Fake(("z",))
    c = FailoverClient(p, lambda: f)
    assert run(c) == "z" and c.used_fallback == 1


def test_error_mid_stream_not_replayed():
    p, f = Fake(err=RuntimeError("x"), err_after=1), Fake(("z",))
    c = FailoverClient(p, lambda: f)
    with pytest.raises(RuntimeError):
        run(c)
    assert f.calls == 0


def test_circuit_opens_then_recovers():
    clk = Clock()
    p, f = Fake(err=RuntimeError("x")), Fake(("z",))
    c = FailoverClient(p, lambda: f, threshold=2, cooldown=60, clock=clk)
    run(c); run(c)                      # 2 hata -> devre acilir
    assert c.circuit_open() and p.calls == 2
    run(c)                              # devre acik: ana saglayici denenmez
    assert p.calls == 2
    clk.t += 61
    p.err = None
    assert run(c) == "ab" and not c.circuit_open()


def test_no_fallback_reraises():
    c = FailoverClient(Fake(err=RuntimeError("x")), None)
    with pytest.raises(RuntimeError):
        run(c)


def test_attribute_passthrough():
    assert FailoverClient(Fake(), None).history_text() == "hist"
