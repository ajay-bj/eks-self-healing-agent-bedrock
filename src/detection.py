"""Decide whether a container is failing, and why. No Kubernetes imports needed."""

from .guardrails import CONFIG_REASONS, CRASH_REASONS, IMAGE_REASONS, OOM

WATCHED_WAITING_REASONS = IMAGE_REASONS | CRASH_REASONS | CONFIG_REASONS


def container_failure(cs) -> str | None:
    """Return the failure reason for a V1ContainerStatus, or None if it looks fine.

    OOMKilled usually shows up as CrashLoopBackOff with the *previous* run
    terminated by OOMKilled, so the last state is checked first.
    """
    state = cs.state
    last = cs.last_state.terminated if cs.last_state else None

    if state and state.terminated and state.terminated.reason == OOM:
        return OOM
    if last and last.reason == OOM and not cs.ready:
        return OOM
    if state and state.waiting and state.waiting.reason in WATCHED_WAITING_REASONS:
        return state.waiting.reason
    if (cs.restart_count or 0) >= 3 and not cs.ready:
        return "CrashLoopBackOff"
    return None
