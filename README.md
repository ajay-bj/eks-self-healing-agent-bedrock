# Self-healing Kubernetes on Amazon EKS with Amazon Bedrock

**An AI agent that finds failing pods on Amazon EKS, asks Amazon Nova Pro for the root cause, and fixes them safely: guardrails decide what it may do, it acts only on workloads you opt in, and no AWS access keys exist anywhere.**

<!-- Record a 20-second GIF (break a pod → agent diagnoses → site recovers) and add it here:
![Demo](docs/demo.gif) -->

```
Pod fails → agent detects it (15 s) → collects events + logs → Amazon Nova Pro suggests a fix
          → guardrails check the suggestion → agent applies it (or only reports) → verifies the rollout
```

## Why this is more than a restart loop

Kubernetes already restarts crashed containers. It cannot tell *why* they crashed, so a bad image tag or a wrong memory limit stays broken forever. This agent:

| Kubernetes alone | With the agent |
|---|---|
| Restarts the container again and again | Reads events and logs, and Nova Pro explains the root cause in one sentence |
| A bad release stays broken | Rolls back to the last revision that was **seen fully healthy** |
| Nobody knows what happened | Every decision is written as a Kubernetes Event on the Deployment and exported as Prometheus metrics |
| — | Refuses to guess: a missing Secret is reported to a human, never "fixed" |

## Architecture

```mermaid
flowchart LR
    subgraph EKS["Amazon EKS cluster"]
        subgraph SYS["namespace: self-healing-system"]
            A["self-healing-agent<br/>(Python)"]
        end
        subgraph DEMO["namespace: demo"]
            W["demo-web<br/>label self-healing/enabled=true"]
        end
        A -- "watch pods, read logs + events<br/>(namespaced Role)" --> W
        A -- "rollback / restart / raise memory<br/>(only after guardrails)" --> W
    end
    A -- "Converse API<br/>IRSA, short-lived credentials" --> B["Amazon Bedrock<br/>Amazon Nova Pro"]
    GH["GitHub Actions<br/>(OIDC, no keys)"] -- "push image" --> ECR["Amazon ECR"]
    ECR -- "pull" --> A
```

## Guardrails: the model suggests, the code decides

| Guardrail | What it prevents |
|---|---|
| **Action allowlist per failure type** | The model can only choose from actions the code allows for that failure. A missing Secret is always `ALERT_ONLY`. |
| **Known-good rollback targets** | Rollback is only allowed to a revision the agent saw fully rolled out. An answer such as "roll back to revision 999" is rejected. |
| **Logs are untrusted** | Logs go to the model inside a marked block with an instruction to never follow them, and secrets are redacted first. The guardrails apply even if the model is fooled. |
| **Low confidence → no action** | If Nova Pro is unsure, a human gets the diagnosis instead of the cluster getting a guess. |
| **Circuit breaker** | At most 3 automatic fixes per Deployment per hour. After that it only reports. |
| **Memory cap** | `INCREASE_MEMORY` doubles the limit, never above 512Mi. |
| **Opt-in only** | Only Deployments labelled `self-healing/enabled=true` are touched. |
| **Least privilege** | A namespaced Role (not a ClusterRole), and an IAM policy that can invoke one model and nothing else. |
| **Dry-run mode** | `MODE=dry-run` shows what it would do and changes nothing. A good first step on a real cluster. |
| **Fail safe** | If Bedrock is down or the reply is not valid JSON, the agent reports and does nothing. |

All of these rules live in [`src/guardrails.py`](src/guardrails.py) and are covered by unit tests, including a prompt-injection case: `python -m pytest -q`.

## What it handles

| Failure | Typical cause | Actions it may take |
|---|---|---|
| `ImagePullBackOff`, `ErrImagePull` | Bad image tag in a release | `ROLLBACK` |
| `OOMKilled` | Memory limit too low, or a leak | `ROLLBACK`, `INCREASE_MEMORY`, `RESTART_POD` |
| `CrashLoopBackOff` | Bad config or code in a release, or a transient crash | `ROLLBACK`, `RESTART_POD` |
| `CreateContainerConfigError` | Missing Secret or ConfigMap | `ALERT_ONLY` (with the diagnosis) |

Every incident ends with verification: the agent waits until the **newest** revision is fully ready, like `kubectl rollout status`, before it reports "healed".

## Quick start

You need AWS CLI v2, `eksctl`, `kubectl` and `envsubst`, and access to Amazon Nova Pro in `us-east-1`. Run the commands in a bash shell (AWS CloudShell, Linux, macOS, WSL or Git Bash).

```bash
# 1. Cluster (about 15-20 minutes)
eksctl create cluster -f infra/cluster.yaml

# 2. IAM role for the agent (IRSA) and an ECR repository: see docs/setup.md
# 3. Push to GitHub: Actions runs the tests, builds the image and pushes it to ECR

# 4. Deploy
kubectl apply -f k8s/00-namespaces.yaml -f k8s/10-demo-app.yaml
envsubst '${AGENT_ROLE_ARN}' < k8s/20-agent-rbac.yaml | kubectl apply -f -
envsubst '${AGENT_IMAGE}'    < k8s/30-agent.yaml      | kubectl apply -f -

# 5. Watch it work
kubectl -n self-healing-system logs -f deploy/self-healing-agent
kubectl -n demo set image deployment/demo-web nginx=nginx:9.9-does-not-exist
```

