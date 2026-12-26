"""Safety rules for the agent.

The model only *suggests* a fix. The code in this file decides what is
actually allowed to run. It has no AWS or Kubernetes imports, so every rule
can be unit tested without a cluster (see tests/test_guardrails.py).
"""

import json
import math
import re
import time
from collections import defaultdict, deque
from dataclasses import dataclass

# ─── Actions ─────────────────────────────────────────────────────────────────

ROLLBACK = "ROLLBACK"                # revert the Deployment to a known-good revision
RESTART_POD = "RESTART_POD"          # delete one failing pod; the Deployment recreates it
INCREASE_MEMORY = "INCREASE_MEMORY"  # double the memory limit, up to a hard cap
ALERT_ONLY = "ALERT_ONLY"            # change nothing; record the diagnosis for a human

ALL_ACTIONS = (ROLLBACK, RESTART_POD, INCREASE_MEMORY, ALERT_ONLY)

# ─── Failure reasons ─────────────────────────────────────────────────────────

OOM = "OOMKilled"
IMAGE_REASONS = {"ImagePullBackOff", "ErrImagePull", "InvalidImageName"}
CRASH_REASONS = {"CrashLoopBackOff", "RunContainerError", "StartError"}
CONFIG_REASONS = {"CreateContainerConfigError", "CreateContainerError"}

CONFIDENCE_LEVELS = ("high", "medium", "low")


def allowed_actions(reason: str, has_rollback_target: bool) -> list[str]:
    """Which actions the agent may take for a failure reason.

    Missing Secrets or ConfigMaps (CONFIG_REASONS) are never auto-fixed:
    the right value is something only a human knows.
    """
    if reason in IMAGE_REASONS:
        actions = [ROLLBACK]
    elif reason == OOM:
        actions = [ROLLBACK, INCREASE_MEMORY, RESTART_POD]
    elif reason in CRASH_REASONS:
        actions = [ROLLBACK, RESTART_POD]
    else:
        actions = []
    if not has_rollback_target:
        actions = [a for a in actions if a != ROLLBACK]
    return actions + [ALERT_ONLY]


# ─── Decision ────────────────────────────────────────────────────────────────

@dataclass
class Decision:
    action: str
    root_cause: str
    explanation: str
    confidence: str = "low"
    revision: int | None = None
    blocked_reason: str = ""  # set when a guardrail overrode the model's choice


def _clean_text(value, limit: int = 300) -> str:
    """Model output ends up in logs and Kubernetes Events: keep it short and printable."""
    text = re.sub(r"[\x00-\x1f\x7f]+", " ", str(value or "")).strip()
    return text[:limit]


def parse_model_output(text: str) -> dict | None:
    """Pull the first JSON object out of the model's reply. None if there is none."""
    if not text:
        return None
    try:
        data = json.loads(text)
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        pass
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        data = json.loads(text[start:end + 1])
        return data if isinstance(data, dict) else None
    except json.JSONDecodeError:
        return None


def validate(raw: dict | None, reason: str, allowed_revisions: set[int]) -> Decision:
    """Turn the model's suggestion into a decision the agent is allowed to execute.

    Anything outside the rules becomes ALERT_ONLY, with blocked_reason saying why.
    """
    if raw is None:
        return Decision(ALERT_ONLY, "Unknown", "The model reply was not valid JSON.",
                        blocked_reason="unparseable model reply")

    action = _clean_text(raw.get("action"), 40).upper()
    root_cause = _clean_text(raw.get("root_cause")) or "Unknown"
    explanation = _clean_text(raw.get("explanation"))
    confidence = _clean_text(raw.get("confidence"), 10).lower()
    if confidence not in CONFIDENCE_LEVELS:
        confidence = "low"

    def blocked(why: str) -> Decision:
        return Decision(ALERT_ONLY, root_cause, explanation, confidence, blocked_reason=why)

    permitted = allowed_actions(reason, bool(allowed_revisions))
    if action not in permitted:
        return blocked(f"{action or 'empty action'} is not allowed for {reason}")

    revision = None
    if action == ROLLBACK:
        rev = raw.get("revision")
        if isinstance(rev, bool):
            rev = None
        try:
            revision = int(rev)
        except (TypeError, ValueError):
            return blocked("ROLLBACK chosen without a valid revision number")
        if revision not in allowed_revisions:
            return blocked(f"revision {revision} is not a known-good revision "
                           f"(allowed: {sorted(allowed_revisions)})")

    if action != ALERT_ONLY and confidence == "low":
        return blocked("model confidence is low")

    return Decision(action, root_cause, explanation, confidence, revision)


# ─── Redaction ───────────────────────────────────────────────────────────────

_REDACTIONS = [
    (re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----.*?-----END [A-Z ]*PRIVATE KEY-----", re.S),
     "[REDACTED PRIVATE KEY]"),
    (re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), "[REDACTED AWS KEY]"),
    (re.compile(r"(?i)\b(bearer)\s+[A-Za-z0-9\-._~+/]+=*"), r"\1 [REDACTED]"),
    (re.compile(r"(?i)\b(password|passwd|pwd|secret|token|api[_-]?key)(\s*[=:]\s*)\S+"),
     r"\1\2[REDACTED]"),
]


def redact(text: str) -> str:
    """Remove obvious secrets from logs before they leave the cluster."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


# ─── Rate limits ─────────────────────────────────────────────────────────────

class Cooldown:
    """After handling a workload, ignore it for a while so one failure is one incident."""

    def __init__(self, seconds: int, clock=time.monotonic):
        self.seconds, self.clock = seconds, clock
        self._until: dict[str, float] = {}

    def active(self, key: str) -> bool:
        return self.clock() < self._until.get(key, 0)

    def start(self, key: str) -> None:
        self._until[key] = self.clock() + self.seconds


class ActionBudget:
    """Circuit breaker: at most N automatic changes per workload per window.

    If a fix keeps failing, the agent stops acting and leaves it to a human
    instead of looping forever.
    """

    def __init__(self, max_actions: int, window_seconds: int = 3600, clock=time.monotonic):
        self.max_actions, self.window, self.clock = max_actions, window_seconds, clock
        self._history: dict[str, deque] = defaultdict(deque)

    def _prune(self, key: str) -> deque:
        history, cutoff = self._history[key], self.clock() - self.window
        while history and history[0] < cutoff:
            history.popleft()
        return history

    def allow(self, key: str) -> bool:
        return len(self._prune(key)) < self.max_actions

    def record(self, key: str) -> None:
        self._prune(key).append(self.clock())


# ─── Memory ──────────────────────────────────────────────────────────────────

_UNITS = {"": 1 / 2**20, "k": 1000 / 2**20, "m": 1e6 / 2**20, "g": 1e9 / 2**20,
          "ki": 1 / 1024, "mi": 1, "gi": 1024}


def parse_memory_mi(quantity: str | None) -> float | None:
    """Kubernetes memory quantity ("4Mi", "1Gi", "500M", "134217728") in MiB."""
    if not quantity:
        return None
    match = re.fullmatch(r"\s*([0-9.]+)\s*([KMG]i?|[kmg]i?)?\s*", str(quantity))
    if not match:
        return None
    unit = (match.group(2) or "").lower()
    return float(match.group(1)) * _UNITS[unit]


def next_memory_limit(current: str | None, cap_mi: int) -> str | None:
    """Double the limit, capped. None means there is no safe higher value."""
    current_mi = parse_memory_mi(current)
    if current_mi is None:
        return None
    proposed = min(math.ceil(current_mi * 2), cap_mi)
    if proposed <= current_mi:
        return None
    return f"{proposed}Mi"
