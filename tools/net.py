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


# Ağ hatası imzaları (DeepSeek/hedef bağlantısı koptuğunda)
NET_ERR_SIGNS = (
    "connection reset", "connection aborted", "connection refused",
    "no address associated", "could not resolve", "name or service not known",
    "temporary failure in name resolution", "network is unreachable",
    "software caused connection abort", "timed out", "timeout",
    "[errno 7]", "[errno 101]", "[errno 103]", "[errno 104]", "[errno 110]",
    "max retries exceeded", "failed to establish",
)


def looks_like_net_error(text) -> bool:
    """Bir hata metni ağ/bağlantı kopması mı? (kota/yetki hatasıyla karıştırma)."""
    t = str(text or "").lower()
    return any(s in t for s in NET_ERR_SIGNS)


def wait_online(max_wait: int = 120, on_status=None) -> bool:
    """Bağlantı gelene kadar artan aralıklarla bekle. True: geldi, False: gelmedi.

    Otonom ajan telefon ağında çalışıyor; bağlantı kopunca boşuna LLM/hedef
    çağrısı yapıp hata basmak yerine bekler. on_status(msg) ile haber verir.
    """
    import time
    if is_online():
        return True
    waited, delay = 0, 2.0
    while waited < max_wait:
        if on_status:
            on_status(f"internet yok, bekleniyor... ({int(waited)}/{max_wait}s)")
        time.sleep(delay)
        waited += delay
        if is_online():
            if on_status:
                on_status("internet geldi, devam ediliyor")
            return True
        delay = min(delay * 1.5, 15.0)
    return is_online()
