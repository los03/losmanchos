import importlib.util
import logging
from pathlib import Path
from typing import Callable, Dict

from config import CONFIG

log = logging.getLogger("los.plugins")

PLUGINS_DIR = CONFIG.base_dir / "plugins"
PLUGINS_DIR.mkdir(exist_ok=True)

_registered_commands: Dict[str, Callable] = {}
_registered_hooks: Dict[str, list] = {}


def load_plugins(agent):
    if not PLUGINS_DIR.exists():
        return
    for py in PLUGINS_DIR.glob("*.py"):
        if py.name.startswith("_"):
            continue
        try:
            spec = importlib.util.spec_from_file_location(py.stem, py)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if hasattr(mod, "register"):
                mod.register(agent)
                log.info(f"Plugin: {py.name}")
        except Exception as e:
            log.warning(f"Plugin hatası {py.name}: {e}")


def register_command(name: str, handler: Callable):
    _registered_commands[name] = handler


def get_commands() -> Dict[str, Callable]:
    return _registered_commands


def register_hook(name: str, handler: Callable):
    _registered_hooks.setdefault(name, []).append(handler)


def call_hook(name: str, **kwargs):
    for h in _registered_hooks.get(name, []):
        try:
            h(**kwargs)
        except Exception:
            pass
