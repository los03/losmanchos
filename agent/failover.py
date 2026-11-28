"""Yedek saglayici + devre kesici: ana istemci arka arkaya hata verirse yedege gec.

FailoverClient(primary, fallback_factory): complete() ayni arayuz (parca parca metin).
- Ilk parcadan ONCE hata -> o cagri yedege gider.
- `threshold` ust uste hata -> devre acilir, `cooldown` sn ana saglayici denenmez.
- Parca akmaya basladiktan sonra hata -> yedege GECILMEZ (yarim cevap tekrarlanamaz).
Diger nitelikler (history_text, create_session...) ana istemciye yonlenir."""
import logging
import time

log = logging.getLogger("los.failover")


class FailoverClient:
    def __init__(self, primary, fallback_factory=None, threshold: int = 3,
                 cooldown: float = 300.0, clock=time.time):
        self.primary = primary
        self._factory = fallback_factory
        self._fallback = None
        self.threshold = max(1, int(threshold))
        self.cooldown = float(cooldown)
        self._clock = clock
        self.fails = 0
        self.open_until = 0.0
        self.used_fallback = 0

    def __getattr__(self, name):
        # yalniz eksik nitelikler buraya duser
        return getattr(self.__dict__["primary"], name)

    def circuit_open(self) -> bool:
        return self._clock() < self.open_until

    def _get_fallback(self):
        if self._fallback is None and self._factory is not None:
            try:
                self._fallback = self._factory()
            except Exception as e:
                log.warning("yedek saglayici kurulamadi: %s", e)
                self._factory = None
        return self._fallback

    def _record_failure(self, err):
        self.fails += 1
        log.warning("ana saglayici hata (%d/%d): %s", self.fails, self.threshold, err)
        if self.fails >= self.threshold:
            self.open_until = self._clock() + self.cooldown
            self.fails = 0
            log.warning("devre ACIK: %.0f sn yedek saglayici", self.cooldown)

    def complete(self, *args, **kwargs):
        if not self.circuit_open():
            started = False
            try:
                for chunk in self.primary.complete(*args, **kwargs):
                    started = True
                    yield chunk
                self.fails = 0
                return
            except Exception as e:
                self._record_failure(e)
                if started:
                    raise
                err = e
        else:
            err = None
        fb = self._get_fallback()
        if fb is None:
            if err is not None:
                raise err
            raise RuntimeError("devre acik ve yedek saglayici yok")
        self.used_fallback += 1
        yield from fb.complete(*args, **kwargs)
