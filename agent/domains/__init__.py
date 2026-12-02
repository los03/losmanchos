"""Domain registry — otomatik keşif.

Kullanim:
    from agent.domains import get_registry
    reg = get_registry()
    handler = reg.get("security")   # bugbounty eklentisi
    handler.recon(...)              # alana özel araclar

Yeni alan eklemek:
    agent/domains/<yeni_alan>/__init__.py  içinde register() tanimla.
    Baska HICBIR SEY degistirme.
"""

import importlib
import pkgutil
from pathlib import Path


class DomainRegistry:
    def __init__(self):
        self._domains: dict = {}

    def register(self, name: str, module):
        """Bir domain eklentisini kaydet."""
        if not name:
            return
        self._domains[name] = module

    def get(self, name: str):
        return self._domains.get(name)

    def names(self) -> list:
        return sorted(self._domains.keys())

    def list(self) -> list:
        return [(n, getattr(m, "__doc__", "") or "") for n, m in self._domains.items()]


_registry: DomainRegistry | None = None


def _discover(reg: DomainRegistry):
    """agent/domains/ altindaki her paketi import et, register() varsa cagir."""
    pkg_dir = Path(__file__).parent
    for info in pkgutil.iter_modules([str(pkg_dir)]):
        if not info.ispkg:
            continue
        name = info.name
        if name.startswith("_"):
            continue
        try:
            mod = importlib.import_module(f"agent.domains.{name}")
        except Exception as e:
            import logging
            logging.getLogger("los.domains").warning(
                f"domain '{name}' yuklenemedi: {e}"
            )
            continue
        reg_fn = getattr(mod, "register", None)
        if callable(reg_fn):
            try:
                reg_fn(reg)
            except Exception as e:
                import logging
                logging.getLogger("los.domains").warning(
                    f"domain '{name}' register() hata: {e}"
                )


def get_registry() -> DomainRegistry:
    global _registry
    if _registry is None:
        _registry = DomainRegistry()
        _discover(_registry)
    return _registry
