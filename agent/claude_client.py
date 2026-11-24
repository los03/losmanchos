# -*- coding: utf-8 -*-
"""Claude Code (claude CLI) tabanlı LLM istemcisi — DeepSeek'e alternatif.

Neden CLI? Kullanıcının Claude aboneliği var ama API anahtarı yok. Abonelik
doğrudan API ile kullanılamaz; ama `claude` komut satırı aracı o abonelikle
giriş yapıp çalışır. Bu istemci her istekte `claude -p` çağırır, çıktıyı akış
halinde okur. Kimlik doğrulama Claude Code'un kendisine aittir (bir kez
`claude` açıp /login).

DeepSeekClient ile AYNI arayüz: complete() parça parça metin verir,
create_session()/session_id uyumluluk için vardır. Böylece loop.py değişmez.

ÖNEMLİ: `--tools ""` ile Claude'un kendi araçları (Bash/Edit/Write) kapalı.
Claude sadece metin üretir; komutu ajanın kendi executor'ı çalıştırır.

Prompt stdin'den verilir (komut satırı uzunluk sınırına takılmasın).
Sadece stdlib + mevcut DeepSeekError hiyerarşisi.
"""
import json
import logging
import shutil
import subprocess
from typing import Iterator, Optional

from config import CONFIG
from agent.client import DeepSeekError

log = logging.getLogger("los.claude")

# DeepSeekClient.complete içindeki ile aynı: command modunda sadece bash blogu iste.
CMD_RULE = (
    "SEN KOMUT URETICISISIN. Cevabin SADECE ```bash ... ``` blogu olsun.\n"
    "YASAK: 'Öneri:', 'TASK', 'Ancak', 'Sorun', 'Düşünce', 'Yapılacak:', "
    "'Şu komutu çalıştır', aciklama cumlesi, soru sorma, plan anlatma.\n"
    "SADECE komut(lar). Istek bitince veya yapilacak sey yoksa sadece DONE yaz.\n"
    "Termux ayari = ~/.termux/colors.properties veya ~/.termux/termux.properties + termux-reload-settings.\n"
    "ANSI escape (\\033[...) ve 'clear' ile kandirma YASAK.\n"
)


class ClaudeCodeError(DeepSeekError):
    """loop.py DeepSeekError'u yakaladığı için ondan türer (uyumluluk)."""


class ClaudeCodeClient:
    def __init__(self):
        self.bin = shutil.which("claude")
        if not self.bin:
            raise ClaudeCodeError(
                "`claude` komutu bulunamadı. Kur: pkg install nodejs && "
                "npm install -g @anthropic-ai/claude-code, sonra `claude` açıp /login."
            )
        # CONFIG.claude_model yoksa CLI varsayılanını kullan (None -> --model verilmez)
        self.model: Optional[str] = getattr(CONFIG, "claude_model", "") or None
        self.timeout = int(getattr(CONFIG, "claude_timeout", 180))
        # Uyumluluk: kod bazı yerlerde session_id okuyor
        self.session_id = "claude-code"
        print("  ℹ  LLM sağlayıcı: Claude Code (claude CLI)")

    # — DeepSeekClient uyumluluk yüzeyi —
    def create_session(self) -> str:
        return self.session_id

    def get_last_message_id(self) -> int:
        return 0

    def _build_cmd(self, system_prompt: str) -> list:
        cmd = [self.bin, "-p",
               "--tools", "",                       # Claude'un araçları KAPALI
               "--output-format", "stream-json",
               "--verbose", "--include-partial-messages"]
        if system_prompt:
            cmd += ["--append-system-prompt", system_prompt]
        if self.model:
            cmd += ["--model", self.model]
        return cmd

    @staticmethod
    def _delta_text(d: dict) -> Optional[str]:
        """stream-json satırından metin parçası çıkar (yoksa None)."""
        if d.get("type") != "stream_event":
            return None
        ev = d.get("event") or {}
        if ev.get("type") == "content_block_delta":
            delta = ev.get("delta") or {}
            if delta.get("type") == "text_delta":
                return delta.get("text") or None
        return None

    @staticmethod
    def _error_of(d: dict) -> Optional[str]:
        """Satır bir hata/limit bildiriyorsa mesajını döndür."""
        if d.get("type") == "result" and d.get("is_error"):
            return str(d.get("result") or d.get("api_error_status") or "claude hata")
        if d.get("type") == "rate_limit_event":
            info = d.get("rate_limit_info") or {}
            if info.get("status") not in (None, "allowed"):
                return f"rate_limit: {info.get('status')}"
        return None

    def complete(self, prompt: str, system_prompt: str = "",
                 parent_id: Optional[int] = None,
                 task_type: str = "chat") -> Iterator[str]:
        if task_type == "command":
            system_prompt = (system_prompt + "\n\n" + CMD_RULE) if system_prompt else CMD_RULE

        cmd = self._build_cmd(system_prompt)
        try:
            proc = subprocess.Popen(
                cmd, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                stderr=subprocess.PIPE, text=True, bufsize=1,
            )
        except (OSError, FileNotFoundError) as e:
            raise ClaudeCodeError(f"claude başlatılamadı: {e}")

        # Prompt'u stdin'e yaz (uzun prompt argümana sığmasın)
        try:
            proc.stdin.write(prompt)
            proc.stdin.close()
        except Exception as e:
            proc.kill()
            raise ClaudeCodeError(f"prompt yazılamadı: {e}")

        got_text = False
        err_msg = None
        try:
            for line in proc.stdout:
                line = line.strip()
                if not line:
                    continue
                try:
                    d = json.loads(line)
                except json.JSONDecodeError:
                    continue
                e = self._error_of(d)
                if e:
                    err_msg = e
                    continue
                t = self._delta_text(d)
                if t:
                    got_text = True
                    yield t
        finally:
            try:
                proc.wait(timeout=self.timeout)
            except subprocess.TimeoutExpired:
                proc.kill()
                raise ClaudeCodeError(f"claude zaman aşımı ({self.timeout}s)")

        if err_msg and not got_text:
            raise ClaudeCodeError(err_msg)
        if not got_text and proc.returncode not in (0, None):
            tail = ""
            try:
                tail = (proc.stderr.read() or "")[-300:]
            except Exception:
                pass
            raise ClaudeCodeError(f"claude çıkış {proc.returncode}: {tail or err_msg or 'boş yanıt'}")
