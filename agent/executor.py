import os
import re
import signal
import subprocess
import logging
from pathlib import Path

from config import CONFIG
from agent import safety
from tools import backup as backup_mod
from tools import net as net_mod
from tools import sanitize as san_mod

log = logging.getLogger("los.executor")

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[mGKHF]")


class ExecResult:
    def __init__(self, command: str, output: str, exit_code: int,
                 timed_out: bool = False, skipped: str = ""):
        self.command = command
        self.output = output
        self.exit_code = exit_code
        self.timed_out = timed_out
        self.skipped = skipped
        self.backups = []

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and not self.skipped

    def truncated(self, lines: int = 40) -> str:
        if not self.output:
            return ""
        out = self.output.split("\n")
        if len(out) <= lines:
            return self.output
        half = lines // 2
        return "\n".join(
            out[:half]
            + [f"... ({len(out) - lines} satır) ..."]
            + out[-half:]
        )


def run(command: str, cwd: Path = None, timeout: int = None) -> ExecResult:
    # Güvenlik
    ok, msg = safety.check(command)
    if not ok:
        return ExecResult(command, msg, 1, skipped=msg)

    # Ağ kontrolü
    if net_mod.needs_network(command) and not net_mod.is_online():
        return ExecResult(command, "İnternet yok, komut ertelendi", 1,
                          skipped="internet yok")

    # Otomatik yedek (yıkıcıysa)
    backups = backup_mod.auto_backup(command)

    cwd = cwd or CONFIG.work_dir
    timeout = timeout or CONFIG.cmd_timeout

    try:
        proc = subprocess.Popen(
            command,
            shell=True,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            preexec_fn=os.setsid,
        )
    except Exception as e:
        return ExecResult(command, f"Başlatma hatası: {e}", 1)

    try:
        out, _ = proc.communicate(timeout=timeout)
        code = proc.returncode
        timed_out = False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            proc.kill()
        out, _ = proc.communicate()
        code = -1
        timed_out = True

    out = ANSI_RE.sub("", out or "")
    out = san_mod.clean(out)
    if len(out) > CONFIG.output_limit:
        out = out[:CONFIG.output_limit] + "\n... (çıktı sınırı aşıldı)"
    if timed_out:
        out += f"\n⏱ Zaman aşımı ({timeout}s)"
    if backups:
        out += f"\n💾 {len(backups)} yedek alındı"

    result = ExecResult(command, out.rstrip(), code, timed_out)
    result.backups = backups
    return result


SANDBOX_FORBIDDEN = {
    "subprocess", "socket", "urllib", "requests", "httpx", "ctypes",
    "importlib", "eval", "exec", "__import__", "compile",
}


def run_python_sandbox(code: str) -> ExecResult:
    for f in SANDBOX_FORBIDDEN:
        if re.search(rf"\b{re.escape(f)}\b", code):
            return ExecResult("run_python", f"Yasak: {f}", 1,
                              skipped=f"yasak: {f}")
    if re.search(r"\bos\.(system|remove|rmdir|unlink|spawn|exec)\b", code):
        return ExecResult("run_python", "Yasak: os işlemi", 1,
                          skipped="yasak os işlemi")

    tmp = CONFIG.work_dir / "_sandbox.py"
    try:
        tmp.write_text(code)
        return run(f"python3 {tmp.name}", timeout=CONFIG.py_sandbox_timeout)
    except Exception as e:
        return ExecResult("run_python", f"Hata: {e}", 1)
