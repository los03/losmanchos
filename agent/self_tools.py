"""LLM'in kendi kodunu düzenlemek için kullandığı araçlar."""

from agent.self_model import get_self_model
from agent.self_editor import get_self_editor
from agent.self_test import full_test, format_result
from agent.code_memory import get_code_memory


def self_read_file(path: str, max_lines: int = None) -> str:
    """Kendi kaynak dosyanı oku.

    Buyuk dosyalarda (500+ satir) TAM icerik yerine:
    - file_map: fonksiyon/sinif haritasi + satir araliklari
    - ilk 50 satir: import'lar ve sabitler
    dondurur. Boylece LLM dosyayi korlemesine okumaz,
    read_range(path, start, end) ile hedefli okur.
    """
    from pathlib import Path
    from config import CONFIG

    p = CONFIG.base_dir / path
    if not p.exists():
        return f"dosya yok: {path}"

    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(lines)

    # BUYUK DOSYA: harita + ilk 50 satir
    if total > 500:
        try:
            from agent.file_map import file_map
            harita = file_map(path)
        except Exception:
            harita = f"(harita alinamadi, {total} satir)"
        head = "\n".join(lines[:50])
        result = (
            f"# BUYUK DOSYA: {path} ({total} satir)\n"
            f"# TAM ICERIK YERINE HARITA + ILK 50 SATIR.\n"
            f"# Hedefli okuma icin: read_range('{path}', start, end)\n\n"
            f"{harita}\n\n"
            f"## ILK 50 SATIR\n{head}\n"
            f"## ... ({total - 50} satir daha, read_range ile al)\n"
        )
        try:
            from ui.code_display import code_block
            code_block(path, result, max_lines=80)
        except Exception:
            pass
        return result

    # KUCUK DOSYA: tamami
    content = "\n".join(lines)
    try:
        from ui.code_display import code_block
        code_block(path, content, max_lines=min(total, 20))
    except Exception:
        pass
    return content


def self_edit_file(path: str, new_content: str, reason: str = "") -> str:
    """Kendi kaynak dosyanı güncelle. Sadece tam içerik yaz."""
    # Once diff tabanli patch dene (kucuk degisiklikler icin guvenli)
    try:
        from pathlib import Path
        from config import CONFIG
        _p = CONFIG.base_dir / path
        if _p.exists():
            import difflib
            _old = _p.read_text(encoding='utf-8', errors='replace').splitlines(keepends=True)
            _new = new_content.splitlines(keepends=True)
            _sm = difflib.SequenceMatcher(None, _old, _new)
            _changes = [(t, i1, i2, j1, j2) for t, i1, i2, j1, j2 in _sm.get_opcodes() if t != 'equal']
            if 0 < len(_changes) <= 3:
                _ok = True
                for _t, _i1, _i2, _j1, _j2 in _changes:
                    _old_block = ''.join(_old[_i1:_i2])
                    _new_block = ''.join(_new[_j1:_j2])
                    if _old_block and _new_block:
                        try:
                            from agent.self_tools import patch_file
                            patch_file(path, _old_block, _new_block)
                        except Exception:
                            _ok = False
                            break
                if _ok:
                    return f'OK patch ile guncellendi: {path}'
    except Exception:
        pass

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
    """Sembolun TUM gecislerini bul (tanim + cagrilar). grep -n esdegeri."""
    from agent.self_tools import grep_symbol
    return grep_symbol(name)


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

# AJANIN "BENIM GIBI DUSUNMESI" ICIN EKLENEN ARACLAR
def read_range(path: str, start: int, end: int) -> str:
    """Dosyanin sadece [start, end] satirlarini oku (1-tabanli, dahil)."""
    from pathlib import Path as _P
    root = _P(__file__).resolve().parent.parent
    p = _P(path)
    if not p.is_absolute():
        p = root / p
    p = p.resolve()
    if not p.exists():
        raise FileNotFoundError("dosya yok: " + str(p))
    start = max(1, int(start))
    end = max(start, int(end))
    lines = p.read_text(encoding="utf-8", errors="replace").splitlines()
    total = len(lines)
    end = min(end, total)
    chunk = lines[start - 1:end]
    header = "# " + p.name + " satir " + str(start) + "-" + str(end) + " / " + str(total) + "\n"
    numbered = "\n".join(str(start + i).rjust(4) + "| " + ln for i, ln in enumerate(chunk))
    return header + numbered


