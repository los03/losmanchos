"""Async executor — paralel komut."""

import asyncio
import logging
from pathlib import Path

from config import CONFIG
from agent import safety, executor

log = logging.getLogger("los.async")


async def _run_one(cmd: str, cwd: str, timeout: int) -> dict:
    """Tek komutu async çalıştır."""
    ok, msg = safety.check(cmd)
    if not ok:
        return {"command": cmd, "output": msg, "ok": False, "skipped": msg}

    proc = await asyncio.create_subprocess_shell(
        cmd,
        cwd=cwd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.STDOUT,
        stdin=asyncio.subprocess.DEVNULL,
    )
    try:
        out, _ = await asyncio.wait_for(proc.communicate(), timeout=timeout)
        output = out.decode(errors="replace") if out else ""
        return {
            "command": cmd,
            "output": output[:2000],
            "ok": proc.returncode == 0,
            "code": proc.returncode,
        }
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        return {"command": cmd, "output": "Timeout", "ok": False, "skipped": "timeout"}


async def _run_all(commands: list, cwd: str, timeout: int) -> list:
    tasks = [_run_one(c, cwd, timeout) for c in commands]
    return await asyncio.gather(*tasks)


def run_parallel(commands: list, timeout: int = None) -> list:
    """Paralel komut çalıştır. Sonuç listesi döner."""
    if not commands:
        return []
    timeout = timeout or CONFIG.cmd_timeout
    try:
        return asyncio.run(_run_all(commands, str(CONFIG.work_dir), timeout))
    except Exception as e:
        log.warning(f"Parallel hatası: {e}")
        return [{"command": c, "output": str(e), "ok": False} for c in commands]
