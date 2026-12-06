import time
import os
import re
import signal
import subprocess
import logging
from pathlib import Path

from config import CONFIG
from agent import safety
from tools import backup as backup_mod
from tools import net as net_mod
from tools import sanitize as san_mod

log = logging.getLogger("los.executor")

ANSI_RE = re.compile(r"\x1b\[[0-9;]*[mGKHF]")


class ExecResult:
    def __init__(self, command: str, output: str, exit_code: int,
                 timed_out: bool = False, skipped: str = ""):
        self.command = command
        self.output = output
        self.exit_code = exit_code
        self.timed_out = timed_out
        self.skipped = skipped
        self.backups = []

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and not self.skipped

    def truncated(self, lines: int = 40) -> str:
        if not self.output:
            return ""
        out = self.output.split("\n")
        if len(out) <= lines:
            return self.output
        half = lines // 2
        return "\n".join(
            out[:half]
            + [f"... ({len(out) - lines} satır) ..."]
            + out[-half:]
        )


DRY_RUN_PATTERNS = [
    r"^\s*rm\s",            # sadece başta rm
    r"^\s*mv\s",            # sadece başta mv
    r"^\s*cp\s+.*\s+\S+\s*$",  # cp (hedef üzerine yazma riski)
    # /dev/null, /dev/stdout, /dev/stderr, /tmp, \$HOME guvenli — muaf
    r"\s>\s*/(?!dev/(null|stdout|stderr)|tmp/)",  # / ile baslayan (guvenli olanlar haric)
    r"\s>>\s*/(?!dev/(null|stdout|stderr)|tmp/)",
]

# Salt-okunur analiz komutlari — dry-run'a hic takilmaz
SAFE_READONLY_PREFIXES = (
    "jadx ", "apktool d", "apktool b", "aapt ", "unzip -l", "unzip -p",
    "zipinfo ", "file ", "grep ", "find ", "ls ", "cat ", "head ", "tail ",
    "wc ", "sed -n", "awk ", "strings ", "which ", "readlink ",
)


_RO_UNSAFE = re.compile(
    r"(-delete\b|-exec(dir)?\b|-ok(dir)?\b|\bsystem\s*\(|\bsed\s+(-\w*i|.*\bw\s)"
    r"|(?<![0-9&])>>?(?!\s*/dev/(null|stdout|stderr)|&))"
)


def _is_safe_readonly(cmd: str) -> bool:
    """Tek, salt-okunur komut. Zincir/yönlendirme/-delete/-exec varsa False."""
    c = cmd.strip().lower()
    if not any(c.startswith(p) for p in SAFE_READONLY_PREFIXES):
        return False
    if re.search(r"(;|&&|\|\||`|\$\(|\n)", c):
        return False
    return not _RO_UNSAFE.search(c)

DEP_PATTERNS = [
    (r"\bapktool\b", "apktool"),
    (r"\bzipalign\b", "zipalign"),
    (r"\bapksigner\b", "apksigner"),
    (r"\bkeytool\b", "keytool"),
    (r"\bjava\b", "java"),
    (r"\bgit\b", "git"),
    (r"\bpip\b", "pip"),
    (r"\bnode\b", "node"),
]


_FIND_RO_EXEC = {"wc", "cat", "head", "tail", "grep", "ls", "stat", "file", "du",
                 "md5sum", "sha1sum", "sha256sum", "basename", "dirname"}
_FIND_EXEC_RE = re.compile(r"-exec(?:dir)?\s+([A-Za-z0-9_]+)((?:\s+-[\w-]+)*)\s+\{\}\s*(?:\+|\\;?|;)")


def _find_exec_readonly(cmd: str) -> bool:
    """`find ... -exec <salt-okunur komut> [-bayrak] {} + | \\;` -> True.
    Dar tutuldu: komut adı beyaz listede olmalı (yol/`sh -c` yok), -delete/-ok/-fprint*/-fls
    ve yönlendirme yok, HER -exec buna uymalı. Şüphede False (= riskli)."""
    if re.search(r"-delete\b|-ok(dir)?\b|-fprint|-fls\b|[<>]", cmd):
        return False
    n_exec = len(re.findall(r"-exec(?:dir)?\b", cmd))
    ok = [m for m in _FIND_EXEC_RE.finditer(cmd) if m.group(1) in _FIND_RO_EXEC]
    return n_exec > 0 and len(ok) == n_exec