- **Full step-by-step setup:** [docs/setup.md](docs/setup.md)
- **Five live demos with expected output:** [docs/demo-script.md](docs/demo-script.md)
- **Design, prompt and guardrails in detail:** [docs/how-it-works.md](docs/how-it-works.md)

## Example run

```
🚨 INCIDENT  demo-web  pod=demo-web-6d4f9-x2k  reason=ImagePullBackOff
📋 Current revision : 2  nginx: image=nginx:9.9-does-not-exist, memory_limit=128Mi
📋 Known-good       : [1]
📋 Allowed actions  : ROLLBACK, ALERT_ONLY
🧠 Asking amazon.nova-pro-v1:0 ...
┌─ Decision ─────────────────────────────────────────
│ Root cause : The image tag nginx:9.9-does-not-exist does not exist in the registry.
│ Action     : ROLLBACK — roll back to revision 1 (nginx: image=nginx:1.27-alpine, memory_limit=128Mi)
│ Confidence : high
└────────────────────────────────────────────────────
🔧 Applying: roll back to revision 1
✅ HEALED in 41.3s from detection. Newest revision is fully ready.
```

*Illustrative: Nova Pro's wording and the timings vary from run to run.*

## Why Amazon Nova Pro

- **Cost.** One diagnosis is about 1,500 input tokens and 150 output tokens, which is well under one US cent at Nova Pro's on-demand price. Check the [Bedrock pricing page](https://aws.amazon.com/bedrock/pricing/) for current rates.
- **One API for every model.** The agent uses the Bedrock **Converse API**, so you can switch models by changing `BEDROCK_MODEL_ID`. Update the IAM policy to match.
- **Data stays in AWS.** Logs and events go to Bedrock in your own account and Region, using short-lived IRSA credentials.

## Configuration

| Variable | Default | Meaning |
|---|---|---|
| `MODE` | `dry-run` | `auto` applies fixes. `dry-run` only reports. The demo manifest sets `auto`. |
| `WATCH_NAMESPACE` | `demo` | Namespace to watch. RBAC must match. |
| `OPT_IN_LABEL` | `self-healing/enabled` | Only Deployments with this label set to `"true"` |
| `BEDROCK_MODEL_ID` | `amazon.nova-pro-v1:0` | Any Bedrock model that supports Converse |
| `BEDROCK_REGION` | `us-east-1` | Bedrock Region |
| `CHECK_INTERVAL_SECONDS` | `30` | How often to scan (the manifest uses 15) |
| `VERIFY_TIMEOUT_SECONDS` | `120` | How long to wait for a fix to roll out |
| `COOLDOWN_SECONDS` | `180` | Quiet period per Deployment after an incident (the manifest uses 60) |
| `MAX_ACTIONS_PER_HOUR` | `3` | Circuit breaker per Deployment |
| `MAX_MEMORY_MI` | `512` | Highest memory limit `INCREASE_MEMORY` may set |

Endpoints on port 8000: `/healthz` (fails if the watch loop stalls) and `/metrics` (Prometheus format).

## Project structure

```
├── src/
│   ├── main.py          # the loop: detect → diagnose → guard → act → verify
│   ├── guardrails.py    # every safety rule (pure Python, unit tested)
│   ├── detection.py     # is this container failing, and why
│   ├── bedrock.py       # prompt + Converse API call
│   ├── kube.py          # Kubernetes reads, fixes, events, verification
│   ├── metrics.py       # /healthz and /metrics
│   └── config.py        # environment variables
├── tests/               # guardrail tests, no cluster needed
├── k8s/                 # namespaces, demo app, RBAC, agent
├── iam/                 # least-privilege IAM policies (templates for envsubst)
├── infra/cluster.yaml   # eksctl cluster config for a low-cost demo
├── docs/                # setup, demo script, design, talk outline
└── .github/workflows/   # tests → build → push to ECR with GitHub OIDC
```

## Cost

| Resource | Approximate cost |
|---|---|
| EKS control plane | $0.10 per hour |
| 1 × t3.medium node, disk and public IP | about $0.06 per hour |
| Amazon Nova Pro | under $0.01 per incident |
| ECR | cents per month |
| **A 3-hour demo session** | **about $0.50** |

The cluster config has no NAT gateway, which saves about $0.045 per hour. **Delete everything when you finish:** [cleanup steps](docs/setup.md#cleanup).

## Limitations and roadmap

This is a learning project and a pattern to build on, not a product. Run it in `dry-run` mode before you let it act on anything you care about.

- It watches one namespace, handles one incident at a time, and keeps its circuit breaker in memory, so restarting the agent resets it.
- It only handles Deployments, not StatefulSets or Jobs.
- **Next steps:** Slack or Amazon SNS alerts for `ALERT_ONLY`, EKS Pod Identity in place of IRSA, Amazon Bedrock Guardrails on the prompt, a human approval step for production namespaces, and a Helm chart.

## License

[MIT](LICENSE)
