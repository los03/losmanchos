"""tools/sanitize.py: sır maskeleme. Token'lar çalışma anında üretilir (repoda gerçek biçim yok)."""
from tools import sanitize as S

GH = "ghp_" + "A" * 36
AWS = "AKIA" + "B" * 16
JWT = ".".join(["eyJ" + "a" * 25] * 3)


def test_clean_bilinen_sirlar():
    for secret, tag in [(GH, "[GITHUB_TOKEN]"), (AWS, "[AWS_KEY]"), (JWT, "[JWT]"),
                        ("sk-" + "x" * 24, "[OPENAI_KEY]"), ("xoxb-123-abc", "[SLACK_TOKEN]")]:
        out = S.clean(f"önce {secret} sonra")
        assert secret not in out and tag in out


def test_clean_bearer_api_key_password():
    assert "abc123" not in S.clean("Authorization: Bearer abc123.def")
    assert "gizli" not in S.clean("api_key=gizli")
    assert "hunter2" not in S.clean('password: hunter2')


def test_clean_sir_yoksa_degismez_ve_bos():
    assert S.clean("normal metin") == "normal metin"
    assert S.clean("") == "" and S.clean(None) is None


def test_contains_secret():
    assert S.contains_secret("x " + GH)
    assert not S.contains_secret("normal metin")
    assert not S.contains_secret("") and not S.contains_secret(None)
