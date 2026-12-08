"""Emulator Python köprüsü: agent.webterm.run_python (/py)."""
from agent.webterm import run_python


def test_py_cikti_ve_dosya():
    r = run_python("print(1+1)\nopen('a.txt','w').write('merhaba')")
    assert r["out"].strip() == "2" and r["err"] == "" and r["rc"] == 0
    assert r["files"] == [{"name": "a.txt", "text": "merhaba"}]


def test_py_hata_ve_zaman_asimi():
    r = run_python("raise ValueError('patladi')")
    assert r["rc"] != 0 and "patladi" in r["err"]
    r = run_python("while True: pass", timeout=1)
    assert r["rc"] == -9 and "zaman aşımı" in r["err"]


def test_py_izole_ve_gecici_klasor():
    r = run_python("import os;print(os.getcwd());print(os.environ.get('HOME')==os.getcwd())")
    assert "los_py_" in r["out"] and "True" in r["out"]
