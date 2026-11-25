"""prompt_refine varsayılanı kapalı: her istekte boşuna LLM çağrısı olmasın (token tasarrufu).
Alt süreçte denenir; config'i bu süreçte yeniden yüklemek diğer testleri bozar."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _val(env_extra):
    env = {k: v for k, v in os.environ.items() if k != "LOS_REFINE"}
    env.update(env_extra)
    r = subprocess.run([sys.executable, "-c", "from config import CONFIG; print(CONFIG.prompt_refine)"],
                       cwd=ROOT, env=env, capture_output=True, text=True, timeout=60)
    return r.stdout.strip().splitlines()[-1]


def test_refine_default_kapali():
    assert _val({}) == "False"


def test_refine_env_ile_acilir():
    assert _val({"LOS_REFINE": "1"}) == "True"
