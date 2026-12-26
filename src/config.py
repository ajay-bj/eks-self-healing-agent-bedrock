"""Settings, read once from environment variables."""

import os
from dataclasses import dataclass

MODES = ("auto", "dry-run")


@dataclass(frozen=True)
class Settings:
    namespace: str
    region: str
    model_id: str
    mode: str
    check_interval: int
    verify_timeout: int
    cooldown_seconds: int
    max_actions_per_hour: int
    max_memory_mi: int
    opt_in_label: str
    log_tail_lines: int
    port: int

    @property
    def dry_run(self) -> bool:
        return self.mode != "auto"


def _int(name: str, default: int) -> int:
    return int(os.getenv(name, str(default)))


def load() -> Settings:
    mode = os.getenv("MODE", "dry-run").strip().lower()
    if mode not in MODES:
        raise SystemExit(f"MODE must be one of {MODES}, got {mode!r}")
    return Settings(
        namespace=os.getenv("WATCH_NAMESPACE", "demo"),
        region=os.getenv("BEDROCK_REGION") or os.getenv("AWS_REGION") or "us-east-1",
        model_id=os.getenv("BEDROCK_MODEL_ID", "amazon.nova-pro-v1:0"),
        mode=mode,
        check_interval=_int("CHECK_INTERVAL_SECONDS", 30),
        verify_timeout=_int("VERIFY_TIMEOUT_SECONDS", 120),
        cooldown_seconds=_int("COOLDOWN_SECONDS", 180),
        max_actions_per_hour=_int("MAX_ACTIONS_PER_HOUR", 3),
        max_memory_mi=_int("MAX_MEMORY_MI", 512),
        opt_in_label=os.getenv("OPT_IN_LABEL", "self-healing/enabled"),
        log_tail_lines=_int("LOG_TAIL_LINES", 60),
        port=_int("PORT", 8000),
    )
