"""Kod değişikliği sonrası otomatik test."""

import subprocess
import sys
import logging
from pathlib import Path

from config import CONFIG

log = logging.getLogger("los.self_test")


def smoke_test() -> dict:
    """Tüm modülleri import et (tools/*.py dahil, dinamik)."""
    result = {"ok": True, "errors": []}
    modules = [
        "config", "agent.client", "agent.loop", "agent.parser",
        "agent.executor", "agent.safety", "agent.memory",
        "agent.self_model", "agent.self_editor",
        "agent.self_test", "agent.code_memory", "agent.self_tools",
        "agent.evolution_gate",
        "ui.render", "tools.registry",
    ]
    # agent/*.py ve tools/*.py dosyalarini dinamik tara (ezber degil, yeni/edinilen modüller de kapsanır)
    try:
        import glob as _glob
        from pathlib import Path as _P
        for _sub, _pkg in (("agent", "agent"), ("tools", "tools")):
            _d = CONFIG.base_dir / _sub
            if not _d.exists():
                continue
            for py in _glob.glob(str(_d / "*.py")):
                name = _P(py).stem
                if name.startswith("_") or name == "__init__":
                    continue
                m = f"{_pkg}.{name}"
                if m not in modules:
                    modules.append(m)
    except Exception:
        pass

    for mod in modules:
        try:
            __import__(mod)
        except Exception as e:
            result["ok"] = False
            result["errors"].append(f"{mod}: {type(e).__name__}: {e}")
    return result


def run_pytest(timeout: int = 60) -> dict:
    """pytest varsa çalıştır."""
    tests_dir = CONFIG.base_dir / "tests"
    if not tests_dir.exists():
        return {"ok": True, "skipped": "tests/ yok"}
    try:
        r = subprocess.run(
            [sys.executable, "-m", "pytest", "-q", "--no-header", str(tests_dir)],
            capture_output=True, text=True, timeout=timeout,
            cwd=str(CONFIG.base_dir),
        )
        passed = r.returncode == 0
        return {
            "ok": passed,
            "returncode": r.returncode,
            "stdout": (r.stdout or "")[-1500:],
            "stderr": (r.stderr or "")[-500:],
        }
    except FileNotFoundError:
        return {"ok": True, "skipped": "pytest yok"}
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "timeout"}
    except Exception as e:
        return {"ok": False, "error": str(e)}


def full_test() -> dict:
    smoke = smoke_test()
    pytest_r = {"ok": True, "skipped": "smoke fail"}
    if smoke["ok"]:
        pytest_r = run_pytest()
    return {
        "smoke": smoke,
        "pytest": pytest_r,
        "overall_ok": smoke["ok"] and pytest_r.get("ok", True),
    }


def format_result(r: dict) -> str:
    lines = []
    s = r.get("smoke", {})
    lines.append(f"🔥 Smoke: {'✅' if s.get('ok') else '❌'}")
    for e in s.get("errors", []):
        lines.append(f"   • {e[:120]}")
    p = r.get("pytest", {})
    if p.get("skipped"):
        lines.append(f"🧪 Pytest: atlandı ({p['skipped']})")
    else:
        lines.append(f"🧪 Pytest: {'✅' if p.get('ok') else '❌'} (rc={p.get('returncode')})")
        if not p.get("ok") and p.get("stdout"):
            for line in p["stdout"].splitlines()[-5:]:
                lines.append(f"   {line[:120]}")
    return "\n".join(lines)
