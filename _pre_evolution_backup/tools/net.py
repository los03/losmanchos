import subprocess
import socket


def is_online(timeout: int = 3) -> bool:
    """Hızlı internet kontrolü."""
    try:
        socket.create_connection(("8.8.8.8", 53), timeout=timeout).close()
        return True
    except Exception:
        pass
    try:
        r = subprocess.run(
            ["ping", "-c", "1", "-W", str(timeout), "8.8.8.8"],
            capture_output=True, timeout=timeout + 1,
        )
        return r.returncode == 0
    except Exception:
        return False


NEEDS_NET = (
    "curl ", "wget ", "pip install", "pip3 install",
    "npm install", "pkg install", "apt install",
    "apt update", "pkg update", "git clone", "git push",
    "git pull", "git fetch",
)


def needs_network(command: str) -> bool:
    c = command.strip().lower()
    return any(c.startswith(x) or f" {x}" in c for x in NEEDS_NET)
