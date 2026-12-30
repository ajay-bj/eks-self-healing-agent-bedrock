# Lab 05: Deploy the agent and check it

⏱ 10 minutes · 💰 free

By the end of this step the agent will be running. You'll have checked every link in the chain: **Kubernetes RBAC → IRSA → AWS credentials → Amazon Bedrock**, before you break anything.

```bash
source ~/self-healing-lab.env
echo "$AGENT_ROLE_ARN  $AGENT_IMAGE"   # both must be set (Labs 02 and 03)
```

The first line loads your saved settings (created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). The second prints values that contain your account ID, so blur them if you share your screen.

---

## 5.1 Deploy the service account and its permissions

[`k8s/20-agent-rbac.yaml`](../../k8s/20-agent-rbac.yaml) contains three objects:

- A **ServiceAccount**, annotated with your IAM role ARN. This links Kubernetes to IAM (IRSA).
- A **Role** in `demo`, not a ClusterRole. It allows reading pods, logs, events, Deployments and ReplicaSets, plus exactly four changes:
  - delete a pod
  - patch a Deployment
  - create an event
- A **RoleBinding** that gives the Role to the ServiceAccount.

```bash
sh scripts/fill.sh k8s/20-agent-rbac.yaml | kubectl apply -f -
```

```
serviceaccount/self-healing-agent created
role.rbac.authorization.k8s.io/self-healing-agent created
rolebinding.rbac.authorization.k8s.io/self-healing-agent created
```

### ✅ Check: RBAC allows exactly what it should

```bash
SA=system:serviceaccount:self-healing-system:self-healing-agent
kubectl auth can-i delete pods             -n demo                --as=$SA   # yes
kubectl auth can-i patch deployments       -n demo                --as=$SA   # yes
kubectl auth can-i delete deployments      -n demo                --as=$SA   # no
kubectl auth can-i get secrets             -n demo                --as=$SA   # no
kubectl auth can-i delete pods             -n kube-system         --as=$SA   # no
kubectl auth can-i patch deployments       -n self-healing-system --as=$SA   # no
```

These checks show least privilege. The agent can't read Secrets, can't delete Deployments, and can't touch any other namespace, including its own.

### ✅ Check: the IRSA annotation

```bash
kubectl -n self-healing-system get sa self-healing-agent \
  -o jsonpath='{.metadata.annotations.eks\.amazonaws\.com/role-arn}{"\n"}'
```

This must print your `AGENT_ROLE_ARN`.

![RBAC allows only what the agent needs](images/lab05-rbac.png)

## 5.2 Deploy the agent

[`k8s/30-agent.yaml`](../../k8s/30-agent.yaml) runs the agent with `MODE=auto`. It runs as non-root, with a read-only filesystem and all Linux capabilities dropped.

```bash
sh scripts/fill.sh k8s/30-agent.yaml | kubectl apply -f -
kubectl -n self-healing-system rollout status deployment/self-healing-agent
```

```
deployment "self-healing-agent" successfully rolled out
```

![The agent is running](images/lab05-deploy.png)

## 5.3 ✅ Check: the pod received AWS credentials, not keys

```bash
kubectl -n self-healing-system exec deploy/self-healing-agent -- env | grep '^AWS_'
```

```
AWS_ROLE_ARN=arn:aws:iam::<ACCOUNT_ID>:role/self-healing-agent
AWS_WEB_IDENTITY_TOKEN_FILE=/var/run/secrets/eks.amazonaws.com/serviceaccount/token
...
```

EKS injected a token file and a role ARN. There is no `AWS_ACCESS_KEY_ID`. Now prove that AWS accepts it:

```bash
kubectl -n self-healing-system exec deploy/self-healing-agent -- \
  python -c "import boto3; print(boto3.client('sts').get_caller_identity()['Arn'])"
```

```
arn:aws:sts::<ACCOUNT_ID>:assumed-role/self-healing-agent/botocore-session-...
```

## 5.4 ✅ Check: the pod can reach Amazon Nova Pro

```bash
kubectl -n self-healing-system exec deploy/self-healing-agent -- python -c "
import boto3
r = boto3.client('bedrock-runtime', region_name='us-east-1').converse(
    modelId='amazon.nova-pro-v1:0',
    messages=[{'role': 'user', 'content': [{'text': 'Reply with the single word OK'}]}])
print(r['output']['message']['content'][0]['text'])"
```

```
OK
```

If this works, the whole path works: pod → IRSA → IAM → Bedrock.

![The pod gets a short-lived role session (no access keys) and can call Nova Pro](images/lab05-irsa.png)

## 5.5 ✅ Check: the agent's logs

```bash
kubectl -n self-healing-system logs deploy/self-healing-agent
```

```
| INFO  | Using in-cluster Kubernetes config
| INFO  | ────────────────────────────────────────────────────────────────
| INFO  |   SELF-HEALING AGENT FOR AMAZON EKS
| INFO  |   Namespace : demo (Deployments labelled self-healing/enabled=true)
| INFO  |   Model     : amazon.nova-pro-v1:0 in us-east-1
| INFO  |   Mode      : AUTO (apply safe fixes)
| INFO  |   Limits    : 3 fixes per Deployment per hour, memory cap 512Mi
| INFO  | ────────────────────────────────────────────────────────────────
| INFO  | Recorded known-good revision of demo-web (hash xxxxxxxxxx)
```

The last line matters: the agent has seen `demo-web` fully healthy, so that revision can be a rollback target. Confirm it was saved on the Deployment:

```bash
kubectl -n demo get deploy demo-web \
  -o jsonpath='{.metadata.annotations.self-healing/known-good-hashes}{"\n"}'
```

![The agent starts and records the healthy revision](images/lab05-logs.png)

## 5.6 ✅ Check: health and metrics endpoints

```bash
kubectl -n self-healing-system port-forward deploy/self-healing-agent 8000:8000 >/dev/null &
until curl -s localhost:8000/healthz; do sleep 1; done; echo   # waits until the tunnel is up
curl -s localhost:8000/metrics | head
kill %1
```

`/healthz` returns `ok`. `/metrics` returns Prometheus counters, which fill up after the first incident.

![Health and metrics endpoints](images/lab05-health.png)

## Troubleshooting

| Problem | Fix |
|---|---|
| Agent pod in `ImagePullBackOff` | The image isn't in ECR yet (Lab 03), or `AGENT_IMAGE` is wrong. Run `kubectl -n self-healing-system describe pod -l app=self-healing-agent`. |
| Step 5.3 shows no `AWS_ROLE_ARN` | The ServiceAccount annotation was missing when the pod started. Fix it (step 5.1), then run `kubectl -n self-healing-system rollout restart deploy/self-healing-agent`. |
| `AccessDenied ... AssumeRoleWithWebIdentity` | The trust policy's `OIDC_PROVIDER` doesn't match this cluster, for example because you recreated the cluster. Redo Lab 02 with `aws iam update-assume-role-policy`. |
| `AccessDeniedException` from Bedrock in step 5.4 | Check the role's inline policy (Lab 02) and Nova Pro access (Lab 00, step 0.4) |
| Logs show `Forbidden` | RBAC wasn't applied. Repeat step 5.1. |

---

⬅️ [Lab 04](04-deploy-demo-app.md) · ➡️ **Next:** [Lab 06: Break it and watch it heal](06-self-healing-demos.md)
