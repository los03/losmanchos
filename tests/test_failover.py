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


def test_chain_order_first_fails_second_used():
    p, a, b = Fake(err=RuntimeError("x")), Fake(err=RuntimeError("y")), Fake(("z",))
    c = FailoverClient(p, [("claude", lambda: a), ("evren", lambda: b)])
    assert run(c) == "z" and c.last_used == "evren" and a.calls == 1


def test_chain_first_ok_second_untouched():
    p, a, b = Fake(err=RuntimeError("x")), Fake(("c",)), Fake(("z",))
    c = FailoverClient(p, [("claude", lambda: a), ("evren", lambda: b)])
    assert run(c) == "c" and c.last_used == "claude" and b.calls == 0


def test_chain_unbuildable_tier_skipped_forever():
    def bad():
        raise RuntimeError("claude yok")
    p, b = Fake(err=RuntimeError("x")), Fake(("z",))
    c = FailoverClient(p, [("claude", bad), ("evren", lambda: b)])
    assert run(c) == "z" and run(c) == "z" and c._tiers[0]["dead"]


def test_chain_all_fail_raises_last():
    p, a = Fake(err=RuntimeError("x")), Fake(err=RuntimeError("son"))
    c = FailoverClient(p, [("a", lambda: a)])
    with pytest.raises(RuntimeError, match="son"):
        run(c)


def test_chain_all_fail_ana_hata_mesajda_gorunur():
    """Son yedegin hatasi (claude kopru 'bagli degil') ana saglayici hatasini gizlemesin; istisna turu ayni kalir."""
    p, a = Fake(err=RuntimeError("deepseek 401 token gecersiz")), Fake(err=RuntimeError("Claude su an bagli degil"))
    c = FailoverClient(p, [("a", lambda: a)])
    with pytest.raises(RuntimeError) as ei:
        run(c)
    m = str(ei.value)
    assert "deepseek 401" in m and "Claude su an bagli degil" in m and m.index("ana:") < m.index("yedek:")


def test_chain_ana_hata_yedek_yoksa_degismez():
    p = Fake(err=RuntimeError("tek hata"))
    c = FailoverClient(p, [])
    with pytest.raises(RuntimeError) as ei:
        run(c)
    assert str(ei.value) == "tek hata"
