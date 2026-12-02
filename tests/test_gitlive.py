"""scripts/gitlive.sh: eşzamanlı ajanlar aynı dala çakışmadan canlı push eder."""
import os, shutil, subprocess, pathlib

SCRIPT = pathlib.Path(__file__).resolve().parent.parent / "scripts" / "gitlive.sh"


def sh(cmd, cwd, **kw):
    return subprocess.run(cmd, cwd=cwd, shell=True, capture_output=True, text=True, **kw)


def _setup(tmp):
    remote = tmp / "remote.git"
    sh(f"git init -q --bare {remote}", tmp)
    seed = tmp / "seed"
    sh(f"git clone -q {remote} {seed}", tmp)
    for c in ("user.email s@x", "user.name seed"):
        sh(f"git config {c}", seed)
    sh("git checkout -q -b main && echo a > shared.txt && git add . && git commit -qm init"
       " && git push -q origin main", seed)
    return remote


def _clone(tmp, remote, n):
    d = tmp / n
    sh(f"git clone -q -b main {remote} {d}", tmp)
    sh(f"git config user.email {n}@x && git config user.name {n}", d)
    (d / "scripts").mkdir(exist_ok=True)
    shutil.copy(SCRIPT, d / "scripts" / "gitlive.sh")
    return d


def test_concurrent_agents_all_land(tmp_path):
    remote = _setup(tmp_path)
    env = dict(os.environ, GITLIVE_REMOTE=str(remote))
    dirs = [_clone(tmp_path, remote, n) for n in "ABCD"]
    procs = []
    for d in dirs:
        (d / f"f_{d.name}.txt").write_text(d.name)
        procs.append(subprocess.Popen(
            ["bash", "scripts/gitlive.sh", f"agent {d.name}", f"f_{d.name}.txt"],
            cwd=d, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE))
    codes = [p.wait() for p in procs]
    assert codes == [0, 0, 0, 0]
    log = sh("git log --format=%s main", remote).stdout.split("\n")
    assert all(f"agent {n}" in log for n in "ABCD")


def test_conflict_aborts_cleanly_and_refuses_token(tmp_path):
    remote = _setup(tmp_path)
    env = dict(os.environ, GITLIVE_REMOTE=str(remote))
    a, b = _clone(tmp_path, remote, "A"), _clone(tmp_path, remote, "B")
    (a / "shared.txt").write_text("A\n"); (b / "shared.txt").write_text("B\n")
    assert subprocess.run(["bash", "scripts/gitlive.sh", "a", "shared.txt"], cwd=a, env=env).returncode == 0
    r = subprocess.run(["bash", "scripts/gitlive.sh", "b", "shared.txt"], cwd=b, env=env)
    assert r.returncode == 2
    assert not (b / ".git" / "rebase-merge").exists()
    (b / "state").mkdir(exist_ok=True); (b / "state" / "token").write_text("x")
    sh("git add -f state/token", b)
    assert subprocess.run(["bash", "scripts/gitlive.sh", "t"], cwd=b, env=env).returncode == 1


def _gate_env(tmp_path, body):
    remote = _setup(tmp_path)
    d = _clone(tmp_path, remote, "G")
    (d / "tests").mkdir()
    (d / "tests" / "test_g.py").write_text(body)
    (d / "kodmod.py").write_text("x=1")
    env = dict(os.environ, GITLIVE_REMOTE=str(remote))
    r = subprocess.run(["bash", "scripts/gitlive.sh", "kod", "kodmod.py", "tests/test_g.py"],
                       cwd=d, env=env, capture_output=True, text=True)
    head = sh("git rev-parse main", remote).stdout.strip()
    return r, head, d


def test_gate_red_blocks_push(tmp_path):
    r, head, d = _gate_env(tmp_path, "def test_x():\n    assert False\n")
    assert r.returncode == 4, r.stdout + r.stderr
    assert (d / "kodmod.py").exists()  # değişiklik çalışma ağacında kaldı
    assert sh("git log --oneline", d).stdout.count("\n") == 1  # yalnız init commit'i


def test_gate_green_lands(tmp_path):
    r, head, d = _gate_env(tmp_path, "def test_x():\n    assert True\n")
    assert r.returncode == 0, r.stdout + r.stderr
    assert head == sh("git rev-parse HEAD", d).stdout.strip()
