import json
import importlib
import importlib.util
import time
import inspect
from pathlib import Path
from typing import Optional, Dict, List

from config import CONFIG

TOOLS_DIR = CONFIG.base_dir / "tools"
TOOLS_INDEX = CONFIG.state_dir / "tools_index.json"

# Araç DEĞİL, sadece içeriden import edilen yardımcı modüller (agent/*, selfheal).
# LLM araç listesine girmez: her istekte boşuna prompt şişirir ve modele
# çağrılamaz/anlamsız araçlar gösterir. Modüller doğrudan import edilmeye devam eder.
NON_TOOL_MODULES = frozenset({"net.py", "distill.py", "meter.py", "beyin_graph.py", "beyin_events.py", "beyin_demo.py", "yt_paket.py", "kapak.py", "sfx_render.py", "video_kontrol.py", "youtube_upload.py"})



def _safe_url(kwargs):
    """Araç argümanlarındaki ilk http(s) adresi, beyin sayfası için TEMİZLENMİŞ: yalnız
    şema://host/yol (userinfo, sorgu ve #parça atılır: token/sır sızmasın). Yoksa ''."""
    import re
    from urllib.parse import urlsplit
    try:
        for v in (kwargs or {}).values():
            if isinstance(v, str):
                m = re.search(r"https?://[^\s\"'<>)\]]+", v)
                if m:
                    u = urlsplit(m.group(0))
                    if u.hostname:
                        host = u.hostname + (f":{u.port}" if u.port else "")
                        return f"{u.scheme}://{host}{u.path}"[:200]
    except Exception:  # noqa: BLE001
        pass
    return ""


def _beyin_log(name, ok, t0, kwargs=None):
    """Beyin sayfası için araç çağrısı olayı (ad/süre/durum + temizlenmiş URL; başka argüman YOK). Hata sessiz."""
    try:
        from tools.beyin_events import log
        extra = {}
        u = _safe_url(kwargs)
        if u:
            extra["url"] = u
        log("tool", name=name, ok=bool(ok), secs=round(time.time() - t0, 3) if t0 else None, **extra)
    except Exception:  # noqa: BLE001
        pass

class ToolRegistry:
    def __init__(self):
        self.tools: Dict[str, dict] = {}
        self._load_index()
        self._autoload()

    def _load_index(self):
        if TOOLS_INDEX.exists():
            try:
                self.tools = json.loads(TOOLS_INDEX.read_text())
            except Exception:
                self.tools = {}
            # eski indekste kalmış yardımcı-modül kayıtlarını at
            self.tools = {k: v for k, v in self.tools.items()
                          if v.get("file") not in NON_TOOL_MODULES}

    def _save_index(self):
        try:
            TOOLS_INDEX.write_text(json.dumps(self.tools, ensure_ascii=False, indent=2))
        except Exception:
            pass

    def _autoload(self):
        if not TOOLS_DIR.exists():
            return
        for py in TOOLS_DIR.glob("*.py"):
            if py.name.startswith("_") or py.name in NON_TOOL_MODULES:
                continue
            self._load_file(py)

    def _load_file(self, path: Path):
        try:
            spec = importlib.util.spec_from_file_location(path.stem, path)
            if not spec or not spec.loader:
                return
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
        except Exception:
            return
        for name, obj in inspect.getmembers(mod, inspect.isfunction):
            if name.startswith("_"):
                continue
            if not obj.__doc__:
                continue
            self.tools[name] = {
                "name": name,
                "doc": (obj.__doc__ or "")[:200],
                "file": path.name,
                "loaded": True,
            }
        self._save_index()

    @staticmethod
    def _active_names():
        """LOS_TOOLSETS süzgeci: None = kısıtsız. Bozuk değer -> boş küme (fail-closed:
        yanlış yazım kısıtı sessizce kaldırmasın; doctor hatayı gösterir)."""
        from agent import toolsets
        try:
            return toolsets.active_names()
        except toolsets.ToolsetError:
            return set()

    def list_tools(self, respect_toolsets: bool = True) -> List[dict]:
        tools = list(self.tools.values())
        if respect_toolsets:
            active = self._active_names()
            if active is not None:
                tools = [t for t in tools if t["name"] in active]
        return tools

    def call(self, _tool: str, **kwargs) -> str:
        # _tool: araç ADI (kwargs'ta 'name' olan araçlarla çakışmasın diye _tool)
        if _tool not in self.tools:
            return f"Tool yok: {_tool}"
        from agent import showmode as _sm
        if not _sm.tool_allowed(_tool):
            return f"Araç kapalı: {_tool} ({_sm.MSG})"
        active = self._active_names()
        if active is not None and _tool not in active:
            return f"Araç bu toolset'te kapalı: {_tool} (LOS_TOOLSETS)"
        info = self.tools[_tool]
        path = TOOLS_DIR / info["file"]
        if not path.exists():
            return f"Dosya yok: {path}"
        try:
            spec = importlib.util.spec_from_file_location(path.stem, path)
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            fn = getattr(mod, _tool, None)
            if not fn:
                return f"Fonksiyon yok: {_tool}"
            _t0 = time.time()
            result = fn(**kwargs)
            _beyin_log(_tool, True, _t0, kwargs)
            return str(result) if result is not None else "OK"
        except Exception as e:
            _beyin_log(_tool, False, locals().get("_t0"), kwargs)
            return f"Hata: {e}"

    def reload(self):
        self.tools = {}
        self._autoload()


_REGISTRY: Optional[ToolRegistry] = None


def get_registry() -> ToolRegistry:
    global _REGISTRY
    if _REGISTRY is None:
        _REGISTRY = ToolRegistry()
    return _REGISTRY
