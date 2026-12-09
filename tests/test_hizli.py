from agent import hizli


def test_ilgili_testler_isim_ve_import(tmp_path):
    t = tmp_path / "tests"
    t.mkdir()
    (t / "test_foo.py").write_text("x=1\n")
    (t / "test_other.py").write_text("from agent import bar\n")
    (t / "test_none.py").write_text("y=2\n")
    got = hizli.ilgili_testler(["agent/foo.py", "agent/bar.py", "README.md"], tests_dir=t)
    assert [p.name for p in got] == ["test_foo.py", "test_other.py"]


def test_sikistir_yesil_tek_satir():
    assert hizli.sikistir_pytest("....\n12 passed in 1.0s\n", 0) == "12 passed in 1.0s"


def test_sikistir_hata_sadece_failed():
    out = "x\nFAILED tests/test_a.py::t - boom\n1 failed, 3 passed in 0.1s\n"
    s = hizli.sikistir_pytest(out, 1)
    assert "FAILED tests/test_a.py::t" in s and "1 failed" in s and len(s.splitlines()) == 2


def test_kos_keser(capsys):
    rc = hizli.main(["kos", "--", "python", "-c", "print('\\n'.join(map(str,range(100))))"])
    out = capsys.readouterr().out
    assert rc == 0 and "kesildi" in out and "99" in out and out.count("\n") <= 15


def test_boyut_komutu_calisir(capsys):
    from agent import hizli
    assert hizli.main(["boyut"]) == 0
    out = capsys.readouterr().out
    assert "TOPLAM" in out and "CLAUDE.md" in out
