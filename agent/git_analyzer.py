"""Git gecmisi ve kod tabani analizi — ajanin kendini gelistirmesi icin."""

import subprocess
import re
from pathlib import Path


def _run(cmd: list, cwd: Path, timeout: int = 10) -> str:
    try:
        r = subprocess.run(
            cmd, cwd=str(cwd), capture_output=True, text=True, timeout=timeout
        )
        return (r.stdout or "") + (("\n[stderr]\n" + r.stderr) if r.stderr else "")
    except Exception as e:
        return f"[git_analyzer hata: {e}]"


def git_summary(repo_path: Path, max_commits: int = 20) -> str:
    if not (repo_path / ".git").exists():
        return "(git repo yok)"
    parts = []
    log = _run(["git", "log", "--oneline", f"-{max_commits}"], repo_path)
    if log.strip():
        parts.append(f"### SON {max_commits} COMMIT\n{log.strip()}")
    stat = _run(["git", "diff", "--stat", "HEAD~10..HEAD"], repo_path)
    if stat.strip():
        parts.append(f"### SON 10 COMMIT OZETI\n{stat.strip()}")
    status = _run(["git", "status", "--short"], repo_path)
    if status.strip():
        parts.append(f"### SU ANKI DEGISIKLIKLER\n{status.strip()[:1000]}")
    return "\n\n".join(parts) if parts else "(git gecmisi bos)"


def todo_scan(repo_path: Path, max_results: int = 15) -> str:
    results = []
    skip_dirs = {"__pycache__", ".git", "state", "_pre_evolution_backup", "node_modules"}
    for py_file in repo_path.rglob("*.py"):
        if any(s in py_file.parts for s in skip_dirs):
            continue
        try:
            text = py_file.read_text(encoding="utf-8", errors="replace")
            for i, line in enumerate(text.splitlines(), 1):
                m = re.search(r"\b(TODO|FIXME|XXX|HACK)\b:?\s*(.*)", line)
                if m:
                    try:
                        rel = py_file.relative_to(repo_path)
                    except ValueError:
                        rel = py_file  # repo dışı (symlink vb.) — mutlak yol göster
                    results.append(f"{rel}:{i}: {m.group(1)} — {m.group(2).strip()[:100]}")
                    if len(results) >= max_results:
                        return "\n".join(results)
        except Exception:
            continue
    return "\n".join(results) if results else "(TODO/FIXME yok)"


def missing_tests(repo_path: Path, max_results: int = 10) -> str:
    agent_dir = repo_path / "agent"
    tests_dir = repo_path / "tests"
    if not agent_dir.exists():
        return "(agent dizini yok)"
    existing_tests = set()
    if tests_dir.exists():
        for t in tests_dir.glob("test_*.py"):
            existing_tests.add(t.stem.removeprefix("test_"))   # replace() "test_test_runner"i bozuyordu
    missing = []
    for py_file in agent_dir.glob("*.py"):
        if py_file.stem in ("__init__",):
            continue
        if py_file.stem not in existing_tests:
            missing.append(f"agent/{py_file.name} (test yok)")
            if len(missing) >= max_results:
                break
    return "\n".join(missing) if missing else "(tum modullerin testi var)"


def recent_patterns(repo_path: Path, days: int = 14) -> str:
    if not (repo_path / ".git").exists():
        return "(git yok)"
    log = _run(
        ["git", "log", f"--since={days}.days.ago", "--name-only", "--pretty=format:"],
        repo_path,
    )
    if not log.strip():
        return f"(son {days} gunde commit yok)"
    counts = {}
    for line in log.splitlines():
        line = line.strip()
        if line and not line.startswith("["):
            counts[line] = counts.get(line, 0) + 1
    if not counts:
        return f"(son {days} gunde commit yok)"
    sorted_counts = sorted(counts.items(), key=lambda x: -x[1])[:10]
    return "\n".join(f"  {f}: {c} degisiklik" for f, c in sorted_counts)


def full_report(repo_path: Path) -> str:
    parts = [
        "## GIT GECMISI",
        git_summary(repo_path),
        "",
        "## SIK DEGISEN DOSYALAR (son 14 gun)",
        recent_patterns(repo_path),
        "",
        "## TODO/FIXME",
        todo_scan(repo_path),
        "",
        "## TESTI OLMAYAN MODULLER",
        missing_tests(repo_path),
    ]
    return "\n".join(parts)
