"""LLM'in kendi kodunu düzenlemek için kullandığı araçlar."""

from agent.self_model import get_self_model
from agent.self_editor import get_self_editor
from agent.self_test import full_test, format_result
from agent.code_memory import get_code_memory


def self_read_file(path: str, max_lines: int = 200) -> str:
    """Kendi kaynak dosyanı oku."""
    return get_self_model().describe_file(path, max_lines)


def self_edit_file(path: str, new_content: str, reason: str = "") -> str:
    """Kendi kaynak dosyanı güncelle. Sadece tam içerik yaz."""
    result = get_self_editor().propose(path, new_content, reason=reason)
    if not result.ok:
        return f"❌ {result.action}: {result.error}\n\nDiff:\n{result.diff_preview[:500]}"
    test = full_test()
    mem = get_code_memory()
    mem.record_patch(path, result.action, reason, result.diff_preview, test["overall_ok"])
    if not test["overall_ok"]:
        if result.snapshot:
            get_self_editor().rollback(path, result.snapshot)
            return f"❌ Test başarısız, rollback yapıldı.\n{format_result(test)}"
        return f"❌ Test başarısız:\n{format_result(test)}"
    return f"✅ {path} güncellendi.\n{format_result(test)}"


def self_list_files() -> str:
    """Kendi kod tabanındaki dosyalar."""
    files = get_self_model().scan()
    lines = []
    for f in sorted(files.values(), key=lambda x: x["path"]):
        prot = " 🔒" if f["protected"] else ""
        lines.append(f"{f['path']}{prot} ({f['lines']} satır)")
    return "\n".join(lines)


def self_find_symbol(name: str) -> str:
    """Sembol nerede tanımlı?"""
    hits = get_self_model().find_symbol(name)
    if not hits:
        return f"'{name}' bulunamadı."
    return "\n".join(f"- {h['file']}:{h['line']} ({h['kind']})" for h in hits)


def self_run_test() -> str:
    """Kendi testlerini çalıştır."""
    return format_result(full_test())


def self_rollback(path: str, snapshot: str) -> str:
    """Snapshot'tan geri dön."""
    ok = get_self_editor().rollback(path, snapshot)
    return "✅ Rollback OK" if ok else "❌ Rollback başarısız"


SELF_TOOLS = {
    "self_read_file": self_read_file,
    "self_edit_file": self_edit_file,
    "self_list_files": self_list_files,
    "self_find_symbol": self_find_symbol,
    "self_run_test": self_run_test,
    "self_rollback": self_rollback,
}


def execute_self_tool(name: str, kwargs: dict) -> str:
    fn = SELF_TOOLS.get(name)
    if not fn:
        return f"Bilinmeyen self tool: {name}"
    try:
        return fn(**kwargs)
    except Exception as e:
        return f"❌ {name}: {e}"

# Mevcut SELF_TOOLS sözlüğüne ekle



# ---- APK araçları (v2 — sadece 3 kritik) ----

def apk_overview(decompiled_dir: str) -> str:
    """Decompile edilmiş APK'nın yapısını özetler (dizin, manifest, sürüm)."""
    from agent.apk_tools_v2 import apk_overview as _fn
    return _fn(decompiled_dir)


def apk_read_snippet(decompiled_dir: str, rel_path: str,
                     start: int = 1, lines: int = 60) -> str:
    """Dosyanın satır aralığını okur. Büyük dosyalar için güvenli."""
    from agent.apk_tools_v2 import apk_read_snippet as _fn
    return _fn(decompiled_dir, rel_path, start, lines)


def apk_edit_snippet(decompiled_dir: str, rel_path: str,
                     old_text: str, new_text: str, reason: str = "") -> str:
    """Dosyanın bloğunu değiştirir. Snapshot + doğrulama."""
    from agent.apk_tools_v2 import apk_edit_snippet as _fn
    return _fn(decompiled_dir, rel_path, old_text, new_text, reason)


SELF_TOOLS.update({
    "apk_overview": apk_overview,
    "apk_read_snippet": apk_read_snippet,
    "apk_edit_snippet": apk_edit_snippet,
})
