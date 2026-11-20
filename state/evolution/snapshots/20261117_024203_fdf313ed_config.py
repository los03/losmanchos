import os
from pathlib import Path
from dataclasses import dataclass, field

_BASE = Path(__file__).parent.resolve()


@dataclass
class Config:
    base_dir: Path = _BASE
    state_dir: Path = field(default_factory=lambda: _BASE / "state")
    work_dir: Path = Path(os.getenv("LOS_WORK_DIR", "/sdcard/Download/losmanchos_work"))
    agent_dir: Path = Path("/sdcard/Download/los_work/_losmanchos")
    scripts_dir: Path = Path("/sdcard/Download/los_work/_losmanchos/scripts")
    tmp_dir: Path = Path("/sdcard/Download/los_work/_losmanchos/tmp")
    projects_dir: Path = Path("/sdcard/Download/los_work/projects")
    incoming_dir: Path = Path("/sdcard/Download/los_work/incoming")
    backup_dir: Path = field(default_factory=lambda: _BASE / "state" / "backup")
    log_dir: Path = field(default_factory=lambda: _BASE / "state" / "logs")
    token_file: Path = field(default_factory=lambda: _BASE / "state" / "token")
    fallback_token_file: Path = Path("/sdcard/Download/deepseek_token.txt")
    session_file: Path = field(default_factory=lambda: _BASE / "state" / "session.json")
    memory_file: Path = field(default_factory=lambda: _BASE / "state" / "memory.json")
    profile_file: Path = field(default_factory=lambda: _BASE / "state" / "profile.json")

    api_base: str = "https://chat.deepseek.com/api/v0"
    device_id: str = os.getenv("DS_DEVICE_ID", "ryy6lteOc1quGpmhyQbfzGkgUuhzMUowOVOhVG3mWkU=")
    rangers_id: str = os.getenv("DS_RANGERS_ID", "7706178786617754373")
    model: str = os.getenv("LOS_MODEL", "deepseek-chat")
    thinking: bool = False
    search: bool = False

    pow_native: Path = field(default_factory=lambda: _BASE / "pow_native")
    so_path: Path = field(default_factory=lambda: _BASE / "librscrypto.so")

    cmd_timeout: int = 200
    output_limit: int = 1_048_576
    max_steps: int = 1000
    max_retries: int = 5
    token_budget: int = 50_000
    py_sandbox_timeout: int = 30

    quiet_mode: bool = False
    personality_name: str = "Los"
    personality_tone: str = "samimi, kısa, teknik"

    # ---- SELF-EVOLUTION ----
    evolution_enabled: bool = True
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

    def __post_init__(self):
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.log_dir.mkdir(parents=True, exist_ok=True)
        self.work_dir.mkdir(parents=True, exist_ok=True)
        self.agent_dir.mkdir(parents=True, exist_ok=True)
        self.scripts_dir.mkdir(parents=True, exist_ok=True)
        self.tmp_dir.mkdir(parents=True, exist_ok=True)
        self.projects_dir.mkdir(parents=True, exist_ok=True)
        self.incoming_dir.mkdir(parents=True, exist_ok=True)
        self.evolution_dir.mkdir(parents=True, exist_ok=True)
        self.evolution_snapshots.mkdir(parents=True, exist_ok=True)


    def _read_token(self, path: Path) -> str:
        if not path.exists():
            return chr(34) + chr(34)
        try:
            return path.read_text().strip().strip(chr(34)).strip(chr(39))
        except Exception:
            return chr(34) + chr(34)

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


CONFIG = Config()