def _is_destructive_legacy(cmd: str) -> bool:
    """Yıkıcı komut mu? (cat > dosya << EOF muaf)

    Python3 muafiyeti KALDIRILDI — `python3 -c` içinde os.remove,
    shutil.rmtree, subprocess gibi tehlikeli çağrılar ayrıca kontrol edilir.
    Süreç öldürme komutları (kill/pkill/killall) dry-run korumasındadır.
    """
    # find -delete / -exec / -ok yazma-silme yapar (yalnız salt-okunur -exec komutu muaf)
    if re.search(r"\bfind\b.*(-delete\b|-exec(dir)?\b|-ok(dir)?\b)", cmd):
        if not _find_exec_readonly(cmd):
            return True
    # Salt-okunur analiz komutlari guvenli
    if _is_safe_readonly(cmd):
        return False
    # cat > dosya << EOF — SADECE guvenli hedeflere yazimda muaf
    # /etc, /bin, /usr, /boot gibi sistem dizinlerine yazim dry-run gerektirir
    m = re.search(r"cat\s*>\s*(\S+).*<<", cmd)
    if m:
        target = m.group(1)
        if re.match(r"^(/tmp/|\$HOME|~/|/sdcard/|/data/data/com\.termux)", target):
            return False
        # sistem dizinleri veya goreli yol -> dry-run
    # Süreç öldürme komutları — dry-run koruması (kullanıcı onayı gerekir)
    if re.search(r"^\s*(kill|pkill|killall)\b", cmd):
        return True
    # python3 -c ile tehlikeli çağrılar (os.remove, shutil, subprocess, eval, exec)
    if re.search(r"python3?\s+(-c|-m)\s", cmd):
        dangerous_py = re.search(
            r"\b(os\.remove|os\.rmdir|os\.unlink|os\.system|shutil\.rmtree|"
            r"subprocess\.(run|call|Popen|check_output)|\beval\s*\(|\bexec\s*\()",
            cmd,
        )
        if dangerous_py:
            return True
        # Sade script çalıştırma (python3 script.py) güvenli kabul edilir
        return False
    # Geri kalanlar için dry-run kontrolü
    return any(re.search(p, cmd) for p in DRY_RUN_PATTERNS)


BLOCK_PATTERNS = [
    r"\brm\s+(-[a-zA-Z]+\s+)+(/|/\*|~|~/|~/\*|\$HOME|\$HOME/|/sdcard|/sdcard/|/sdcard/\*|/data|/data/)(\s|$|;|&)",
    r"\bdd\b[^\n]*\bof=/dev/",
    r"\bmkfs(\.\w+)?\b",
    r":\(\)\s*\{",
    r"\b(curl|wget)\b[^|;\n]*\|\s*(sudo\s+)?(ba|z)?sh\b",
    r">\s*/dev/(sd[a-z]|block|mmcblk)",
    r"\bchmod\s+-R\s+0?777\s+/(\s|$)",
]


_HEREDOC_RE = re.compile(r"(<<-?\s*['\"]?(\w+)['\"]?[^\n]*)\n.*?\n\s*\2\b", re.S)
_SEG_SPLIT = re.compile(r"\s*(?:;|&&|\|\||\||\n)\s*")
_XARGS_DESTRUCT = re.compile(r"\bxargs\b.*\b(rm|mv|kill|shred)\b")
_ANY_DESTRUCT = re.compile(r"(^|[\s;&|(])(rm|mv|kill|pkill|killall|shred)\s")


# ─── Termux /tmp düzeltmesi ───────────────────────────────────────────
# Termux'ta /tmp YAZILAMAZ (nmap -oN /tmp/x, mkdir /tmp/gb -> Permission denied).
# /tmp yazılabilir değilse komuttaki /tmp referanslarını ajanın kendi yazılabilir
# geçici dizinine çeviririz. Masaüstü/sandbox'ta /tmp yazılabilir -> dokunmayız.
def _writable_tmp():
    try:
        if os.access("/tmp", os.W_OK):
            return None  # /tmp zaten yazılabilir, çeviri gerekmez
    except Exception:
        pass
    d = CONFIG.work_dir / ".tmp"
    try:
        d.mkdir(parents=True, exist_ok=True)
    except Exception:
        return None
    return d


_TMP_DIR = _writable_tmp()
# /tmp -> yeni dizin. Sadece dizin olarak kullanıldığı yerler (/, boşluk, sonu, tırnak).
# Başında yol karakteri varsa (\w . ~ } / -) bu /tmp KÖK değil bir alt dizindir ($PREFIX/tmp, usr/tmp): dokunma.
_TMP_RE = re.compile(r"""(?<![\w.~}/-])/tmp(?=/|\s|$|["')])""")


