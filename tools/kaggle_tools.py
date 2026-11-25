"""LOSMANCHOS araçları: ağır işleri Kaggle'a devret (agent/kaggle_job.py sarmalayıcısı)."""


def kaggle_ping() -> str:
    """Kaggle kimliğini doğrula (KAGGLE_USERNAME/KAGGLE_KEY veya ~/.kaggle/kaggle.json)."""
    try:
        from agent.kaggle_job import ping, KaggleError  # noqa: F401
        return f"kaggle ok: {ping()}"
    except Exception as e:
        return f"Kaggle hatası: {e}"


def kaggle_run(code: str, gpu: bool = False, slug: str = "losmanchos-job", timeout: int = 1800) -> str:
    """Python kodunu Kaggle'da (özel kernel, opsiyonel GPU) çalıştır; stdout'u döndür. Ağır/uzun işler için."""
    try:
        from agent.kaggle_job import run_script
        r = run_script(code, slug=slug, gpu=gpu, timeout=timeout)
        return f"[{r['status']}] {r['ref']} -> {r['dir']}\n{r['stdout']}"
    except Exception as e:
        return f"Kaggle hatası: {e}"


def kaggle_apk(path: str) -> str:
    """APK'yı Kaggle'da (4 CPU/31GB) statik analiz et: izinler, exported bileşenler, URL/sır desenleri. Yetkili APK'lar için."""
    try:
        import json
        from agent.kaggle_apk import analyze_apk
        return json.dumps(analyze_apk(path), ensure_ascii=False)[:6000]
    except Exception as e:
        return f"Kaggle hatası: {e}"
