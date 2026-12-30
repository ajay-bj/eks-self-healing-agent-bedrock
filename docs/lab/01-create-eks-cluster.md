# Lab 01: Create the EKS cluster

⏱ 20 minutes (mostly waiting) · 💰 the meter starts now, about $0.16 per hour

By the end of this step you will have an EKS cluster with one node and an **IAM OIDC provider**, which is what lets a pod get AWS credentials without access keys.

```bash
source ~/self-healing-lab.env
```

This loads your saved settings into the terminal (the file was created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). Run it once in every new terminal, from the repo's main folder.

---

## 1.1 Look at the cluster config first

Open [`infra/cluster.yaml`](../../infra/cluster.yaml). It's short:

| Setting | Why |
|---|---|
| `iam.withOIDC: true` | Creates the IAM OIDC provider for IRSA. The agent's pod uses it to get short-lived AWS credentials (Lab 02). |
| `vpc.nat.gateway: Disable` | No NAT gateway, which saves about $0.045 per hour. The node sits in a public subnet and reaches ECR and Bedrock directly. |
| One `t3.medium` node | Enough for the demo app and the agent |
| No version pinned | eksctl uses its current default version. Old versions in extended support cost $0.60 per hour instead of $0.10. |
| `autoModeConfig.enabled: false` | Keeps a classic managed node group. Newer eksctl releases plan to turn on EKS Auto Mode by default, which would change how nodes and add-ons are created. |

## 1.2 Create it

```bash
eksctl create cluster -f infra/cluster.yaml
```

This takes about 15–20 minutes. eksctl creates two CloudFormation stacks, one for the cluster and VPC and one for the node group. It also updates your `~/.kube/config`.

### ✅ Expected output (last lines)

```
✔  EKS cluster "self-healing-demo" in "us-east-1" region is ready
```

![The end of eksctl output](images/lab01-create.png)

## 1.3 Check the node

```bash
kubectl get nodes
```

```
NAME                             STATUS   ROLES    AGE   VERSION
ip-192-168-xx-xx.ec2.internal    Ready    <none>   3m    v1.3x.x
```

`STATUS` must be `Ready`. If it says `NotReady`, wait one or two minutes and check again.

## 1.4 Check the system pods

```bash
kubectl get pods -n kube-system
```

You should see `aws-node`, `coredns`, `kube-proxy` and `metrics-server` pods, all `Running`.

![The node and the system pods](images/lab01-nodes.png)

## 1.5 Check the OIDC provider, and save it

> ⚠️ **Don't skip this step.** It saves `OIDC_PROVIDER` into your settings file, and Lab 02 stops with an error without it.

```bash
export OIDC_PROVIDER=$(aws eks describe-cluster --name $CLUSTER --region $AWS_REGION \
  --query "cluster.identity.oidc.issuer" --output text | sed 's|https://||')
echo "export OIDC_PROVIDER=$OIDC_PROVIDER" >> ~/self-healing-lab.env
echo $OIDC_PROVIDER
```

```
oidc.eks.us-east-1.amazonaws.com/id/ABCDEF0123456789ABCDEF0123456789
```

Confirm that IAM knows about it:

```bash
aws iam list-open-id-connect-providers | grep "${OIDC_PROVIDER##*/}"
```

This should print one line containing the same ID. The line also contains your 12-digit account ID, so blur it if you share your screen. If it prints nothing, run:

```bash
eksctl utils associate-iam-oidc-provider --cluster $CLUSTER --region $AWS_REGION --approve
```

![The OIDC provider exists in IAM](images/lab01-oidc.png)

## Troubleshooting

| Problem | Fix |
|---|---|
| `error: You must be logged in to the server` | `aws eks update-kubeconfig --name $CLUSTER --region $AWS_REGION` |
| Creation fails with a capacity error for `t3.medium` | Wait a few minutes and run it again. Or change `instanceType` to `t3a.medium` and run it again. |
| It stops halfway | Open **CloudFormation** in the console, read the failed stack's **Events** tab, fix the cause, then run `eksctl delete cluster -f infra/cluster.yaml` before you try again |

---

⬅️ [Lab 00](00-prerequisites.md) · ➡️ **Next:** [Lab 02: IAM role for the agent (IRSA)](02-iam-for-the-agent.md)
