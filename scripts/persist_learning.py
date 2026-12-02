#!/usr/bin/env python3
"""Öğrenme durumunu (oto-skill'ler + gözlem deposu) koşular arası git'te biriktir.

persist_data.sh çağırır; çalışma dizinine (cwd) göre: state/ <-> lineage/ , skills/ <-> lineage/skills/.
  save    skills/oto-*  -> lineage/skills/      (çöp skill + gizli anahtar içerenler ATLANIR)
          state/observations.db -> lineage/observations.jsonl   (son 2000, gizli içerenler atlanır)
  restore lineage/skills/ -> skills/            (var olanı ezmez)
          lineage/observations.jsonl -> state/observations.db  (tekrarsız)
Strateji (strategies.json) düz dosya olduğu için persist_data.sh PAIRS'inde.
"""
import json
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agent.skillbook import _parse, is_junk  # noqa: E402

SECRET_RX = re.compile(r"ghp_[A-Za-z0-9]{20}|github_pat_[A-Za-z0-9_]{20}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}"
                       r"|KGAT_[A-Za-z0-9]{10}|-----BEGIN [A-Z ]*PRIVATE KEY")
OBS_MAX = 2000


def _skills_save(root: Path) -> int:
    n = 0
    for sk in sorted((root / "skills").glob("oto-*/SKILL.md")):
        try:
            txt = sk.read_text(encoding="utf-8")
        except OSError:
            continue
        if is_junk(_parse(txt) | {"name": sk.parent.name}) or SECRET_RX.search(txt):
            continue
        dst = root / "lineage" / "skills" / sk.parent.name / "SKILL.md"
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(txt, encoding="utf-8")
        n += 1
    return n


def _skills_restore(root: Path) -> int:
    n = 0
    for sk in sorted((root / "lineage" / "skills").glob("*/SKILL.md")):
        dst = root / "skills" / sk.parent.name / "SKILL.md"
        if dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(sk.read_text(encoding="utf-8"), encoding="utf-8")
        n += 1
    return n


def _mem_save(root: Path) -> int:
    """Küratörlü bellek (MEMORY.md/USER.md/SOUL.md): state/ -> lineage/memories/. Gizli kalıp varsa dosya atlanır."""
    n = 0
    for name in ("MEMORY.md", "USER.md"):
        src = root / "state" / "memories" / name
        try:
            txt = src.read_text(encoding="utf-8")
        except OSError:
            continue
        if not txt.strip() or SECRET_RX.search(txt):
            continue
        dst = root / "lineage" / "memories" / name
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(txt, encoding="utf-8")
        n += 1
    return n


def _mem_restore(root: Path) -> int:
    n = 0
    for name in ("MEMORY.md", "USER.md"):
        src = root / "lineage" / "memories" / name
        dst = root / "state" / "memories" / name
        if not src.exists() or dst.exists():
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
        n += 1
    return n


def _obs_save(root: Path) -> int:
    db = root / "state" / "observations.db"
    if not db.exists():
        return 0
    con = sqlite3.connect(str(db))
    try:
        rows = con.execute("SELECT ts, session, kind, target, summary, detail FROM obs "
                           "ORDER BY id DESC LIMIT ?", (OBS_MAX,)).fetchall()
    except sqlite3.Error:
        return 0
    finally:
        con.close()
    keep = [r for r in reversed(rows) if not SECRET_RX.search(" ".join(str(x) for x in r))]
    out = root / "lineage" / "observations.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("".join(json.dumps(dict(zip(("ts", "session", "kind", "target", "summary", "detail"), r)),
                                      ensure_ascii=False) + "\n" for r in keep), encoding="utf-8")
    return len(keep)


def _obs_restore(root: Path) -> int:
    src = root / "lineage" / "observations.jsonl"
    if not src.exists():
        return 0
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    from agent.obsstore import ObsStore
    (root / "state").mkdir(exist_ok=True)
    st = ObsStore(str(root / "state" / "observations.db"))
    have = {(round(r[0], 3), r[1]) for r in st.con.execute("SELECT ts, summary FROM obs")}
    n = 0
    for line in src.read_text(encoding="utf-8").splitlines():
        try:
            d = json.loads(line)
        except ValueError:
            continue
        if (round(float(d.get("ts", 0)), 3), d.get("summary", "")[:500]) in have:
            continue
        rid = st.record(d.get("kind", ""), d.get("summary", ""), d.get("detail", ""), d.get("target", ""),
                        d.get("session", ""))
        if rid:
            st.con.execute("UPDATE obs SET ts=? WHERE id=?", (float(d.get("ts", 0)), rid))
            n += 1
    st.con.commit()
    st.close()
    return n


def main(argv=None) -> int:
    a = sys.argv[1:] if argv is None else argv
    root = Path.cwd()
    if not a or a[0] not in ("save", "restore"):
        print("kullanim: persist_learning.py save|restore")
        return 2
    if a[0] == "save":
        tr = root / "state" / "traces.jsonl"
        if tr.exists():
            from tools.distill import compact_file
            b, af = compact_file(tr)
            print(f"traces sikistirildi: {b} -> {af} bayt")
        print(f"ogrenme kaydedildi: {_skills_save(root)} skill, {_obs_save(root)} gozlem, {_mem_save(root)} bellek")
    else:
        print(f"ogrenme geri yuklendi: {_skills_restore(root)} skill, {_obs_restore(root)} gozlem, {_mem_restore(root)} bellek")
    return 0


if __name__ == "__main__":
    sys.exit(main())