def grep_symbol(name: str, extensions=(".py",), max_results: int = 200) -> str:
    """Bir sembolun tum gecis noktalarini bul (tanim + cagrilar)."""
    import re as _re
    from pathlib import Path as _P
    root = _P(__file__).resolve().parent.parent
    pattern = _re.compile(r"\b" + _re.escape(name) + r"\b")
    hits = []
    for ext in extensions:
        for py in root.rglob("*" + ext):
            parts = py.parts
            if any(x in parts for x in ("__pycache__", ".git", "node_modules")):
                continue
            try:
                lines = py.read_text(encoding="utf-8", errors="replace").splitlines()
            except Exception:
                continue
            for i, ln in enumerate(lines, 1):
                if pattern.search(ln):
                    hits.append(str(py.relative_to(root)) + ":" + str(i) + ": " + ln.strip())
                    if len(hits) >= max_results:
                        break
            if len(hits) >= max_results:
                break
    if not hits:
        return "'" + name + "' icin gecis bulunamadi."
    return "'" + name + "' icin " + str(len(hits)) + " gecis:\n" + "\n".join(hits)


def patch_file(path: str, old: str, new: str, count: int = 1) -> str:
    """Dosyada 'old' metnini 'new' ile degistir. Tum dosyayi yeniden yazmaz."""
    from pathlib import Path as _P
    root = _P(__file__).resolve().parent.parent
    p = _P(path)
    if not p.is_absolute():
        p = root / p
    p = p.resolve()
    if not p.exists():
        raise FileNotFoundError("dosya yok: " + str(p))
    # GUVENLIK: kök (repo) DIŞINDAKİ dosyalar yamanmaz. Önceden relative_to'nun
    # ValueError'ı yutuluyordu → judge/tests koruması atlanır, Termux'ta ~/.bashrc
    # gibi repo-dışı dosyalar sessizce yazılabilirdi.
    try:
        p.relative_to(root)
    except ValueError:
        raise PermissionError("kök dışı yol, agent degistiremez: " + str(p))
    try:
        from config import CONFIG as _C
        _rel = p.relative_to(root).as_posix()
        if _rel in _C.judge_files or _rel.startswith("tests/"):
            raise PermissionError("hakem/kurtarma dosyasi, agent degistiremez: " + _rel)
    except (ImportError, ValueError):
        pass
    text = p.read_text(encoding="utf-8")

    occ = text.count(old)
    if occ == 0:
        raise ValueError("'" + old[:60] + "...' dosyada bulunamadi")
    if count is not None and occ != count:
        raise ValueError("'" + old[:60] + "...' " + str(occ) + " kez geciyor, " + str(count) + " bekleniyordu. Daha spesifik bir 'old' ver.")
    new_text = text.replace(old, new, count)
    if p.suffix == ".py":
        try:
            compile(new_text, str(p), "exec")
        except SyntaxError as exc:
            raise ValueError("syntax hatasi, yazilmadi: " + str(exc))
    p.write_text(new_text, encoding="utf-8")  # geri alma: git checkout -- dosya
    return "patch uygulandi: " + str(p.relative_to(root)) + " (" + str(occ) + " -> " + str(count) + ")"


def affected_tests(path: str) -> str:
    """Bir kaynak dosyayla ilgili test dosyalarini bul."""
    from pathlib import Path as _P
    root = _P(__file__).resolve().parent.parent
    p = _P(path)
    stem = p.stem
    cands = []
    for t in root.rglob("test_" + stem + ".py"):
        cands.append(str(t.relative_to(root)))
    for t in root.rglob("test_" + stem + "_*.py"):
        cands.append(str(t.relative_to(root)))
    if not cands:
        return "'" + path + "' icin ozel test yok"
    return "ilgili testler:\n" + "\n".join(sorted(set(cands)))
