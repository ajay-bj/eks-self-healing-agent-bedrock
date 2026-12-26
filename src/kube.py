"""Everything the agent reads from, or changes in, Kubernetes."""

import logging
import time
from dataclasses import dataclass
from datetime import datetime, timezone

from kubernetes import client, config

from .detection import container_failure

log = logging.getLogger("agent")

# kubernetes-client 37+ sends every PATCH as JSON Patch unless told otherwise.
STRATEGIC_MERGE = "application/strategic-merge-patch+json"
JSON_PATCH = "application/json-patch+json"

REVISION_ANNOTATION = "deployment.kubernetes.io/revision"
KNOWN_GOOD_ANNOTATION = "self-healing/known-good-hashes"
MAX_KNOWN_GOOD = 5


@dataclass
class Revision:
    revision: int
    template_hash: str
    replica_set: object
    summary: str
    available: int


def summarize_template(template) -> str:
    parts = []
    for c in template.spec.containers or []:
        limits = (c.resources.limits if c.resources else None) or {}
        text = f"{c.name}: image={c.image}, memory_limit={limits.get('memory', 'none')}"
        if c.command:
            text += f", command={c.command}"
        if c.args:
            text += f", args={c.args}"
        parts.append(text)
    return "; ".join(parts)[:400]


def selector_of(deploy) -> str:
    labels = deploy.spec.selector.match_labels or {}
    return ",".join(f"{k}={v}" for k, v in labels.items())


def rollout_complete(deploy) -> bool:
    """Same idea as `kubectl rollout status`: the newest revision is fully available."""
    status = deploy.status
    desired = deploy.spec.replicas if deploy.spec.replicas is not None else 1
    return (
        (status.observed_generation or 0) >= (deploy.metadata.generation or 0)
        and (status.updated_replicas or 0) == desired
        and (status.replicas or 0) == desired
        and (status.available_replicas or 0) >= desired
        and not status.unavailable_replicas
    )


