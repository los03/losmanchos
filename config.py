import os
from pathlib import Path
from dataclasses import dataclass, field

_BASE = Path(__file__).parent.resolve()


def _env_bool(key: str, default: bool = False) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in ("1", "true", "yes", "on", "evet")


@dataclass
class Config:
    base_dir: Path = _BASE
    state_dir: Path = field(default_factory=lambda: _BASE / "state")
    work_dir: Path = field(default_factory=lambda: Path(os.getenv("LOS_WORK_DIR", str(_BASE / "work"))))
    agent_dir: Path = Path("/sdcard/Download/los_work/_losmanchos")
    scripts_dir: Path = Path("/sdcard/Download/los_work/_losmanchos/scripts")
    tmp_dir: Path = Path("/sdcard/Download/los_work/_losmanchos/tmp")
    projects_dir: Path = Path("/sdcard/Download/los_work/projects")
    incoming_dir: Path = Path("/sdcard/Download/los_work/incoming")
    backup_dir: Path = field(default_factory=lambda: _BASE / "state" / "backup")
    log_dir: Path = field(default_factory=lambda: _BASE / "state" / "logs")
    token_file: Path = field(default_factory=lambda: _BASE / "state" / "token")
    fallback_token_file: Path = Path(
        os.getenv("LOS_FALLBACK_TOKEN", "/sdcard/Download/deepseek_token.txt")
    )
    session_file: Path = field(default_factory=lambda: _BASE / "state" / "session.json")
    memory_file: Path = field(default_factory=lambda: _BASE / "state" / "memory.json")
    profile_file: Path = field(default_factory=lambda: _BASE / "state" / "profile.json")

    api_base: str = "https://chat.deepseek.com/api/v0"
    device_id: str = os.getenv("DS_DEVICE_ID", "ryy6lteOc1quGpmhyQbfzGkgUuhzMUowOVOhVG3mWkU=")
    rangers_id: str = os.getenv("DS_RANGERS_ID", "7706178786617754373")
    model: str = os.getenv("LOS_MODEL", "deepseek-chat")
    # LLM sağlayıcı: "deepseek" | "claude" | "auto" (auto: claude kuruluysa claude)
    provider: str = os.getenv("LOS_PROVIDER", "auto")
    claude_model: str = os.getenv("LOS_CLAUDE_MODEL", "")   # "" -> claude CLI varsayılanı
    claude_timeout: int = int(os.getenv("LOS_CLAUDE_TIMEOUT", "180"))
    # OpenAI-uyumlu sağlayıcı (provider=openai): herhangi bir LLM (GPT/Gemini/Ollama/...)
    openai_base_url: str = os.getenv("LOS_OPENAI_BASE_URL", "")
    openai_api_key: str = os.getenv("LOS_OPENAI_API_KEY", "")
    openai_model: str = os.getenv("LOS_OPENAI_MODEL", "")
    openai_timeout: int = int(os.getenv("LOS_OPENAI_TIMEOUT", "180"))
    # Bazı OpenAI-uyumlu sağlayıcılar "Authorization: Bearer ..." yerine kendi header'ını ister
    # (ör. SAYZEK/EVREN platformu: "X-API-Key: <anahtar>", prefiksiz). Varsayılan standart davranışı korur.
    openai_api_key_header: str = os.getenv("LOS_OPENAI_API_KEY_HEADER", "Authorization")
    # GitHub Models (GitHub'in ÜCRETSİZ AI'si): provider=github — GH token (state/gh_token) ile OpenAI-uyumlu
    github_base_url: str = os.getenv("LOS_GITHUB_BASE_URL", "https://models.github.ai/inference")
    github_model: str = os.getenv("LOS_GITHUB_MODEL", "openai/gpt-4o-mini")
    thinking: bool = field(default_factory=lambda: _env_bool("LOS_THINKING", False))
    search: bool = field(default_factory=lambda: _env_bool("LOS_SEARCH", False))

    pow_native: Path = field(default_factory=lambda: _BASE / "pow_native")
    so_path: Path = field(default_factory=lambda: _BASE / "librscrypto.so")

    cmd_timeout: int = 200
    output_limit: int = 1_048_576
    max_steps: int = 120              # guvenlik tavani (eski: 500)
    task_base_steps: int = 30         # TASK taban
    evolution_base_steps: int = 15    # EVOLUTION taban
    stall_limit: int = 3              # ust uste ilerlemesiz adim -> DUR
    progress_extension: int = 10      # her ilerlemede +10 adim
    max_retries: int = 5
    token_budget: int = 50_000
    auto_upgrade: bool = os.getenv("LOS_AUTO_UPGRADE", "1") != "0"
    prompt_refine: bool = os.getenv("LOS_REFINE", "0") == "1"  # prompt mühendisi: VARSAYILAN KAPALI (her istekte ek LLM çağrısı); açmak için LOS_REFINE=1
    confirm_mode: str = os.getenv("LOS_CONFIRM", "run")  # run|block|preview — riskli komut davranışı
    py_sandbox_timeout: int = 30

    quiet_mode: bool = field(default_factory=lambda: _env_bool("LOS_QUIET", False))
    personality_name: str = os.getenv("LOS_NAME", "Los")
    personality_tone: str = os.getenv("LOS_TONE", "samimi, kısa, teknik")

    # ---- SELF-EVOLUTION ----
    evolution_enabled: bool = field(default_factory=lambda: _env_bool("LOS_EVOLUTION", True))
    evolution_dir: Path = field(default_factory=lambda: _BASE / "state" / "evolution")
    evolution_snapshots: Path = field(default_factory=lambda: _BASE / "state" / "evolution" / "snapshots")
    evolution_memory_file: Path = field(default_factory=lambda: _BASE / "state" / "code_memory.json")
    evolution_max_patches_per_session: int = 10
    evolution_require_approval: bool = True
    self_code_extensions: tuple = (".py", ".txt", ".md", ".json", ".toml")
    protected_files: tuple = (
        "config.py",
        "losmanchos.py",
        "agent/client.py",
    )
    # Hakem/kurtarma dosyaları: agent bunları ASLA kendi kendine değiştiremez.
    # (Evrimin "daha iyi mi" kararını veren testler ve bekçi sabit kalmalı.)
    judge_files: tuple = (
        "guard.py",
        "selfheal.py",
        "agent/handoff.py",
        "agent/self_test.py",
        "agent/test_runner.py",
        "agent/evolution_gate.py",
        "agent/self_tools.py",
        "agent/route_gate.py",
        "agent/router.py",
        "tools/distill.py",
    )

    def _read_token(self, path: Path) -> str:
        if not path.exists():
            return ""
        try:
            return path.read_text().strip().strip('"').strip("'")
        except Exception:
            return ""

    def get_token(self) -> str:
        t = self._read_token(self.fallback_token_file)
        if t:
            try:
                self.token_file.write_text(t)
                self.token_file.chmod(0o600)
            except Exception:
                pass
            return t
        return self._read_token(self.token_file)

    def __post_init__(self):
        # Tum dizinleri tek yerde olustur (idempotent)
        for d in (
            self.state_dir,
            self.backup_dir,
            self.log_dir,
            self.work_dir,
            self.agent_dir,
            self.scripts_dir,
            self.tmp_dir,
            self.projects_dir,
            self.incoming_dir,
            self.evolution_dir,
            self.evolution_snapshots,
        ):
            try:
                Path(d).mkdir(parents=True, exist_ok=True)
            except OSError:
                pass  # Termux dışı ortam (CI/dev): /sdcard yok veya yazılamaz; import çökmesin

        # Temel sayisal alanlar icin dogrulama
        if self.max_steps <= 0:
            raise ValueError(f"max_steps pozitif olmali, alinan: {self.max_steps}")
        if self.max_retries < 1:
            raise ValueError(f"max_retries >= 1 olmali, alinan: {self.max_retries}")
        if self.cmd_timeout <= 0:
            raise ValueError(f"cmd_timeout pozitif olmali, alinan: {self.cmd_timeout}")
        if self.output_limit <= 0:
            raise ValueError(f"output_limit pozitif olmali, alinan: {self.output_limit}")
        if not self.api_base.startswith("http"):
            raise ValueError(f"api_base gecersiz: {self.api_base}")
        if not self.model:
            raise ValueError("model bos olamaz")


# Modül düzeyinde tek örnek
CONFIG = Config()
