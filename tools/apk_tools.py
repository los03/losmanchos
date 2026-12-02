"""APK modding araçları."""

import subprocess
from pathlib import Path

from config import CONFIG


def _run(cmd: list, timeout: int = 300) -> tuple:
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired:
        return -1, "Timeout"
    except FileNotFoundError:
        return -1, f"Komut yok: {cmd[0]}"
    except Exception as e:
        return -1, str(e)


def check_tools() -> dict:
    """apktool, zipalign, apksigner, keytool kurulu mu?"""
    tools = {}
    for t in ["apktool", "zipalign", "apksigner", "keytool", "java"]:
        code, _ = _run(["which", t], timeout=5)
        tools[t] = code == 0
    return tools


def decompile(apk: str, out_dir: str = None, no_res: bool = False) -> str:
    """APK'yı decompile et."""
    apk_path = Path(apk) if apk.startswith("/") else (CONFIG.work_dir / apk)
    if not apk_path.exists():
        return f"APK yok: {apk_path}"
    out = out_dir or str(apk_path.with_suffix(""))
    cmd = ["apktool", "d", str(apk_path), "-o", out, "-f"]
    if no_res:
        cmd.insert(2, "--no-res")
    code, output = _run(cmd)
    if code == 0:
        return f"OK: {out}"
    return f"Hata: {output[:300]}"


def build(src_dir: str, out_apk: str = None) -> str:
    """Decompile edilmiş dizini yeniden derle."""
    src = Path(src_dir) if src_dir.startswith("/") else (CONFIG.work_dir / src_dir)
    if not src.exists():
        return f"Dizin yok: {src}"
    out = out_apk or f"{src.name}_modded.apk"
    code, output = _run(["apktool", "b", str(src), "-o", out])
    if code == 0:
        return f"OK: {out}"
    return f"Hata: {output[:300]}"


def zipalign(apk: str, out: str = None) -> str:
    """APK'yı hizala."""
    src = Path(apk) if apk.startswith("/") else (CONFIG.work_dir / apk)
    if not src.exists():
        return f"APK yok: {src}"
    out = out or str(src.with_name(src.stem + "_aligned.apk"))
    code, output = _run(["zipalign", "-v", "4", str(src), out])
    if code == 0:
        return f"OK: {out}"
    return f"Hata: {output[:300]}"


def sign(apk: str, keystore: str, alias: str = "mykey", out: str = None) -> str:
    """APK imzala."""
    src = Path(apk) if apk.startswith("/") else (CONFIG.work_dir / apk)
    if not src.exists():
        return f"APK yok: {src}"
    out = out or str(src.with_name(src.stem + "_signed.apk"))
    code, output = _run([
        "apksigner", "sign",
        "--ks", keystore,
        "--ks-key-alias", alias,
        "--out", out,
        str(src),
    ])
    if code == 0:
        return f"OK: {out}"
    return f"Hata: {output[:300]}"


def verify(apk: str) -> str:
    """İmzayı doğrula."""
    src = Path(apk) if apk.startswith("/") else (CONFIG.work_dir / apk)
    if not src.exists():
        return f"APK yok: {src}"
    code, output = _run(["apksigner", "verify", str(src)])
    if code == 0:
        return f"OK: imza geçerli"
    return f"Hata: {output[:300]}"
