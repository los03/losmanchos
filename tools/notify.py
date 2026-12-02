import subprocess


def notify(title: str, content: str = "", timeout: int = 5000) -> str:
    """Termux bildirimi gönder."""
    try:
        subprocess.run(
            ["termux-notification",
             "--title", title,
             "--content", content,
             "--timeout", str(timeout)],
            capture_output=True, timeout=5,
        )
        return f"Bildirim: {title}"
    except Exception as e:
        return f"Bildirim hatası: {e}"


def vibrate(duration_ms: int = 200) -> str:
    """Titreşim."""
    try:
        subprocess.run(["termux-vibrate", "-d", str(duration_ms)], capture_output=True, timeout=3)
        return "OK"
    except Exception:
        return "Hata"
