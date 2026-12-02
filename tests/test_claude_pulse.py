"""agent/claude_pulse.py: boş 'pulse:' commit+push, token çözümü ve SIR REDAKSİYONU."""
import subprocess
import types

from agent import claude_pulse as P


def _fake_run(results):
    """subprocess.run yerine: sırayla verilen (rc, stdout, stderr) sonuçlarını döndürür; çağrıları kaydeder."""
    calls = []
    it = iter(results)

    def run(cmd, cwd=None, capture_output=False, text=False):
        calls.append(cmd)
        rc, out, err = next(it)
        return types.SimpleNamespace(returncode=rc, stdout=out, stderr=err)
    run.calls = calls
    return run


def test_token_env_once_sonra_dosya(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ROOT", tmp_path)
    monkeypatch.delenv("GH_TOKEN", raising=False)
    (tmp_path / "state").mkdir()
    (tmp_path / "state" / "gh_token").write_text("ghp_dosya")
    assert P._token() == "ghp_dosya"                       # env yok -> dosya
    monkeypatch.setenv("GH_TOKEN", "ghp_env")
    assert P._token() == "ghp_env"                         # env önce


def test_commit_basarisizsa_push_yok(monkeypatch):
    run = _fake_run([(1, "", "nothing to commit")])
    monkeypatch.setattr(subprocess, "run", run)
    out = P.pulse("deneme")
    assert out.startswith("commit yok:") and len(run.calls) == 1


def test_push_yok_secenegi(monkeypatch):
    run = _fake_run([(0, "", "")])
    monkeypatch.setattr(subprocess, "run", run)
    assert P.pulse("x", push=False) == "commit tamam (push yok)"
    assert len(run.calls) == 1                              # push çağrılmadı


def test_token_varsa_http_extraheader_ile_push(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "ghp_gizli")
    run = _fake_run([(0, "", ""), (0, "", "")])             # commit ok, push ok
    monkeypatch.setattr(subprocess, "run", run)
    assert P.pulse("mesaj") == "push tamam"
    push_cmd = run.calls[1]
    assert "http.extraHeader" in " ".join(push_cmd)          # kimlik header ile
    assert not any("ghp_gizli" in str(x) for x in push_cmd)  # token komutta DÜZ geçmez (base64)


def test_push_hatasinda_token_redakte(tmp_path, monkeypatch):
    monkeypatch.setattr(P, "ROOT", tmp_path)
    monkeypatch.setenv("GH_TOKEN", "ghp_sizmasin")
    run = _fake_run([(0, "", ""), (1, "", "fatal: ghp_sizmasin reddedildi")])
    monkeypatch.setattr(subprocess, "run", run)
    out = P.pulse("mesaj")
    assert out.startswith("push hata") and "ghp_sizmasin" not in out
