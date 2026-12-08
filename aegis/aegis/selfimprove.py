"""Self-Improvement Engine (Faz 5). Öner -> izole kopyada uygula -> test -> kıyas -> İNSAN ONAYI -> uygula; geri alınabilir.
Korumalı dosyalar (policy/audit/killswitch/approvals) asla değiştirilemez."""
import json, re, shutil, subprocess, sys, tempfile, time
from pathlib import Path
from . import policy
def pytest_runner(cwd, timeout=300):
    t = time.time()
    p = subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-x", "-p", "no:cacheprovider"], cwd=cwd, capture_output=True, text=True, timeout=timeout, env={**__import__("os").environ, "PYTHONDONTWRITEBYTECODE": "1"})
    m = re.search(r"(\d+) passed", p.stdout)
    return p.returncode, int(m.group(1)) if m else 0, round(time.time() - t, 2)
class SelfImprovement:
    def __init__(self, db, audit, approvals, root, runner=pytest_runner):
        self.db, self.audit, self.ap, self.root, self.runner = db, audit, approvals, Path(root).resolve(), runner
    def _check(self, changes):
        if not changes or len(changes) > 20: raise policy.PolicyError("değişiklik sayısı 1-20 olmalı")
        for path, content in changes.items():
            if not policy.may_modify(path): raise policy.PolicyError(f"korumalı yol: {path}")
            if not (self.root / path).resolve().is_relative_to(self.root): raise policy.PolicyError(f"kök dışı yol: {path}")
            if path.startswith(".git") or path.endswith(".sql") and False: raise policy.PolicyError(f"yasak yol: {path}")
            if not isinstance(content, str) or len(content) > 200_000: raise policy.PolicyError(f"geçersiz içerik: {path}")
    def _copy(self):
        d = Path(tempfile.mkdtemp(prefix="aegis-sandbox-"))
        shutil.copytree(self.root, d / "p", ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "*.db")); return d, d / "p"
    def propose(self, title, changes, by):
        self._check(changes)
        iid = self.db.exec("INSERT INTO improvements(title,changes,status,created_by,created_at) VALUES(?,?,?,?,?)", (title, json.dumps(changes), "proposed", by, time.time())).lastrowid
        self.audit.append(by, "improve.proposed", {"id": iid, "files": sorted(changes)}); return iid
    def evaluate(self, iid):
        r = self.db.one("SELECT * FROM improvements WHERE id=?", (iid,)); changes = json.loads(r["changes"]); self._check(changes)
        d, p = self._copy()
        try:
            brc, bpass, bdur = self.runner(p)  # önceki sürüm
            for pc in p.rglob("__pycache__"): shutil.rmtree(pc, ignore_errors=True)  # eski bytecode değerlendirmeyi yanıltmasın
            for path, content in changes.items():
                f = p / path; f.parent.mkdir(parents=True, exist_ok=True); f.write_text(content)
            nrc, npass, ndur = self.runner(p)
        finally: shutil.rmtree(d, ignore_errors=True)
        ok = brc == 0 and nrc == 0 and npass >= bpass
        rep = {"baseline": {"rc": brc, "passed": bpass, "sec": bdur}, "candidate": {"rc": nrc, "passed": npass, "sec": ndur}, "ok": ok}
        status = "awaiting_approval" if ok else "rejected"
        self.db.exec("UPDATE improvements SET report=?,status=? WHERE id=?", (json.dumps(rep), status, iid))
        if ok: self.ap.request(-iid, "deploy")  # negatif görev no = iyileştirme onayı
        self.audit.append("self_improvement", f"improve.{status}", {"id": iid, **rep}); return rep
    def apply(self, iid):
        r = self.db.one("SELECT * FROM improvements WHERE id=?", (iid,))
        if not r or r["status"] != "awaiting_approval" or not self.ap.is_approved(-iid): raise policy.PolicyError("onaylanmamış iyileştirme uygulanamaz")
        changes = json.loads(r["changes"]); self._check(changes); bdir = self.root / ".aegis_backups" / str(iid); bdir.mkdir(parents=True, exist_ok=True)
        manifest = {}
        for path, content in changes.items():
            f = self.root / path; manifest[path] = f.exists()
            if f.exists(): (bdir / path.replace("/", "__")).write_text(f.read_text())
            f.parent.mkdir(parents=True, exist_ok=True); f.write_text(content)
        (bdir / "manifest.json").write_text(json.dumps(manifest))
        self.db.exec("UPDATE improvements SET status='applied' WHERE id=?", (iid,)); self.audit.append("system", "improve.applied", {"id": iid})
    def rollback(self, iid):
        bdir = self.root / ".aegis_backups" / str(iid)
        if not (bdir / "manifest.json").exists(): raise ValueError("yedek yok")
        for path, existed in json.loads((bdir / "manifest.json").read_text()).items():
            f = self.root / path
            if existed: f.write_text((bdir / path.replace("/", "__")).read_text())
            elif f.exists(): f.unlink()
        self.db.exec("UPDATE improvements SET status='rolled_back' WHERE id=?", (iid,)); self.audit.append("system", "improve.rolled_back", {"id": iid})
