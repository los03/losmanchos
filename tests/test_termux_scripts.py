"""Termux betikleri: kurulum/tetikle sözdizimi geçerli, token hiçbir yerde sabit yazılı değil."""
import pathlib, subprocess
R = pathlib.Path(__file__).resolve().parent.parent


def test_bash_syntax_ok():
    for s in ("scripts/termux_kurulum.sh", "scripts/tetikle.sh", "scripts/apk_gonder.sh", "scripts/gitlive.sh"):
        assert subprocess.run(["bash", "-n", str(R / s)]).returncode == 0, s


def test_no_hardcoded_token_in_scripts():
    for s in ("termux_kurulum.sh", "tetikle.sh", "apk_gonder.sh", "gitlive.sh"):
        txt = (R / "scripts" / s).read_text(encoding="utf-8")
        assert "ghp_" not in txt
