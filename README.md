# Self-healing Kubernetes on Amazon EKS with Amazon Bedrock

![Self-Healing Agent for Amazon EKS: Amazon Nova Pro diagnoses the failure, guardrails decide the fix](docs/images/banner.svg)

**An AI agent that finds failing pods on Amazon EKS, asks the Amazon Nova Pro LLM on Amazon Bedrock for the root cause, and fixes them safely: guardrails decide what it may do, it acts only on workloads you opt in, and no AWS access keys exist anywhere.**

## 🎬 Watch it heal a real cluster

[![Watch the video on YouTube: I built an AI agent that fixes Kubernetes by itself](docs/images/video-thumbnail.jpg)](https://www.youtube.com/watch?v=LtbCaQ0xAaQ)

**[▶ Watch the full video on YouTube (17 min, 4K)](https://www.youtube.com/watch?v=LtbCaQ0xAaQ)**: four real failures, then the complete build. In the last one, the agent refuses to act.

| Jump to | What happens |
|---|---|
| [▶ 2:56 Bad image tag](https://www.youtube.com/watch?v=LtbCaQ0xAaQ&t=176s) | Rolled back, healed in 11 seconds |
| [▶ 4:45 Out of memory (OOMKilled)](https://www.youtube.com/watch?v=LtbCaQ0xAaQ&t=285s) | More memory, healed in 71 seconds |
| [▶ 6:33 CrashLoopBackOff](https://www.youtube.com/watch?v=LtbCaQ0xAaQ&t=393s) | Reads the crash logs, healed in 11 seconds |
| [▶ 7:49 Missing Secret](https://www.youtube.com/watch?v=LtbCaQ0xAaQ&t=469s) | Does not guess: it reports to a human |
| [▶ 9:48 Build it yourself](https://www.youtube.com/watch?v=LtbCaQ0xAaQ&t=588s) | EKS, IAM, GitHub Actions, ECR and the agent |

![The self-healing loop: detect, collect evidence, ask Amazon Nova Pro, guardrails check, act, verify and record](docs/images/heal-loop.svg)

> **🧪 Build it yourself:** a step-by-step lab takes you from an empty AWS account to a self-healing cluster, and back to zero cost, in about 90 minutes. Every step has a check, so you know it worked before you move on. **[Start the lab →](#hands-on-lab-step-by-step)**

## Why this is more than a restart loop

Kubernetes already restarts crashed containers. It cannot tell *why* they crashed, so a bad image tag or a wrong memory limit stays broken forever. This agent:

| Kubernetes alone | With the agent |
|---|---|
| Restarts the container again and again | Reads events and logs, and Nova Pro explains the root cause in one sentence |
| A bad release stays broken | Rolls back to the last revision that was **seen fully healthy** |
| Nobody knows what happened | Every decision is written as a Kubernetes Event on the Deployment and exported as Prometheus metrics |
| — | Refuses to guess: a missing Secret is reported to a human, never "fixed" |

## Architecture

![Architecture: GitHub Actions pushes the image to ECR; the agent in EKS asks Amazon Nova Pro and acts on the demo namespace only when the guardrails allow it](docs/images/architecture.svg)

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
| `OOMKilled` | Memory limit too low for the release, or a leak | `ROLLBACK`, `INCREASE_MEMORY`, `RESTART_POD` |
| `CrashLoopBackOff` | Bad config or code in a release, or a transient crash | `ROLLBACK`, `RESTART_POD` |
| `CreateContainerConfigError` | Missing Secret or ConfigMap | `ALERT_ONLY` (with the diagnosis) |

Every incident ends with verification: the agent waits until the **newest** revision is fully ready, like `kubectl rollout status`, before it reports "healed".

## Hands-on lab (step by step)

Follow the labs in order. Each one says how long it takes and what it costs, and ends with **✅ checks** showing exactly what you should see.

| # | Lab | What you do | Time |
|---|---|---|---|
| 00 | [Prerequisites](docs/lab/00-prerequisites.md) | Install the tools, sign in the AWS CLI, test Amazon Nova Pro, save your variables | 15 min |
| 01 | [Create the EKS cluster](docs/lab/01-create-eks-cluster.md) | Use eksctl to create one node and an IAM OIDC provider; check the nodes and OIDC | 20 min |
| 02 | [IAM role for the agent (IRSA)](docs/lab/02-iam-for-the-agent.md) | Create a role only the agent's service account can use, allowed to invoke one model | 5 min |
| 03 | [Build and push the image](docs/lab/03-build-and-push-image.md) | Use GitHub Actions with OIDC (no secrets), or Docker; check the image in ECR | 10 min |
| 04 | [Deploy the demo app](docs/lab/04-deploy-demo-app.md) | Create the namespaces, deploy the nginx app and start the uptime ticker | 5 min |
| 05 | [Deploy the agent and check it](docs/lab/05-deploy-the-agent.md) | Check RBAC with `can-i`, IRSA credentials, a Bedrock call from the pod, the logs and the metrics | 10 min |
| 06 | [Break it and watch it heal](docs/lab/06-self-healing-demos.md) | Five failures: bad image, OOM, config crash, missing Secret, dry-run | 20 min |
| 07 | [Clean up everything](docs/lab/07-cleanup.md) | Delete it all in reverse order, then check every resource is gone | 15 min |

**You need:** an AWS account you can experiment in, a bash terminal (Git Bash, WSL, macOS or Linux), and about $0.50 for the session.

**Already know the tools?** This is the short version:

```bash
eksctl create cluster -f infra/cluster.yaml                       # Lab 01
# Lab 02: IAM role (IRSA) · Lab 03: image in ECR
kubectl apply -f k8s/00-namespaces.yaml -f k8s/10-demo-app.yaml   # Lab 04
sh scripts/fill.sh k8s/20-agent-rbac.yaml | kubectl apply -f -
sh scripts/fill.sh k8s/30-agent.yaml      | kubectl apply -f -   # Lab 05
kubectl -n demo set image deployment/demo-web nginx=nginx:9.9-does-not-exist  # Lab 06
```

For the design, the prompt and every guardrail in detail, see [docs/how-it-works.md](docs/how-it-works.md).

## Example run

Real output from a full run of the labs on a fresh EKS cluster (Kubernetes 1.37, December 2026). A bad image tag was pushed, Nova Pro answered in about 1 second, and the app was healthy again **6.1 seconds** after the agent detected the failure:

![The agent rolls back a bad image tag](docs/lab/images/demo1-bad-image.png)

Results of the five demos in that run:

| Demo | Failure | Nova Pro chose | Result |
|---|---|---|---|
| 1 | Bad image tag (`ErrImagePull`) | `ROLLBACK` | Healed 6.1 s after detection |
| 2 | Release needs more memory (`OOMKilled`) | `INCREASE_MEMORY` (128Mi → 256Mi, set by the code) | Healed 85.9 s after detection |
| 3 | Bad nginx directive (`CrashLoopBackOff`) | `ROLLBACK`, citing the error in the logs | Healed 10.8 s after detection |
| 4 | Missing Secret (`CreateContainerConfigError`) | `ALERT_ONLY` (the only allowed action) | Reported for a human; nothing changed |
| 5 | Bad image tag in dry-run mode | Suggested `ROLLBACK` | Nothing changed until switched to auto |

Nova Pro's wording and the timings vary from run to run. Demo 2 takes longer because the release itself loads 200 MB on every start.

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
├── iam/                 # least-privilege IAM policies (templates)
├── scripts/fill.sh      # fills ${ACCOUNT_ID} etc. into the templates
├── infra/cluster.yaml   # eksctl cluster config for a low-cost demo
├── docs/lab/            # the step-by-step hands-on lab (00–07), with screenshots
├── docs/images/         # banner and diagrams (SVG, made by generate.py)
├── docs/                # design notes and a talk outline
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

The cluster config has no NAT gateway, which saves about $0.045 per hour. **Delete everything when you finish:** [Lab 07](docs/lab/07-cleanup.md).

## Limitations and roadmap

This is a learning project and a pattern to build on, not a product. Run it in `dry-run` mode before you let it act on anything you care about.

- It watches one namespace, handles one incident at a time, and keeps its circuit breaker in memory, so restarting the agent resets it.
- It only handles Deployments, not StatefulSets or Jobs.
- **Next steps:** Slack or Amazon SNS alerts for `ALERT_ONLY`, EKS Pod Identity in place of IRSA, Amazon Bedrock Guardrails on the prompt, a human approval step for production namespaces, and a Helm chart.

## License

[MIT](LICENSE)
