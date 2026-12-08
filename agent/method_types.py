# -*- coding: utf-8 -*-
"""MethodRunner veri yapilari ve saf yardimcilar (agent/method.py'den ayrildi).

Observation/StepResult, recon/prompt ust sinirlari, komut ayristirma ve HTTP hata
siniflandirma yardimcilari. agent.method bunlari re-export eder (geri uyum).
Dongusel import olmasin diye mixin modulleri (method_exec/method_parse) buradan okur.
"""
import json  # noqa: F401
import re
from dataclasses import dataclass, field
from typing import Optional, Callable  # noqa: F401

from agent.executor import classify_risk  # noqa: F401


# ═══════════════════════════════════════════════════════════════
# Veri yapilari
# ═══════════════════════════════════════════════════════════════

@dataclass
class Observation:
    """Bir adimin sonucu — UC TURDEN biri."""
    kind: str               # "success" | "error_response" | "no_response" | "skipped"
    detail: str = ""        # insan-okur ozet
    status: int = 0         # HTTP status (varsa)
    body_excerpt: str = ""  # yanit govdesinden ilk ~800 char (varsa)
    reason: str = ""        # no_response sebebi: timeout / reset / dns / ssl / unknown
    payload_sent: str = ""  # ne gonderildi (reproducibility)
    extra: dict = field(default_factory=dict)
    finding: dict = field(default_factory=dict)   # {var,severity,type,evidence}


@dataclass
class StepResult:
    step_idx: int
    action: str
    observation: Observation
    decision: str = ""       # LLM'in karari: "devam" | "tekrar" | "atla" | "dur" | serbest
    next_action: str = ""    # LLM'in onerdigi sonraki somut eylem
    next_spec: Optional[dict] = None  # sonraki adimin TAM eylem speci (token tasarrufu: yeniden sorma)
    exec_kind: str = ""      # çalıştırılan eylem türü (shell/http/file...) — öğrenme için
    exec_command: str = ""   # ÇALIŞTIRILAN somut komut (açıklama değil) — replay için
    resolved: bool = False   # bu adim basariyla tamamlandi mi

    @property
    def orientation_only(self) -> bool:
        """Adım yalnızca yönelim komutu (ls/pwd/which/--version): kanıt DEĞİL."""
        return self.exec_kind == "shell" and _is_orientation_cmd(self.exec_command)


# Recon bloğu ve prompt üst sınırları (DeepSeek "içerik çok uzun" hatasını önler).
# 307596 wayback URL binlerce gruba bölününce prompt patlıyordu.
RECON_MAX_GROUPS = 40          # TAM modda gösterilecek en çok grup
RECON_MAX_CHARS = 6000         # recon bloğu bu kadar karakteri geçemez
PROMPT_MAX_CHARS = 24000       # _ask son çare: hiçbir prompt bunu geçmez


def _split_cmd(cmd: str) -> list:
    """Komutu &&, ||, ;, |, satır sonunda böl — tırnak içindekileri bölmeden."""
    segs, cur, q, i = [], [], None, 0
    while i < len(cmd):
        c = cmd[i]
        if q:
            cur.append(c)
            if c == q:
                q = None
        elif c in ("'", '"'):
            q = c
            cur.append(c)
        elif c == "\n" or c == ";":
            segs.append("".join(cur)); cur = []
        elif c in "&|":
            segs.append("".join(cur)); cur = []
            if i + 1 < len(cmd) and cmd[i + 1] == c:
                i += 1
        else:
            cur.append(c)
        i += 1
    segs.append("".join(cur))
    return [x.strip() for x in segs if x.strip()]


# Yönelim: dizin/ortam gösterir, üretmez. echo kasıtlı olarak YOK (main testleri gerçek adım sayar).
_ORIENT_CMDS = {"ls", "pwd", "cd", "true", ":", "which", "type",
                # saf dosya-denetim: dizin/dosya gösterir, görev çıktısı ÜRETMEZ
                "stat", "file", "du", "df", "tree", "realpath", "dirname", "basename"}
_VERSION_FLAGS = {"--version", "-v", "-V", "version"}


def _is_orientation_cmd(cmd: str) -> bool:
    """True: yalnız ls/pwd/cd/which/--version gibi yönelim. Yazma/ikame varsa False."""
    cmd = (cmd or "").strip()
    if not cmd or "$(" in cmd or "`" in cmd or ">" in cmd or "<<" in cmd:
        return False
    segs = _split_cmd(cmd)
    if not segs:
        return False
    for seg in segs:
        toks = seg.split()
        while toks and re.match(r"^[A-Za-z_][A-Za-z0-9_]*=", toks[0]):
            toks = toks[1:]
        if not toks:
            return False
        head = toks[0]
        if head in _ORIENT_CMDS:
            continue
        # find: yalnız SALT-LİSTELEME yönelimdir; -exec/-delete/-ok gerçek eylem üretir
        if head == "find" and not any(
                t in ("-exec", "-execdir", "-delete", "-ok", "-okdir",
                      "-fprint", "-fprintf", "-fls") for t in toks[1:]):
            continue
        if head == "command" and len(toks) > 1 and toks[1] == "-v":
            continue
        if len(toks) == 2 and toks[1] in _VERSION_FLAGS:
            continue
        return False
    return True




