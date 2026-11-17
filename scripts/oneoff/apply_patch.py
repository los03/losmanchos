"""AST tabanli patch: fonksiyon adi ver, tamamini degistir."""
import ast
import sys
from pathlib import Path


def replace_function(file_path: str, func_name: str, new_code: str) -> bool:
    """Dosyadaki func_name fonksiyonunu new_code ile degistir."""
    path = Path(file_path)
    if not path.exists():
        print(f"HATA: {file_path} yok")
        return False

    source = path.read_text(encoding="utf-8")
    try:
        tree = ast.parse(source)
    except SyntaxError as e:
        print(f"HATA: {file_path} syntax: {e}")
        return False

    target = None
    for node in ast.walk(tree):
        if isinstance(node, ast.FunctionDef) and node.name == func_name:
            target = node
            break

    if target is None:
        print(f"HATA: {func_name} bulunamadi")
        return False

    try:
        new_tree = ast.parse(new_code.strip())
    except SyntaxError as e:
        print(f"HATA: yeni kod syntax: {e}")
        return False

    if not new_tree.body or not isinstance(new_tree.body[0], ast.FunctionDef):
        print("HATA: yeni kod bir fonksiyon degil")
        return False

    lines = source.splitlines(keepends=True)
    start = target.lineno - 1
    end = target.end_lineno
    old_indent = len(lines[start]) - len(lines[start].lstrip())

    new_lines = new_code.strip().splitlines()
    new_indented = []
    for i, line in enumerate(new_lines):
        if i == 0:
            new_indented.append(" " * old_indent + line.lstrip() + "\n")
        elif line.strip():
            # Diger satirlar: oldugu gibi (kendi indent'i korunur)
            new_indented.append(line + "\n")
        else:
            new_indented.append("\n")

    new_source = "".join(lines[:start]) + "".join(new_indented) + "".join(lines[end:])
    try:
        ast.parse(new_source)
    except SyntaxError as e:
        print(f"HATA: yeni dosya syntax: {e}")
        return False

    path.write_text(new_source, encoding="utf-8")
    print(f"OK: {file_path}::{func_name} degistirildi")
    return True


def replace_string(file_path: str, old: str, new: str) -> bool:
    """String degistir (kucuk degisiklikler icin)."""
    path = Path(file_path)
    if not path.exists():
        print(f"HATA: {file_path} yok")
        return False
    source = path.read_text(encoding="utf-8")
    if old not in source:
        print(f"HATA: hedef string bulunamadi")
        return False
    source = source.replace(old, new, 1)
    try:
        ast.parse(source) if file_path.endswith(".py") else None
    except SyntaxError as e:
        print(f"HATA: syntax: {e}")
        return False
    path.write_text(source, encoding="utf-8")
    print(f"OK: {file_path} string degistirildi")
    return True


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", required=True)
    parser.add_argument("--func", help="Fonksiyon adi (varsa)")
    parser.add_argument("--old", help="Eski string (func yoksa)")
    parser.add_argument("--new", help="Yeni string")
    parser.add_argument("--code-file", help="Yeni fonksiyon kodu (dosya)")
    args = parser.parse_args()

    if args.func:
        if not args.code_file:
            print("HATA: --func icin --code-file gerekli")
            sys.exit(1)
        code = Path(args.code_file).read_text()
        ok = replace_function(args.file, args.func, code)
    elif args.old and args.new:
        ok = replace_string(args.file, args.old, args.new)
    else:
        print("Kullanim: --func + --code-file VEYA --old + --new")
        sys.exit(1)
    sys.exit(0 if ok else 1)
