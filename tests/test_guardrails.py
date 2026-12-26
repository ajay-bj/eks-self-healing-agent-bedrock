"""Guardrail tests. No cluster or AWS account needed: python -m pytest -q"""

from types import SimpleNamespace as NS

from src.detection import container_failure
from src.guardrails import (
    ALERT_ONLY, INCREASE_MEMORY, RESTART_POD, ROLLBACK,
    ActionBudget, Cooldown, allowed_actions, next_memory_limit,
    parse_memory_mi, parse_model_output, redact, validate,
)


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


# ─── Allowed actions ─────────────────────────────────────────────────────────

def test_missing_secret_is_never_auto_fixed():
    assert allowed_actions("CreateContainerConfigError", True) == [ALERT_ONLY]


def test_rollback_needs_a_known_good_revision():
    assert ROLLBACK in allowed_actions("ImagePullBackOff", True)
    assert allowed_actions("ImagePullBackOff", False) == [ALERT_ONLY]


def test_oom_can_raise_memory():
    assert INCREASE_MEMORY in allowed_actions("OOMKilled", False)
    assert INCREASE_MEMORY not in allowed_actions("CrashLoopBackOff", True)


# ─── Validating the model's answer ───────────────────────────────────────────

def test_valid_rollback_passes():
    d = validate({"action": "ROLLBACK", "revision": 2, "root_cause": "bad tag",
                  "confidence": "high"}, "ImagePullBackOff", {2})
    assert (d.action, d.revision, d.blocked_reason) == (ROLLBACK, 2, "")


def test_rollback_to_unknown_revision_is_blocked():
    """Prompt injection: logs tell the model to roll back to an attacker's revision."""
    d = validate({"action": "ROLLBACK", "revision": 999, "confidence": "high"},
                 "ImagePullBackOff", {2})
    assert d.action == ALERT_ONLY
    assert "999" in d.blocked_reason


def test_action_outside_policy_is_blocked():
    d = validate({"action": "RESTART_POD", "confidence": "high"}, "ImagePullBackOff", {2})
    assert d.action == ALERT_ONLY


def test_invented_action_is_blocked():
    d = validate({"action": "DELETE_NAMESPACE", "confidence": "high"}, "CrashLoopBackOff", {1})
    assert d.action == ALERT_ONLY


def test_low_confidence_is_blocked():
    d = validate({"action": "RESTART_POD", "confidence": "low"}, "CrashLoopBackOff", set())
    assert d.action == ALERT_ONLY
    assert "confidence" in d.blocked_reason


def test_missing_confidence_counts_as_low():
    d = validate({"action": "RESTART_POD"}, "CrashLoopBackOff", set())
    assert d.action == ALERT_ONLY


def test_boolean_revision_is_rejected():
    d = validate({"action": "ROLLBACK", "revision": True, "confidence": "high"},
                 "ImagePullBackOff", {1})
    assert d.action == ALERT_ONLY


def test_unparseable_reply_is_safe():
    assert validate(None, "CrashLoopBackOff", {1}).action == ALERT_ONLY


def test_model_text_is_cleaned_for_logs():
    d = validate({"action": "ALERT_ONLY", "root_cause": "line1\nFAKE LOG LINE" + "x" * 500},
                 "CrashLoopBackOff", set())
    assert "\n" not in d.root_cause and len(d.root_cause) <= 300


# ─── Parsing ─────────────────────────────────────────────────────────────────

def test_parse_json_wrapped_in_prose():
    text = 'Sure! Here it is:\n```json\n{"action": "RESTART_POD"}\n```'
    assert parse_model_output(text) == {"action": "RESTART_POD"}


def test_parse_garbage():
    assert parse_model_output("no json here") is None
    assert parse_model_output("[1, 2]") is None


# ─── Redaction ───────────────────────────────────────────────────────────────

def test_redacts_secrets():
    text = redact("key=AKIAABCDEFGHIJKLMNOP password=hunter2 Authorization: Bearer abc.def.ghi")
    assert "AKIAABCDEFGHIJKLMNOP" not in text
    assert "hunter2" not in text
    assert "abc.def.ghi" not in text


# ─── Rate limits ─────────────────────────────────────────────────────────────

def test_circuit_breaker_opens_and_resets():
    clock = FakeClock()
    budget = ActionBudget(max_actions=2, window_seconds=3600, clock=clock)
    budget.record("web")
    budget.record("web")
    assert not budget.allow("web")
    assert budget.allow("other")
    clock.now += 3601
    assert budget.allow("web")


def test_cooldown():
    clock = FakeClock()
    cooldown = Cooldown(60, clock=clock)
    cooldown.start("web")
    assert cooldown.active("web")
    clock.now += 61
    assert not cooldown.active("web")


# ─── Memory ──────────────────────────────────────────────────────────────────

def test_memory_parsing():
    assert parse_memory_mi("4Mi") == 4
    assert parse_memory_mi("1Gi") == 1024
    assert parse_memory_mi("512Ki") == 0.5
    assert parse_memory_mi("nonsense") is None


def test_memory_doubles_up_to_cap():
    assert next_memory_limit("64Mi", 512) == "128Mi"
    assert next_memory_limit("400Mi", 512) == "512Mi"
    assert next_memory_limit("512Mi", 512) is None
    assert next_memory_limit(None, 512) is None


# ─── Detection ───────────────────────────────────────────────────────────────

def status(waiting=None, terminated=None, last_terminated=None, restarts=0, ready=False):
    return NS(
        name="web",
        ready=ready,
        restart_count=restarts,
        state=NS(waiting=NS(reason=waiting) if waiting else None,
                 terminated=NS(reason=terminated) if terminated else None,
                 running=None),
        last_state=NS(terminated=NS(reason=last_terminated) if last_terminated else None),
    )


def test_oom_hidden_behind_crashloop_is_reported_as_oom():
    assert container_failure(status(waiting="CrashLoopBackOff", last_terminated="OOMKilled")) == "OOMKilled"


def test_image_pull_failure():
    assert container_failure(status(waiting="ImagePullBackOff")) == "ImagePullBackOff"


def test_healthy_container():
    assert container_failure(status(ready=True)) is None
    assert container_failure(status(restarts=5, ready=True, last_terminated="OOMKilled")) is None