_HTTP_ERR_RES = (
    re.compile(r"(?i)\bhttp[:=\s]\s*([45]\d\d)\b"),                       # HTTP:406  HTTP 503
    re.compile(r"(?i)\bhttp/\d(?:\.\d)?\s+([45]\d\d)\b"),                   # HTTP/1.1 404
    re.compile(r"(?i)\b(?:http_code|status_code|statuscode|status)\s*[:=]\s*([45]\d\d)\b"),
)


def _http_error_status(out: str):
    """Çıktıda HTTP 4xx/5xx durum kodu varsa (int) döndür, yoksa None.
    `curl -w "HTTP:%{http_code}"` exit=0 verir ama 406/429 gövdesi veri değildir."""
    for rx in _HTTP_ERR_RES:
        m = rx.search(out or "")
        if m:
            return int(m.group(1))
    return None


# "SONUÇ 0" türü boş-sonuç sinyalleri: komut exit=0 ile biter ama İSTENEN veriyi
# SIFIR bulur (ör. "BULUNAN FIYAT SAYISI: 0", "0 results", "found 0 flights").
# Bu, exit=0 + boş-olmayan çıktıyı yanlışlıkla 'doğrulandı' sayan kapıyı kandırıyordu.
_POS_NOUN = (r"(?:sonu[cç](?:lar)?|results?|matches?|e[sş]le[sş]me|bulundu|bulunan|found|"
             r"kay[ıi]t|rows?|hits?|[oö][gğ]e|items?|fiyat|price|flights?|u[cç]u[sş])")
_ZERO_NOUN_RE = re.compile(r"(?i)\b" + _POS_NOUN + r"[^\w\n]{0,6}:?\s*\b0\b")   # "results: 0"
_ZERO_PRE_RE = re.compile(r"(?i)\b0\s+" + _POS_NOUN + r"\b")                    # "0 results"
_COUNT_ZERO_RE = re.compile(r"(?i)\b(?:say[ıi]s[ıi]|say[ıi]|count|total|adet|toplam)\s*[:=]\s*0\b")
_NEG_CTX_RE = re.compile(r"(?i)\b(hata|error|uyar[ıi]|warning|warn|fail|ba[sş]ar[ıi]s[ıi]z|exit)\b")


def _zero_result(out: str) -> bool:
    """Çıktı İSTENEN sonucu SIFIR bulduysa True (başarısız sayılmalı). Satır-bazlı; 'hata/error/
    uyarı sayısı 0' gibi İYİ haberleri (negatif bağlam) dışlar, 'sonuç/fiyat/kayıt ... 0' yakalar."""
    for ln in (out or "").splitlines():
        l = ln.strip()
        if not l or _NEG_CTX_RE.search(l):      # "0 hata", "hata sayısı: 0" iyi haber — atla
            continue
        if _COUNT_ZERO_RE.search(l) or _ZERO_NOUN_RE.search(l) or _ZERO_PRE_RE.search(l):
            return True
    return False


# Binary indirme doğrulaması: `file x.jpg` -> "HTML document / ASCII text" demek,
# indirilen dosya RESİM/BINARY DEĞİL (hata sayfası/boş geldi) = başarısız indirme.
# curl exit=0 olsa da (HTTP katmanı başarılı, içerik hata sayfası) 'başarı' sayma.
_BIN_EXT = (r"(?:jpg|jpeg|png|gif|webp|bmp|ico|tiff|pdf|mp4|mkv|mov|avi|webm|mp3|wav|"
            r"ogg|flac|zip|gz|bz2|xz|tar|7z|rar|docx|xlsx|pptx|woff2?|ttf|otf|apk|exe|wasm)")
_BAD_TYPE = (r"(?:HTML document|XHTML|ASCII text|UTF-8 Unicode text|Unicode text|"
             r"JSON (?:data|text)|XML(?: \d[\d.]*)? document|CSV text|empty|very short file|"
             r"HTML|JavaScript source)")
_BIN_CORRUPT_RE = re.compile(r"(?i)[\w./-]+\.%s\s*:\s*%s" % (_BIN_EXT, _BAD_TYPE))


def _binary_download_corrupt(out: str) -> bool:
    """True: `file` çıktısı binary-uzantılı (.jpg/.png/.pdf/.mp4…) bir dosyanın aslında
    HTML/metin/boş olduğunu gösteriyor — indirme başarısız (hata sayfası/boş geldi)."""
    return bool(_BIN_CORRUPT_RE.search(out or ""))


def _is_rate_limit_err(e) -> bool:
    """Hata metni LLM hız limiti mi? (çok sık istek / rate limit / too many)."""
    t = str(e or "").lower()
    return any(x in t for x in ("çok sık", "cok sik", "rate limit", "rate_limit",
                                "too many", "429", "mesajlar çok", "slow down"))
