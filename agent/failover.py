"""Yedek saglayici zinciri + devre kesici: ana istemci hata verirse siradaki yedege gec.

FailoverClient(primary, fallbacks): complete() ayni arayuz (parca parca metin).
  fallbacks: tek fabrika ya da [(ad, fabrika), ...] sirali liste (ornek: claude -> evren).
- Ilk parcadan ONCE hata -> o cagri siradaki yedege gider.
- Ana saglayici `threshold` ust uste hata -> `cooldown` sn denenmez; her yedek icin ayni kural.
- Parca akmaya basladiktan sonra hata -> baska saglayiciya GECILMEZ (yarim cevap tekrarlanamaz).
- Kurulamayan yedek (ornek: claude CLI yok) kalici olarak atlanir.
Diger nitelikler (history_text, create_session...) ana istemciye yonlenir."""
import logging
import time

log = logging.getLogger("los.failover")


class FailoverClient:
    def __init__(self, primary, fallback_factory=None, threshold: int = 3,
                 cooldown: float = 300.0, clock=time.time):
        self.primary = primary
        if not fallback_factory:
            items = []
        elif isinstance(fallback_factory, (list, tuple)):
            items = list(fallback_factory)
        else:
            items = [fallback_factory]
        self._tiers = []
        for i, it in enumerate(items):
            name, fac = it if isinstance(it, tuple) else ("yedek%d" % (i + 1), it)
            if fac:
                self._tiers.append({"name": name, "factory": fac, "inst": None,
                                    "fails": 0, "open_until": 0.0, "dead": False})
        self.threshold = max(1, int(threshold))
        self.cooldown = float(cooldown)
        self._clock = clock
        self.fails = 0
        self.open_until = 0.0
        self.used_fallback = 0
        self.last_used = "ana"

    def __getattr__(self, name):
        # yalniz eksik nitelikler buraya duser
        return getattr(self.__dict__["primary"], name)

    def circuit_open(self) -> bool:
        return self._clock() < self.open_until

    def _inst(self, t):
        if t["inst"] is None and not t["dead"]:
            try:
                t["inst"] = t["factory"]()
            except Exception as e:
                log.warning("yedek '%s' kurulamadi: %s", t["name"], e)
                t["dead"] = True
        return t["inst"]

    def _primary_failed(self, err):
        self.fails += 1
        log.warning("ana saglayici hata (%d/%d): %s", self.fails, self.threshold, err)
        if self.fails >= self.threshold:
            self.open_until = self._clock() + self.cooldown
            self.fails = 0
            log.warning("devre ACIK: %.0f sn yedek saglayici", self.cooldown)

    def _tier_failed(self, t, err):
        t["fails"] += 1
        log.warning("yedek '%s' hata (%d/%d): %s", t["name"], t["fails"], self.threshold, err)
        if t["fails"] >= self.threshold:
            t["open_until"] = self._clock() + self.cooldown
            t["fails"] = 0

    def complete(self, *args, **kwargs):
        err = None
        perr = None             # ana saglayicinin hatasi (zincir tukenince gercek sebep gorunsun)
        if not self.circuit_open():
            started = False
            try:
                for chunk in self.primary.complete(*args, **kwargs):
                    started = True
                    yield chunk
                self.fails = 0
                self.last_used = "ana"
                return
            except Exception as e:
                self._primary_failed(e)
                if started:
                    raise
                err = perr = e
        for t in self._tiers:
            if t["dead"] or self._clock() < t["open_until"]:
                continue
            inst = self._inst(t)
            if inst is None:
                continue
            started = False
            try:
                for chunk in inst.complete(*args, **kwargs):
                    started = True
                    yield chunk
                t["fails"] = 0
                self.used_fallback += 1
                self.last_used = t["name"]
                return
            except Exception as e:
                self._tier_failed(t, e)
                err = e
                if started:
                    raise
        if err is not None:
            if perr is not None and err is not perr:
                # Son yedegin hatasi (ornek: "Claude su an bagli degil") ANA hatayi gizlemesin; tur ayni kalir.
                try:
                    err.args = ("ana: %s | yedek: %s" % (perr, err),) + tuple(err.args[1:])
                except Exception:  # noqa: BLE001
                    pass
            raise err
        raise RuntimeError("devre acik ve yedek saglayici yok")