def fix_tmp(command: str, tmp_dir=None):
    """Komuttaki /tmp'yi yazılabilir dizine çevir (Termux). Çeviri yoksa aynen döner."""
    d = tmp_dir if tmp_dir is not None else _TMP_DIR
    if not d or "/tmp" not in command:
        return command
    return _TMP_RE.sub(str(d).rstrip("/"), command)


def classify_risk(cmd: str) -> str:
    """'safe' | 'confirm' | 'block'. block: geri donusu olmayan, hic calistirilmaz.

    Bileşik komutlar (a; b, a && b, a | b, $(...)) parça parça değerlendirilir:
    tek bir parça bile yıkıcıysa tümü 'confirm' olur.
    """
    for pat in BLOCK_PATTERNS:
        if re.search(pat, cmd):
            return "block"
    flat = _HEREDOC_RE.sub(r"\1", cmd)          # heredoc gövdesini atla
    if "`" in flat or "$(" in flat:
        return "confirm"                          # komut ornekleme: icerik gorunmez
    if _XARGS_DESTRUCT.search(flat):
        return "confirm"
    segs = [x for x in _SEG_SPLIT.split(flat) if x.strip()]
    if len(segs) > 1 and _ANY_DESTRUCT.search(flat):
        return "confirm"
    for seg in (segs or [flat]):
        if _is_destructive_legacy(seg):
            return "confirm"
    return "safe"


def _is_destructive(cmd: str) -> bool:
    """Geriye uyumlu: confirm veya block -> True."""
    return classify_risk(cmd) != "safe"


