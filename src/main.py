"""Self-healing agent for Amazon EKS, powered by Amazon Bedrock.

Loop: find failing pods -> gather evidence -> ask the model -> check the
answer against guardrails -> act (or only report) -> verify -> record.

Run in the cluster:  python -m src.main
"""

import logging
import signal
import threading
import time
from collections import defaultdict

from kubernetes.client import ApiException

from . import config
from .bedrock import BedrockAdvisor
from .detection import container_failure
from .guardrails import (
    ALERT_ONLY, INCREASE_MEMORY, RESTART_POD, ROLLBACK,
    ActionBudget, Cooldown, Decision, allowed_actions, next_memory_limit,
    parse_model_output, redact, validate,
)
from .kube import Kube, rollout_complete
from .metrics import Metrics, serve

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-5s | %(message)s",
    datefmt="%H:%M:%S",
)
log = logging.getLogger("agent")
LINE = "─" * 64
MAX_LOG_CHARS = 3000


class Agent:
    def __init__(self, settings: config.Settings):
        self.s = settings
        self.kube = Kube()
        self.advisor = BedrockAdvisor(settings.region, settings.model_id)
        self.cooldown = Cooldown(settings.cooldown_seconds)
        self.budget = ActionBudget(settings.max_actions_per_hour)
        self.metrics = Metrics(settings.check_interval * 3 + settings.verify_timeout + 60)
        # Healthy revisions seen by this process. In dry-run mode this is the only
        # record, because dry-run writes nothing to the Deployment.
        self.seen_good: dict[str, set[str]] = defaultdict(set)
        # Set when Kubernetes asks the pod to stop (SIGTERM). The loop then exits
        # at once, so an old agent never keeps acting next to its replacement.
        self.stopping = threading.Event()

    def stop(self, signum=None, frame=None) -> None:
        if not self.stopping.is_set():
            log.info("Stop requested (SIGTERM): finishing up and exiting")
        self.stopping.set()

    # ─── Main loop ───────────────────────────────────────────────────────────

    def run(self) -> None:
        serve(self.metrics, self.s.port)
        log.info(LINE)
        log.info("  SELF-HEALING AGENT FOR AMAZON EKS")
        log.info(f"  Namespace : {self.s.namespace} (Deployments labelled {self.s.opt_in_label}=true)")
        log.info(f"  Model     : {self.s.model_id} in {self.s.region}")
        log.info(f"  Mode      : {'DRY-RUN (suggest only, change nothing)' if self.s.dry_run else 'AUTO (apply safe fixes)'}")
        log.info(f"  Limits    : {self.s.max_actions_per_hour} fixes per Deployment per hour, "
                 f"memory cap {self.s.max_memory_mi}Mi")
        log.info(LINE)

        while not self.stopping.is_set():
            self.metrics.heartbeat()
            try:
                self.record_healthy_revisions()
                for pod, status, reason in self.find_failures():
                    if self.stopping.is_set():
                        break
                    self.handle(pod, status, reason)
            except ApiException as e:
                log.error(f"Kubernetes API error: {e.status} {e.reason}")
            except Exception:
                log.exception("Unexpected error in the watch loop")
            self.stopping.wait(self.s.check_interval)
        log.info("Agent stopped")

    def record_healthy_revisions(self) -> None:
        """Remember every revision that fully rolled out. Only these are rollback targets."""
        for deploy in self.kube.opted_in_deployments(self.s.namespace, self.s.opt_in_label):
            if not rollout_complete(deploy):
                continue
            revisions = self.kube.revisions(deploy)
            if not revisions:
                continue
            current = revisions[0]
            self.seen_good[deploy.metadata.name].add(current.template_hash)
            if not self.s.dry_run:
                self.kube.remember_known_good(deploy, current.template_hash)

    def find_failures(self):
        for pod in self.kube.list_pods(self.s.namespace):
            if pod.metadata.deletion_timestamp:
                continue
            for status in pod.status.container_statuses or []:
                reason = container_failure(status)
                if reason:
                    yield pod, status, reason
                    break

    # ─── One incident ────────────────────────────────────────────────────────

    def handle(self, pod, status, reason: str) -> None:
        deploy = self.kube.deployment_for_pod(pod)
        if deploy is None:
            return  # only Deployments are in scope
        name = deploy.metadata.name
        if (deploy.metadata.labels or {}).get(self.s.opt_in_label) != "true":
            return
        if self.cooldown.active(name):
            return
        self.cooldown.start(name)
        detected_at = time.monotonic()

        log.info(LINE)
        log.info(f"  🚨 INCIDENT  {name}  pod={pod.metadata.name}  reason={reason}")
        log.info(LINE)

        revisions = self.kube.revisions(deploy)
        current = revisions[0] if revisions else None
        known = set(self.kube.known_good_hashes(deploy)) | self.seen_good[name]
        candidates = [r for r in revisions[1:] if r.template_hash in known or r.available > 0][:3]
        allowed = allowed_actions(reason, bool(candidates))

        logs = self.kube.pod_logs(pod.metadata.name, self.s.namespace, status.name, self.s.log_tail_lines)
        incident = {
            "deployment": name,
            "namespace": self.s.namespace,
            "pod": pod.metadata.name,
            "reason": reason,
            "restarts": status.restart_count or 0,
            "current": {"revision": current.revision if current else "?",
                        "summary": current.summary if current else "unknown"},
            "known_good": [{"revision": r.revision, "summary": r.summary} for r in candidates],
            "allowed_actions": allowed,
            "events": redact(self.kube.pod_events(pod.metadata.name, self.s.namespace)),
            "logs": redact(logs)[-MAX_LOG_CHARS:],
        }
        log.info(f"  📋 Current revision : {incident['current']['revision']}  {incident['current']['summary']}")
        log.info(f"  📋 Known-good       : {[r.revision for r in candidates] or 'none'}")
        log.info(f"  📋 Allowed actions  : {', '.join(allowed)}")

        log.info(f"  🧠 Asking {self.s.model_id} ...")
        bedrock_error = ""
        raw = None
        try:
            text, stats = self.advisor.advise(incident)
            raw = parse_model_output(text)
            self.metrics.gauge("bedrock_latency_seconds", stats["latency_s"])
            log.info(f"     answered in {stats['latency_s']}s "
                     f"({stats['input_tokens']} tokens in, {stats['output_tokens']} out)")
        except Exception as e:
            bedrock_error = f"Bedrock call failed: {e}"
            log.error(f"  ❌ {bedrock_error}")

        if bedrock_error:
            decision = Decision(ALERT_ONLY, "Unknown (no diagnosis)", "", blocked_reason=bedrock_error)
        else:
            decision = validate(raw, reason, {r.revision for r in candidates})

        new_limit = None
        if decision.action == INCREASE_MEMORY:
            new_limit = next_memory_limit(self.memory_limit(deploy, status.name), self.s.max_memory_mi)
            if new_limit is None:
                decision = self.block(decision, f"memory is already at the {self.s.max_memory_mi}Mi cap "
                                                f"or has no limit set")

        if decision.action != ALERT_ONLY and not self.budget.allow(name):
            decision = self.block(decision, f"circuit breaker: {self.s.max_actions_per_hour} automatic "
                                            f"fixes already tried in the last hour")

        target = next((r for r in candidates if r.revision == decision.revision), None)
        plan = self.describe(decision, target, status.name, new_limit)
        self.log_decision(decision, plan)
        self.execute(decision, plan, deploy, pod, status.name, target, new_limit, reason, detected_at)
        log.info(LINE)

    @staticmethod
    def block(decision: Decision, why: str) -> Decision:
        return Decision(ALERT_ONLY, decision.root_cause, decision.explanation,
                        decision.confidence, blocked_reason=why)

    @staticmethod
    def memory_limit(deploy, container: str) -> str | None:
        for c in deploy.spec.template.spec.containers:
            if c.name == container and c.resources and c.resources.limits:
                return c.resources.limits.get("memory")
        return None

    @staticmethod
    def describe(decision: Decision, target, container: str, new_limit: str | None) -> str:
        if decision.action == ROLLBACK and target:
            return f"roll back to revision {target.revision} ({target.summary})"
        if decision.action == RESTART_POD:
            return "delete the failing pod so the Deployment recreates it"
        if decision.action == INCREASE_MEMORY:
            return f"raise the memory limit of container {container} to {new_limit}"
        return "change nothing and report the diagnosis"

    @staticmethod
    def log_decision(decision: Decision, plan: str) -> None:
        log.info("  ┌─ Decision ─────────────────────────────────────────")
        log.info(f"  │ Root cause : {decision.root_cause}")
        log.info(f"  │ Action     : {decision.action} — {plan}")
        if decision.explanation:
            log.info(f"  │ Why        : {decision.explanation}")
        log.info(f"  │ Confidence : {decision.confidence}")
        if decision.blocked_reason:
            log.info(f"  │ 🛡  Guardrail: {decision.blocked_reason}")
        log.info("  └────────────────────────────────────────────────────")

    def execute(self, decision, plan, deploy, pod, container, target, new_limit, reason, detected_at):
        name = deploy.metadata.name

        if decision.action == ALERT_ONLY:
            why = decision.blocked_reason or "no safe automatic fix"
            self.kube.emit_event(deploy, "SelfHealingAlert",
                                 f"{reason}: {decision.root_cause} Not fixed automatically: {why}.",
                                 warning=True)
            self.metrics.incident(reason, ALERT_ONLY, "alerted")
            log.info("  📢 Reported for a human (see: kubectl describe deployment)")
            return

        if self.s.dry_run:
            self.kube.emit_event(deploy, "SelfHealingDryRun",
                                 f"{reason}: {decision.root_cause} Would {plan}.")
            self.metrics.incident(reason, decision.action, "dry_run")
            log.info(f"  🧪 DRY-RUN: would {plan}. Nothing was changed.")
            return

        log.info(f"  🔧 Applying: {plan}")
        try:
            if decision.action == ROLLBACK:
                self.kube.rollback(deploy, target)
            elif decision.action == RESTART_POD:
                self.kube.restart_pod(pod)
            elif decision.action == INCREASE_MEMORY:
                self.kube.set_memory_limit(deploy, container, new_limit)
        except ApiException as e:
            log.error(f"  ❌ Fix failed: {e.status} {e.reason}")
            self.kube.emit_event(deploy, "SelfHealingFailed", f"Could not {plan}: {e.reason}", warning=True)
            self.metrics.incident(reason, decision.action, "failed")
            return

        self.budget.record(name)
        self.kube.emit_event(deploy, "SelfHealingAction", f"{reason}: {decision.root_cause} Action: {plan}.")

        log.info(f"  ⏳ Verifying (up to {self.s.verify_timeout}s) ...")
        healed, _ = self.kube.wait_until_healthy(name, self.s.namespace, self.s.verify_timeout,
                                                 self.metrics.heartbeat)
        elapsed = round(time.monotonic() - detected_at, 1)
        if healed:
            log.info(f"  ✅ HEALED in {elapsed}s from detection. Newest revision is fully ready.")
            self.kube.emit_event(deploy, "SelfHealingResolved", f"Healthy again {elapsed}s after detection.")
            self.metrics.incident(reason, decision.action, "healed")
            self.metrics.gauge("last_time_to_heal_seconds", elapsed)
        else:
            log.warning("  ⚠️  Not healthy after the fix. Leaving it for a human.")
            self.kube.emit_event(deploy, "SelfHealingNotResolved",
                                 f"Still unhealthy {elapsed}s after detection, following: {plan}.",
                                 warning=True)
            self.metrics.incident(reason, decision.action, "not_healed")
        self.cooldown.start(name)


def main() -> None:
    agent = Agent(config.load())
    signal.signal(signal.SIGTERM, agent.stop)
    agent.run()


if __name__ == "__main__":
    main()