class Kube:
    def __init__(self):
        try:
            config.load_incluster_config()
            log.info("Using in-cluster Kubernetes config")
        except config.ConfigException:
            config.load_kube_config()
            log.info("Using local kubeconfig")
        self.core = client.CoreV1Api()
        self.apps = client.AppsV1Api()
        self.api = client.ApiClient()

    # ─── Read ────────────────────────────────────────────────────────────────

    def list_pods(self, namespace: str):
        return self.core.list_namespaced_pod(namespace).items

    def opted_in_deployments(self, namespace: str, label: str):
        return self.apps.list_namespaced_deployment(
            namespace, label_selector=f"{label}=true"
        ).items

    def deployment_for_pod(self, pod):
        namespace = pod.metadata.namespace
        for ref in pod.metadata.owner_references or []:
            if ref.kind != "ReplicaSet":
                continue
            rs = self.apps.read_namespaced_replica_set(ref.name, namespace)
            for owner in rs.metadata.owner_references or []:
                if owner.kind == "Deployment":
                    return self.apps.read_namespaced_deployment(owner.name, namespace)
        return None

    def read_deployment(self, name: str, namespace: str):
        return self.apps.read_namespaced_deployment(name, namespace)

    def revisions(self, deploy) -> list[Revision]:
        """ReplicaSets owned by this Deployment, newest revision first."""
        items = self.apps.list_namespaced_replica_set(
            deploy.metadata.namespace, label_selector=selector_of(deploy)
        ).items
        result = []
        for rs in items:
            owners = rs.metadata.owner_references or []
            if not any(o.uid == deploy.metadata.uid for o in owners):
                continue
            try:
                number = int((rs.metadata.annotations or {}).get(REVISION_ANNOTATION, ""))
            except ValueError:
                continue
            result.append(Revision(
                revision=number,
                template_hash=(rs.metadata.labels or {}).get("pod-template-hash", ""),
                replica_set=rs,
                summary=summarize_template(rs.spec.template),
                available=rs.status.available_replicas or 0,
            ))
        return sorted(result, key=lambda r: r.revision, reverse=True)

    def pod_events(self, pod_name: str, namespace: str, limit: int = 10) -> str:
        events = self.core.list_namespaced_event(
            namespace, field_selector=f"involvedObject.name={pod_name}"
        ).items

        def when(e):
            return e.last_timestamp or e.event_time or e.metadata.creation_timestamp

        events = sorted(events, key=lambda e: when(e) or datetime.min.replace(tzinfo=timezone.utc))
        lines = [f"{e.type} {e.reason}: {e.message}" for e in events[-limit:]]
        return "\n".join(lines) or "No events found"

    def pod_logs(self, pod_name: str, namespace: str, container: str, tail: int) -> str:
        for previous in (True, False):
            try:
                text = self.core.read_namespaced_pod_log(
                    pod_name, namespace, container=container, tail_lines=tail, previous=previous
                )
                if text:
                    return text
            except client.ApiException:
                continue
        return "No logs available (the container may never have started)"

    # ─── Known-good revisions ────────────────────────────────────────────────

    @staticmethod
    def known_good_hashes(deploy) -> list[str]:
        value = (deploy.metadata.annotations or {}).get(KNOWN_GOOD_ANNOTATION, "")
        return [h for h in value.split(",") if h]

    def remember_known_good(self, deploy, template_hash: str) -> None:
        """Record a revision that was fully healthy, on the Deployment itself.

        Changing metadata annotations does not start a rollout, and the record
        survives agent restarts.
        """
        hashes = self.known_good_hashes(deploy)
        if template_hash in hashes:
            return
        hashes = (hashes + [template_hash])[-MAX_KNOWN_GOOD:]
        self.apps.patch_namespaced_deployment(
            deploy.metadata.name, deploy.metadata.namespace,
            {"metadata": {"annotations": {KNOWN_GOOD_ANNOTATION: ",".join(hashes)}}},
            _content_type=STRATEGIC_MERGE,
        )
        log.info(f"Recorded known-good revision of {deploy.metadata.name} (hash {template_hash})")

    # ─── Act ─────────────────────────────────────────────────────────────────

    def rollback(self, deploy, target: Revision) -> None:
        """Equivalent of `kubectl rollout undo --to-revision`: replace the whole pod template."""
        template = self.api.sanitize_for_serialization(target.replica_set.spec.template)
        template.get("metadata", {}).get("labels", {}).pop("pod-template-hash", None)
        self.apps.patch_namespaced_deployment(
            deploy.metadata.name, deploy.metadata.namespace,
            [{"op": "replace", "path": "/spec/template", "value": template}],
            _content_type=JSON_PATCH,
        )

    def restart_pod(self, pod) -> None:
        self.core.delete_namespaced_pod(pod.metadata.name, pod.metadata.namespace)

    def set_memory_limit(self, deploy, container: str, limit: str) -> None:
        body = {"spec": {"template": {"spec": {"containers": [
            {"name": container, "resources": {"limits": {"memory": limit}}}
        ]}}}}
        self.apps.patch_namespaced_deployment(
            deploy.metadata.name, deploy.metadata.namespace, body, _content_type=STRATEGIC_MERGE
        )

    def emit_event(self, deploy, reason: str, message: str, warning: bool = False) -> None:
        """Write the decision to the Deployment's events: `kubectl describe deployment` shows it."""
        now = datetime.now(timezone.utc)
        event = client.CoreV1Event(
            metadata=client.V1ObjectMeta(generate_name=f"{deploy.metadata.name}.self-healing-"),
            involved_object=client.V1ObjectReference(
                api_version="apps/v1", kind="Deployment", name=deploy.metadata.name,
                namespace=deploy.metadata.namespace, uid=deploy.metadata.uid,
            ),
            reason=reason,
            message=message[:1000],
            type="Warning" if warning else "Normal",
            source=client.V1EventSource(component="self-healing-agent"),
            first_timestamp=now,
            last_timestamp=now,
            count=1,
        )
        try:
            self.core.create_namespaced_event(deploy.metadata.namespace, event)
        except client.ApiException as e:
            log.warning(f"Could not write Kubernetes event: {e.reason}")

    # ─── Verify ──────────────────────────────────────────────────────────────

    def is_healthy(self, name: str, namespace: str) -> bool:
        deploy = self.read_deployment(name, namespace)
        if not rollout_complete(deploy):
            return False
        pods = self.core.list_namespaced_pod(namespace, label_selector=selector_of(deploy)).items
        for pod in pods:
            if pod.metadata.deletion_timestamp:
                continue
            for cs in pod.status.container_statuses or []:
                if container_failure(cs) or not cs.ready:
                    return False
        return True

    def wait_until_healthy(self, name: str, namespace: str, timeout: int, heartbeat) -> tuple[bool, float]:
        """Poll until the newest revision is fully ready, or time runs out."""
        started = time.monotonic()
        time.sleep(5)
        while time.monotonic() - started < timeout:
            heartbeat()
            try:
                if self.is_healthy(name, namespace):
                    return True, round(time.monotonic() - started, 1)
            except client.ApiException as e:
                log.warning(f"Health check failed: {e.reason}")
            time.sleep(5)
        return False, round(time.monotonic() - started, 1)