def _risk_log(cmd: str, level: str) -> None:
    try:
        lf = Path(__file__).parent.parent / "state" / "risk.log"
        lf.parent.mkdir(parents=True, exist_ok=True)
        with open(lf, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%dT%H:%M:%S')}] {level} | {cmd[:200]!r}\n")
    except Exception:
        pass


def _dry_run_preview(cmd: str) -> str:
    lines = ["🔍 Dry run:"]
    for m in re.finditer(r"\b(rm|mv)\s+(-\w+\s+)?(\S+)", cmd):
        target = m.group(3)
        lines.append(f"  Hedef: {target}")
        try:
            p = Path(target) if target.startswith("/") else (CONFIG.work_dir / target)
            if p.exists():
                if p.is_file():
                    lines.append(f"    Dosya: {p.stat().st_size} bayt")
                else:
                    lines.append(f"    Dizin: {len(list(p.iterdir()))} öğe")
            else:
                lines.append(f"    (yok)")
        except Exception:
            pass
    return "\n".join(lines)


def _check_deps(cmd: str) -> list:
    import re, subprocess
    missing = []
    for pattern, tool in DEP_PATTERNS:
        if re.search(pattern, cmd):
            try:
                r = subprocess.run(["which", tool], capture_output=True, timeout=3)
                if r.returncode != 0:
                    missing.append(tool)
            except Exception:
                pass
    return missing


_ERR_LINE_RE = re.compile(r"error|warning|fail|exception|denied|refused|traceback|"
                          r"hata|uyar|başarısız|reddedildi|⚠|✗|❌", re.I)


def crush_output(out: str, max_lines: int = 200) -> str:
    """Token Crusher (EGC/PaiCLI esinli): araç çıktısını LLM'e vermeden sıkıştır.
    - Üst üste tekrar eden aynı satırları '(×N)' diye birleştir.
    - Çok uzunsa: hata/uyarı satırlarını KORUYARAK kırp (önemli sinyal kaybolmasın).
    Saf regex/stdlib; DeepSeek token maliyetini düşürür. Davranış değiştirmez (sadece metin)."""
    if not out or "\n" not in out:
        return out
    lines = out.split("\n")
    # 1) üst üste tekrarları birleştir
    collapsed, i = [], 0
    while i < len(lines):
        j = i
        while j + 1 < len(lines) and lines[j + 1] == lines[i]:
            j += 1
        n = j - i + 1
        collapsed.append(lines[i] + (f"   (×{n})" if n >= 3 else ""))
        if n == 2:
            collapsed.append(lines[i])   # 2 tekrar: aynen bırak
        i = j + 1
    if len(collapsed) <= max_lines:
        return "\n".join(collapsed)
    # 2) uzunsa: baş + hata/uyarı satırları + son, ortayı at
    head = collapsed[:max_lines // 2]
    tail = collapsed[-max_lines // 4:]
    mid = [ln for ln in collapsed[max_lines // 2:-max_lines // 4] if _ERR_LINE_RE.search(ln)]
    mid = mid[:max_lines // 4]
    dropped = len(collapsed) - len(head) - len(mid) - len(tail)
    out2 = head
    if mid:
        out2 += [f"   ... ({dropped} satır atlandı, önemli/hata satırları korundu) ..."] + mid
    else:
        out2 += [f"   ... ({dropped} satır atlandı) ..."]
    out2 += tail
    return "\n".join(out2)


_MEM_CACHE = {"mem": None}


def _known_fix(error_text: str) -> str:
    """Geçmişte bu hataya bulunan çözümü döndür (varsa). Memory tek sefer yüklenir."""
    try:
        if _MEM_CACHE["mem"] is None:
            from agent import memory as _m
            _MEM_CACHE["mem"] = _m.Memory()
        return _MEM_CACHE["mem"].lookup_solution(error_text) or ""
    except Exception:
        return ""


def _gate(command: str, dry_run: bool):
    """Çalıştırma öncesi kapılar: güvenlik, risk, confirm modu, dry-run, bağımlılık, ağ.
    Dönüş: (komut, erken_sonuç|None, confirm_notu)."""
    ok, msg = safety.check(command)
    if not ok:
        return command, ExecResult(command, msg, 1, skipped=msg), ""

    # Termux: /tmp yazılamaz -> yazılabilir dizine çevir (komut çalışmadan önce)
    command = fix_tmp(command)

    _risk = classify_risk(command)
    if _risk == "block":
        _risk_log(command, "BLOCK")
        return command, ExecResult(command, "Komut engellendi (geri donusu olmayan islem)", 1,
                                   skipped="block"), ""

    # "confirm" davranışı (LOS_CONFIRM / CONFIG.confirm_mode):
    #   "run" (varsayılan, otonom): çalıştır ama işaretle (sessiz no-op DEĞİL)
    #   "block": riskli komutu engelle
    #   "preview": eski davranış, sadece önizle (çalıştırma)
    note = ""
    if _risk == "confirm":
        _risk_log(command, "CONFIRM")
        _mode = getattr(CONFIG, "confirm_mode", "run")
        if _mode == "block":
            return command, ExecResult(command, "Riskli komut engellendi (LOS_CONFIRM=block)", 1,
                                       skipped="confirm-block"), ""
        if _mode == "preview":
            return command, ExecResult(command, _dry_run_preview(command), 0, skipped="dry-run"), ""
        note = "⚠ riskli komut çalıştırıldı (geri alma: git / yedek)\n"

    # Dry run (yalnızca açıkça istendiğinde önizle)
    if dry_run:
        return command, ExecResult(command, _dry_run_preview(command), 0, skipped="dry-run"), ""

    missing = _check_deps(command)
    if missing:
        return command, ExecResult(
            command,
            f"Eksik araç: {', '.join(missing)}. Kur: pkg install {' '.join(missing)}",
            1, skipped=f"eksik: {', '.join(missing)}"), ""

    if net_mod.needs_network(command) and not net_mod.is_online():
        return command, ExecResult(command, "İnternet yok, komut ertelendi", 1,
                                   skipped="internet yok"), ""
    return command, None, note


def _run_background(command: str, cwd) -> ExecResult:
    """apktool d/b: arka planda çalıştır, log'a yaz; hızlı bittiyse çıktıyı döndür."""
    log_file = CONFIG.work_dir / "_apktool.log"
    with open(log_file, "w") as lf:
        proc = subprocess.Popen(
            command,
            shell=True,
            cwd=str(cwd),
            stdout=lf,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            preexec_fn=os.setsid,
        )
    time.sleep(3)  # Kısa bekle, başladı mı?
    if proc.poll() is None:
        return ExecResult(command, f"⏳ Arka planda başladı (PID {proc.pid}). Log: {log_file}", 0)
    out = log_file.read_text() if log_file.exists() else ""
    return ExecResult(command, out[:2000], proc.returncode)


def _exec_foreground(command: str, cwd, timeout):
    """Komutu çalıştır. Dönüş: (başlatma_hatası_sonucu|None, çıktı, kod, zaman_aşımı)."""
    try:
        proc = subprocess.Popen(
            command,
            shell=True,
            cwd=str(cwd),
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            stdin=subprocess.DEVNULL,
            text=True,
            bufsize=1,
            preexec_fn=os.setsid,
        )
    except Exception as e:
        return ExecResult(command, f"Başlatma hatası: {e}", 1), "", 1, False
    try:
        out, _ = proc.communicate(timeout=timeout)
        return None, out, proc.returncode, False
    except subprocess.TimeoutExpired:
        try:
            os.killpg(os.getpgid(proc.pid), signal.SIGKILL)
        except Exception:
            proc.kill()
        out, _ = proc.communicate()
        return None, out, -1, True


def _limit_output(command: str, out: str) -> str:
    """Akıllı çıktı sınırı: grep/find/ls/cat büyük listeler LLM'i boğar -> kısa özet + filtre talimatı."""
    SMART_LIMIT = 30
    lines = out.split("\n") if out else []
    first_word = (command.strip().split() or [""])[0]
    if (first_word in ("cat", "head", "tail", "sed", "awk")
            and len(lines) > SMART_LIMIT):
        return "\n".join(lines[:SMART_LIMIT]) + (
            f"\n\n⚠️  TOPLAM: {len(lines)} satır (ilk {SMART_LIMIT} gösterildi)\n"
            f"💡 TÜM dosyayı okuma! `apk_read_snippet` ile hedefli oku (start, lines)."
        )
    if (first_word in ("grep", "find", "ls", "rg", "tree")
            and len(lines) > SMART_LIMIT):
        rest = len(lines) - SMART_LIMIT
        return "\n".join(lines[:SMART_LIMIT]) + (
            f"\n\n⚠️  TOPLAM: {len(lines)} satır (ilk {SMART_LIMIT} gösterildi, "
            f"{rest} daha var)\n"
            f"💡 Daha SPESİFİK pattern dene veya `| head -20` / `| grep 'pattern'` ekle."
        )
    if len(out) > CONFIG.output_limit:
        return out[:CONFIG.output_limit] + "\n... (çıktı sınırı aşıldı)"
    return out


def _retry_missing_module(command, out, cwd, timeout, timed_out, backups, result):
    """ModuleNotFoundError: yerel modülse repo kökü PYTHONPATH ile, değilse pip kurup komutu tekrar dener.
    Dönüş: (gerekirse yenilenmiş) ExecResult."""
    import re as _re
    m = _re.search(r"No module named '?([\w.\-]+)'?", out)
    if not m:
        return result
    from agent import pipguard as _pg
    missing_mod = m.group(1)
    _act, _det = _pg.decide(missing_mod, cwd)
    if _act == "skip":
        print(f"  ⏭ {missing_mod}: kurulmadı ({_det})")
        return result
    if _act == "local":
        # Yerel modül: PyPI'dan kurma; repo kökü PYTHONPATH'te olacak şekilde yeniden dene
        print(f"  📂 {missing_mod} yerel modül; repo kökü PYTHONPATH'e eklenip tekrar deneniyor...")
        retry_out, retry_code = _run_shell(_pg.with_repo_path(command), cwd, timeout)
        if retry_code == 0 or "No module named" not in retry_out:
            result = ExecResult(command, retry_out.rstrip(), retry_code, timed_out)
            result.backups = backups
        return result
    missing_mod = _det
    print(f"  📦 Eksik kütüphane tespit edildi: {missing_mod}. Kuruluyor...")
    install_cmd = _pg.install_cmd(missing_mod)
    install_out, install_code = _run_shell(install_cmd, cwd, timeout=120)
    if install_code != 0:
        print(f"  ❌ {missing_mod} kurulamadı: {install_out[:200]}")
        return result
    print(f"  ✅ {missing_mod} kuruldu. Komut tekrar deneniyor...")
    retry_out, retry_code = _run_shell(command, cwd, timeout)
    result = ExecResult(command, retry_out.rstrip(), retry_code, timed_out)
    result.backups = backups
    if retry_code == 0:  # Öğren: bu hata -> bu çözüm (bir dahaki sefere _known_fix hatırlatır)
        try:
            if _MEM_CACHE["mem"] is None:
                from agent import memory as _m
                _MEM_CACHE["mem"] = _m.Memory()
            _MEM_CACHE["mem"].add_error(
                f"No module named '{missing_mod}'", solution=install_cmd, command=command)
        except Exception:
            pass
    return result


# Termux:API uygulamasına bağımlı komutlar: uygulama yoksa/yanıt vermezse ASILIR.
# Açık timeout verilmediyse bunları kısa tavana çek (200s yerine ~20s'de düş).
_HANG_CAP = 20
_HANG_RE = re.compile(r"(?:^|[;&|\n(])\s*(?:sudo\s+|env\s+\S+=\S+\s+)?termux-[a-z][a-z0-9-]*")


def _hang_prone(command: str) -> bool:
    """Termux:API komutu (battery/location/sensor/clipboard...) -> uygulama yanıt
    vermezse bloklar. Hızlı termux- araçları zaten tavanın altında biter, zarar yok."""
    return bool(_HANG_RE.search(command or ""))


def run(command: str, cwd: Path = None, timeout: int = None,
        dry_run: bool = False) -> ExecResult:
    from agent import showmode as _sm
    if _sm.active():
        return ExecResult(command, _sm.MSG, 126, skipped=_sm.MSG)
    command, early, _confirm_note = _gate(command, dry_run)
    if early is not None:
        return early

    backups = backup_mod.auto_backup(command)  # Otomatik yedek (yıkıcıysa)
    cwd = cwd or CONFIG.work_dir
    _explicit_timeout = timeout is not None
    timeout = timeout or CONFIG.cmd_timeout
    if not _explicit_timeout and _hang_prone(command):
        timeout = min(timeout, _HANG_CAP)   # asılı Termux:API komutu 200s beklemesin

    if "apktool d" in command or "apktool b" in command:
        return _run_background(command, cwd)

    failed, out, code, timed_out = _exec_foreground(command, cwd, timeout)
    if failed is not None:
        return failed

    out = ANSI_RE.sub("", out or "")
    out = san_mod.clean(out)
    out = crush_output(out)   # Token Crusher: tekrar eden satırları birleştir (token tasarrufu)
    out = _limit_output(command, out)

    if timed_out:
        out += f"\n⏱ Zaman aşımı ({timeout}s)"
    if backups:
        out += f"\n💾 {len(backups)} yedek alındı"

    # Proaktif: hata verdiyse geçmişte bulunan çözümü hatırlat (varsa)
    if code != 0 and out:
        _fix = _known_fix(out)
        if _fix:
            out = out.rstrip() + f"\n💡 Bilinen çözüm (geçmişten): {_fix[:200]}"

    result = ExecResult(command, (_confirm_note + out).rstrip(), code, timed_out)
    result.backups = backups

    if "ModuleNotFoundError" in out or "No module named" in out:
        result = _retry_missing_module(command, out, cwd, timeout, timed_out, backups, result)
    return result


def _run_shell(cmd, cwd, timeout):
    """Yardımcı fonksiyon: komutu çalıştır, (output, exit_code) döndür.

    NOT (2026-11-17): Yerel `import subprocess, os` kaldırıldı —
    subprocess modül başında zaten import edilmiş, os da öyle.
    PEP8 uyumu için fonksiyonlar arası 2 boş satır bırakıldı.
    Bu değişiklikler kullanıcı isteğiyle eklendi.
    """
    try:
        proc = subprocess.Popen(cmd, shell=True, cwd=str(cwd), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                                text=True, preexec_fn=os.setsid)
        out, _ = proc.communicate(timeout=timeout)
        return out, proc.returncode
    except subprocess.TimeoutExpired:
        return "Timeout", -1
    except Exception as e:
        return str(e), -1
# 3041b32 evrim yamasında tanım silinmiş, kullanım kalmıştı (NameError)
SANDBOX_FORBIDDEN = {
    "subprocess", "socket", "urllib", "requests", "httpx", "ctypes",
    "importlib", "eval", "exec", "__import__", "compile",
}


def run_python_sandbox(code: str) -> ExecResult:
    for f in SANDBOX_FORBIDDEN:
        if re.search(rf"\b{re.escape(f)}\b", code):
            return ExecResult("run_python", f"Yasak: {f}", 1,
                              skipped=f"yasak: {f}")
    if re.search(r"\bos\.(system|remove|rmdir|unlink|spawn|exec)\b", code):
        return ExecResult("run_python", "Yasak: os işlemi", 1,
                          skipped="yasak os işlemi")

    tmp = CONFIG.work_dir / "_sandbox.py"
    try:
        tmp.write_text(code)
        return run(f"python3 {tmp.name}", timeout=CONFIG.py_sandbox_timeout)
    except Exception as e:
        return ExecResult("run_python", f"Hata: {e}", 1)
