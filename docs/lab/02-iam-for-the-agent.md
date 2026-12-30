# Lab 02: IAM role for the agent (IRSA)

⏱ 5 minutes · 💰 free

By the end of this step you will have an IAM role that **only** the agent's Kubernetes service account can use, and that can do **one** thing: invoke Amazon Nova Pro.

```bash
source ~/self-healing-lab.env
```

This loads your saved settings into the terminal (the file was created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). Run it once in every new terminal, from the repo's main folder.

---

## How IRSA works, in 4 lines

1. The agent's pod runs as the Kubernetes service account `self-healing-system/self-healing-agent`.
2. EKS gives that pod a signed token from the cluster's OIDC provider (Lab 01).
3. AWS STS checks the token against the role's **trust policy**, and returns credentials that expire.
4. The AWS SDK in the pod does all of this automatically. **No access keys exist anywhere.**

## 2.1 Read the two policies

> 📖 **Read only: don't paste these into the terminal.** The `json` blocks below are short pieces of the policy files, shown so you can see what they allow. The commands to run start in 2.2.

In one sentence: the **trust policy** says **who** may use the role (only the agent's pod), and the **permission policy** says **what** the role may do (only call Nova Pro).

**Who may use the role:** [`iam/agent-trust-policy.json`](../../iam/agent-trust-policy.json). The trust policy allows only one service account in this cluster:

```json
"${OIDC_PROVIDER}:sub": "system:serviceaccount:self-healing-system:self-healing-agent"
```

**What the role may do:** [`iam/agent-bedrock-policy.json`](../../iam/agent-bedrock-policy.json). One action, on one model:

```json
"Action": "bedrock:InvokeModel",
"Resource": "arn:aws:bedrock:${AWS_REGION}::foundation-model/amazon.nova-pro-v1:0"
```

The Converse API, which the agent uses, is authorised by `bedrock:InvokeModel`.

## 2.2 Preview the filled-in trust policy

The repo's small helper [`scripts/fill.sh`](../../scripts/fill.sh) replaces `${ACCOUNT_ID}`, `${OIDC_PROVIDER}` and `${AWS_REGION}` with your values. If one of them is not set, it stops with an error instead of leaving a blank:

```bash
sh scripts/fill.sh iam/agent-trust-policy.json
```

Check that the output contains your account ID and your OIDC ID, and has no `${...}` left in it. This step only previews; you can skip it. (It prints your account ID, so blur it if you share your screen.)

If it stops with `$OIDC_PROVIDER is not set`, you skipped [Lab 01, step 1.5](01-create-eks-cluster.md#15-check-the-oidc-provider-and-save-it). Run that step, then come back.

## 2.3 Create the role

Copy the whole block and run it. The first command prints the new role's ARN, which contains your account ID.

```bash
aws iam create-role --role-name self-healing-agent \
  --assume-role-policy-document "$(sh scripts/fill.sh iam/agent-trust-policy.json)" \
  --query Role.Arn --output text

aws iam put-role-policy --role-name self-healing-agent \
  --policy-name bedrock-nova-pro \
  --policy-document "$(sh scripts/fill.sh iam/agent-bedrock-policy.json)"

echo "export AGENT_ROLE_ARN=arn:aws:iam::$ACCOUNT_ID:role/self-healing-agent" >> ~/self-healing-lab.env
source ~/self-healing-lab.env
```

### ✅ Check

```bash
aws iam get-role-policy --role-name self-healing-agent --policy-name bedrock-nova-pro \
  --query PolicyDocument.Statement[0].Resource --output text
```

```
arn:aws:bedrock:us-east-1::foundation-model/amazon.nova-pro-v1:0
```

```bash
aws iam get-role --role-name self-healing-agent \
  --query 'Role.AssumeRolePolicyDocument.Statement[0].Condition' --output json
```

This should show your OIDC ID, with `sts.amazonaws.com` and `system:serviceaccount:self-healing-system:self-healing-agent`.

![The role allows only Nova Pro, and only this service account can use it](images/lab02-checks.png)

## Troubleshooting

| Problem | Fix |
|---|---|
| `EntityAlreadyExists` | The role is left over from an earlier run. Delete it ([Lab 07](07-cleanup.md#72-iam-roles)), or skip `create-role` and run only `put-role-policy`. |
| `MalformedPolicyDocument` | `OIDC_PROVIDER` is empty. Run `source ~/self-healing-lab.env`, or repeat Lab 01, step 1.5. |

---

⬅️ [Lab 01](01-create-eks-cluster.md) · ➡️ **Next:** [Lab 03: Build and push the agent image](03-build-and-push-image.md)
