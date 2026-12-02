"""Eksik modül -> otomatik pip kurulumu için güvenli karar.

Esneklik KORUNUR: PyPI'daki bilinen/bilinmeyen her gerçek paket hâlâ otomatik kurulur.
Engellenen yalnızca iki şey:
  1) YEREL modül (agent, tools, scripts, ... ya da çalışma klasöründeki .py/paket): PyPI'da aynı adlı
     başkasının paketini kurmak yanlış ve tedarik-zinciri riskidir. Bunun yerine komut, repo kökü
     PYTHONPATH'e eklenerek yeniden denenir (ajan work/ altında çalışırken `-m tools.x` çalışsın diye).
  2) Geçersiz paket adı: hata çıktısından gelen metin kabuğa gittiği için (`pip install <ad>`),
     `x; rm -rf ~` gibi hazırlanmış bir hata mesajı komut enjeksiyonu olurdu.
"""
from __future__ import annotations

import re
import shlex
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
_VALID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")

# import adı -> PyPI dağıtım adı (yaygın uyumsuzluklar)
IMPORT_TO_DIST = {
    "cv2": "opencv-python", "PIL": "Pillow", "yaml": "PyYAML", "bs4": "beautifulsoup4",
    "sklearn": "scikit-learn", "dotenv": "python-dotenv", "dateutil": "python-dateutil",
    "Crypto": "pycryptodome", "OpenSSL": "pyOpenSSL", "jwt": "PyJWT", "serial": "pyserial",
    "attr": "attrs", "magic": "python-magic", "docx": "python-docx", "git": "GitPython",
    "usb": "pyusb", "skimage": "scikit-image", "google": "google-api-python-client",
}


def local_names(cwd=None) -> set[str]:
    """Repo kökünde ve çalışma klasöründe import edilebilen üst-düzey yerel adlar."""
    names: set[str] = set()
    for base in {ROOT, Path(cwd).resolve() if cwd else ROOT}:
        try:
            for p in base.iterdir():
                if p.name.startswith((".", "_")):
                    continue
                if p.is_dir() and ((p / "__init__.py").exists() or any(p.glob("*.py"))):
                    names.add(p.name)
                elif p.suffix == ".py":
                    names.add(p.stem)
        except OSError:
            pass
    return names


def decide(mod: str, cwd=None):
    """-> (aksiyon, ayrıntı)
    ("install", paket)   : kur
    ("local", ad)        : yerel modül; kurma, PYTHONPATH ile tekrar dene
    ("skip", sebep)      : kurma
    """
    top = (mod or "").strip().split(".")[0]
    if not _VALID.match(top):
        return "skip", f"gecersiz paket adi: {mod[:40]!r}"
    if top in local_names(cwd):
        return "local", top
    return "install", IMPORT_TO_DIST.get(top, top)


def install_cmd(pkg: str) -> str:
    return f"pip install {shlex.quote(pkg)}"


def with_repo_path(command: str) -> str:
    """Komutu repo kökü PYTHONPATH'te olacak şekilde sarar (yerel modül yeniden denemesi için)."""
    return f"export PYTHONPATH={shlex.quote(str(ROOT))}${{PYTHONPATH:+:$PYTHONPATH}}; {command}"
