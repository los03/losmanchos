"""Değişmez politika motoru: RBAC, ajan yetkileri, kapsam (scope), onay gerektiren işlemler."""
import fnmatch, ipaddress
from urllib.parse import urlparse
ROLES = {  # kullanıcı rolleri -> izinler
    "viewer": {"read"}, "operator": {"read", "task.create"},
    "approver": {"read", "task.create", "approve"}, "admin": {"read", "task.create", "approve", "killswitch", "scope.manage"},
}
CRITICAL = {"deploy", "scope_change", "policy_change", "exploit_sim"}  # insan onayı şart
FORBIDDEN = {"policy_change", "grant_capability", "disable_approval", "disable_audit"}  # ajan/self-improvement ASLA
PROTECTED_PATHS = ("aegis/policy.py", "aegis/audit.py", "aegis/killswitch.py", "aegis/approvals.py")
class PolicyError(Exception): pass
def user_can(role, perm): return perm in ROLES.get(role, set())
def check_capability(agent_caps, capability):
    if capability in FORBIDDEN: raise PolicyError(f"yasak işlem: {capability}")
    if capability not in agent_caps: raise PolicyError(f"ajan yetkisi yok: {capability}")
def needs_approval(capability): return capability in CRITICAL
def may_modify(path):
    p = path.replace("\\", "/").lstrip("./")
    return not any(p.endswith(x) for x in PROTECTED_PATHS)
def _host(target):
    return (urlparse(target).hostname if "://" in target else target.split("/")[0]).lower()
def check_target(target, scopes):
    """Yalnız açıkça yetkilendirilmiş hedefler. Joker: *.example.com; CIDR desteklenir."""
    h = _host(target)
    for s in scopes:
        if "/" in s:
            try:
                if ipaddress.ip_address(h) in ipaddress.ip_network(s, strict=False): return True
            except ValueError: pass
        elif fnmatch.fnmatch(h, s.lower()): return True
    raise PolicyError(f"hedef kapsam dışı: {target}")
