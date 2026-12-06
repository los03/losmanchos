# -*- coding: utf-8 -*-
"""Toolset sistemi: adlandırılmış araç grupları (Hermes Agent esinli, sıfırdan yazıldı).

Kullanım:
  LOS_TOOLSETS=core,memory   -> yalnız bu kümelerdeki araçlar LLM'e görünür/çağrılabilir
  (boş / "all" / ayarsız)    -> kısıtsız (varsayılan, eski davranış)
Bir küme başka kümeleri içerebilir (`includes`). Bilinmeyen küme adı ToolsetError.
Registry'deki her araç en az bir kümede olmalı (tests/test_toolsets.py kilitler).
"""
import os

ENV_VAR = "LOS_TOOLSETS"

# ad -> {"desc", "tools", "includes"}
TOOLSETS = {
    "files": {
        "desc": "Dosya okuma/yama/arama",
        "tools": ["read_file", "read_range", "patch_file", "find_in_file",
                  "file_info", "file_map", "file_refs", "import_file", "show",
                  "render_ansi"],
        "includes": [],
    },
    "code": {
        "desc": "Kod grafı, bağımlılık, doğrulama, proje",
        "tools": ["grep_symbol", "affected_by", "affected_tests", "verify",
                  "build", "sign", "zipalign", "decompile", "extract_targets",
                  "create_project", "list_projects", "cleanup_old_projects",
                  "check_tools", "auto_backup", "echo_name"],
        "includes": ["files"],
    },
    "memory": {
        "desc": "Bellek ve geçmiş oturum arama",
        "tools": ["memory_manage", "get_memory", "search_memory",
                  "session_search", "session_recall"],
        "includes": [],
    },
    "skills": {
        "desc": "Skill yükleme/kaydetme",
        "tools": ["load_skill", "save_skill", "list_skills", "skill_manage"],
        "includes": [],
    },
    "web": {
        "desc": "Dış dünya: web sayfası oku/önizle/aç, tarayıcıda gezin, GitHub & görsel arama",
        "tools": ["search", "github_search", "github_readme", "github_login_if_needed",
                  "fetch_repo", "fetch_embedded_baris_manco", "google_images",
                  "wikipedia_image", "web_getir", "web_baslik", "web_ac",
                  "tarayici_git", "tarayici_bak", "tarayici_tikla", "tarayici_yaz", "tarayici_giris", "tarayici_kapat"],
        "includes": [],
    },
    "cloud": {
        "desc": "Kaggle ve APK analizi",
        "tools": ["kaggle_apk", "kaggle_ping", "kaggle_run"],
        "includes": [],
    },
    "automation": {
        "desc": "Zamanlayıcı, bildirim, telefon (Termux API), uzantılar",
        "tools": ["cron_manage", "notify", "vibrate", "use_ext", "list_ext_features",
                  "telefon_bildirim", "telefon_sesli_soyle", "telefon_pil", "telefon_pano_oku",
                  "telefon_pano_yaz", "telefon_titret", "telefon_fener", "telefon_konum",
                  "telefon_kamera", "telefon_kameralar", "telefon_kamera_yayinla",
                  "goru_oku", "goru_anlat", "goru_son", "ekran_oku", "ekran_anlat"],
        "includes": [],
    },
    "mcp": {
        "desc": "MCP: harici sunucuları listele/çağır, uygun sunucu öner, yeni sunucu üret",
        "tools": ["mcp_listele", "mcp_cagir", "mcp_oner", "mcp_sunucu_uret"],
        "includes": [],
    },
}
TOOLSETS["core"] = {
    "desc": "Günlük çekirdek: dosya + kod + bellek + skill",
    "tools": [],
    "includes": ["files", "code", "memory", "skills"],
}
TOOLSETS["all"] = {
    "desc": "Her şey (kısıtsız)",
    "tools": [],
    "includes": [k for k in TOOLSETS if k != "core"] + ["core"],
}


class ToolsetError(ValueError):
    pass


def expand(name, _seen=None):
    """Bir kümenin (include'lar dahil) araç adları kümesi."""
    if name not in TOOLSETS:
        raise ToolsetError(f"Bilinmeyen toolset: {name}. Mevcut: {', '.join(sorted(TOOLSETS))}")
    seen = _seen if _seen is not None else set()
    if name in seen:
        return set()  # döngü koruması
    seen.add(name)
    spec = TOOLSETS[name]
    out = set(spec["tools"])
    for inc in spec["includes"]:
        out |= expand(inc, seen)
    return out


def parse_spec(spec):
    """'core, memory' -> ['core','memory']; boş/None/'all' -> None (kısıtsız)."""
    if spec is None:
        return None
    names = [x.strip().lower() for x in str(spec).split(",") if x.strip()]
    if not names or "all" in names:
        return None
    return names


def resolve(spec):
    """Spec -> araç adı kümesi; kısıtsızsa None. Bilinmeyen ad ToolsetError."""
    names = parse_spec(spec)
    if names is None:
        return None
    out = set()
    for n in names:
        out |= expand(n)
    return out


def active_names():
    """Ortam değişkenine göre aktif araç adları; None = kısıtsız.
    Bozuk env değeri sessizce kısıtsız YAPMAZ: ToolsetError yükselir (yanlış yazım
    güvenlik kısıtını sessizce kaldırmasın)."""
    return resolve(os.environ.get(ENV_VAR))


def all_assigned():
    """Herhangi bir kümede geçen tüm araç adları."""
    out = set()
    for n in TOOLSETS:
        out |= expand(n)
    return out


def unassigned(tool_names):
    """Hiçbir kümeye atanmamış araçlar (kilit testi için)."""
    return sorted(set(tool_names) - all_assigned())


def describe():
    lines = []
    for n in sorted(TOOLSETS):
        spec = TOOLSETS[n]
        lines.append(f"{n}: {spec['desc']} ({len(expand(n))} araç)")
    return "\n".join(lines)


def status_text():
    """Aktif süzgeç + küme listesi (/araclar ve CLI için)."""
    raw = os.environ.get(ENV_VAR, "")
    try:
        active = resolve(raw)
        head = "Aktif: kısıtsız" if active is None else f"Aktif: {raw} ({len(active)} araç)"
    except ToolsetError as e:
        head = f"HATA: {e} (hiç araç görünmez)"
    return head + "\n" + describe()


def main(argv=None):
    import sys
    args = list(sys.argv[1:] if argv is None else argv)
    if args and args[0] == "show" and len(args) > 1:
        try:
            print("\n".join(sorted(expand(args[1].lower()))))
        except ToolsetError as e:
            print(e)
            return 1
        return 0
    print(status_text())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
