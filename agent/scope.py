"""Bug bounty KAPSAM (scope) koruması: aktif tarama yalnızca program kapsamındaki varlıklara gitsin.

Neden: crt.sh/subfinder/wayback bulduğu host'lar programın kapsamında OLMAYABİLİR (3. parti, ortak CDN, yasak
alt alan). Kapsam dışına httpx/nmap/nuclei atmak program kuralı ihlali + yasal risk. Varsayılan KONSERVATİF:
yalnız hedef alan adı ve alt alanları. Program kapsamı state/scope/<alan>.json ile genişletilir/daraltılır:
  {"in": ["*.example.com", "api.example.org", "203.0.113.0/24"],
   "out": ["admin.example.com", "*.staging.example.com", "example.com/internal"],
   "rate": 5}   # (opsiyonel) program kuralı: saniyede en çok istek; yoksa DEFAULT_RATE
Kural: OUT her zaman IN'i yener. '*.x' alt alanları kapsar (x'in kendisini DEĞİL); 'x' yalnız x'i.
"""
import ipaddress
import json
import re
from pathlib import Path
from urllib.parse import urlparse

DEFAULT_RATE = 10     # konservatif: nuclei varsayılanı (150 rps) program kurallarını kolayca aşar


def _host(s: str) -> str:
    s = (s or "").strip().lower()
    if not s:
        return ""
    u = urlparse(s if "://" in s else "//" + s)
    h = (u.hostname or "").rstrip(".")
    return h


def _path(s: str) -> str:
    s = (s or "").strip()
    u = urlparse(s if "://" in s else "//" + s)
    return u.path or ""


def _match_host(pat: str, host: str) -> bool:
    pat = pat.lower().strip().rstrip(".")
    if not pat or not host:
        return False
    if "/" in pat and re.fullmatch(r"[0-9a-fA-F:.]+/\d{1,3}", pat):      # CIDR
        try:
            return ipaddress.ip_address(host) in ipaddress.ip_network(pat, strict=False)
        except ValueError:
            return False
    if pat.startswith("*."):
        base = pat[2:]
        return host.endswith("." + base)
    return host == pat


class Scope:
    def __init__(self, inc=(), out=(), rate=None):
        self.inc = [str(x).strip() for x in inc if str(x).strip()]
        self.out = [str(x).strip() for x in out if str(x).strip()]
        try:
            self.rate = int(rate) if rate is not None and int(rate) > 0 else None
        except (TypeError, ValueError):
            self.rate = None

    def rate_limit(self) -> int:
        """Aktif tarama hız sınırı (istek/sn): program kuralı varsa o, yoksa DEFAULT_RATE."""
        return self.rate or DEFAULT_RATE

    @classmethod
    def default_for(cls, domain: str) -> "Scope":
        d = _host(domain) or domain
        return cls([d, "*." + d], [])

    @classmethod
    def load(cls, domain: str, root=None) -> "Scope":
        """state/scope/<alan>.json varsa onu, yoksa konservatif varsayılanı döndürür."""
        d = _host(domain) or domain
        p = Path(root or "state/scope") / f"{d}.json"
        try:
            j = json.loads(p.read_text(encoding="utf-8"))
            sc = cls(j.get("in") or [], j.get("out") or [], j.get("rate"))
            if sc.inc:
                return sc
        except Exception:
            pass
        return cls.default_for(d)

    def _out_hit(self, target: str) -> bool:
        h, p = _host(target), _path(target)
        for o in self.out:
            if "/" in o and not re.fullmatch(r"[0-9a-fA-F:.]+/\d{1,3}", o):       # host+yol öneki
                oh, op = _host(o), _path(o)
                if _match_host(oh, h) and (p == op or p.startswith(op.rstrip("/") + "/")):
                    return True
            elif _match_host(o, h):
                return True
        return False

    def allows(self, target: str) -> bool:
        h = _host(target)
        if not h or self._out_hit(target):
            return False
        return any(_match_host(i, h) for i in self.inc)

    def filter(self, items, key=None):
        """(izinli, düşen) listeleri döndürür; sıra korunur. key: öğeden host/URL çıkaran fonksiyon."""
        ok, drop = [], []
        for it in items:
            (ok if self.allows(key(it) if key else it) else drop).append(it)
        return ok, drop

    def describe(self) -> str:
        return f"kapsam: in={self.inc or '-'} out={self.out or '-'} hız={self.rate_limit()}/sn"


def _main(argv=None) -> int:
    """python -m agent.scope show <alan> | set <alan> --in a,b --out c,d | check <alan> <url>"""
    import sys
    a = sys.argv[1:] if argv is None else list(argv)
    if len(a) < 2:
        print(__doc__ and "kullanım: show <alan> | set <alan> --in a,b [--out c,d] [--rate N] | check <alan> <url>")
        return 1
    cmd, dom = a[0], a[1]
    if cmd == "set":
        def lst(flag):
            return [x for x in a[a.index(flag) + 1].split(",") if x] if flag in a else []
        p = Path("state/scope") / f"{_host(dom) or dom}.json"
        p.parent.mkdir(parents=True, exist_ok=True)
        doc = {"in": lst("--in"), "out": lst("--out")}
        if "--rate" in a:
            doc["rate"] = int(a[a.index("--rate") + 1])
        p.write_text(json.dumps(doc, indent=2), encoding="utf-8")
        print("yazıldı:", p)
    sc = Scope.load(dom)
    if cmd == "check" and len(a) > 2:
        print("KAPSAMDA" if sc.allows(a[2]) else "KAPSAM DIŞI")
        return 0 if sc.allows(a[2]) else 2
    print(sc.describe())
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
