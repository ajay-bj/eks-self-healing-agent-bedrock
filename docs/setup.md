# Setup guide

You will build:

- an EKS cluster
- an IAM role for the agent (IRSA)
- an IAM role for GitHub Actions (OIDC)
- an ECR repository
- the demo app and the agent

It takes about 30 minutes, most of it waiting for the cluster. **Nothing in this guide creates an AWS access key.**

All commands are bash. Use **AWS CloudShell**, Linux, macOS, WSL or Git Bash.

## Prerequisites

- AWS CLI v2, signed in to an account where you can create EKS clusters and IAM roles
- [eksctl](https://eksctl.io/installation/) and [kubectl](https://kubernetes.io/docs/tasks/tools/)
- `envsubst`, from the `gettext` package (already installed in CloudShell and most Linux distributions)
- Amazon Nova Pro available in `us-east-1`: open the Amazon Bedrock console, then **Model catalog → Amazon Nova Pro**, and check that you can use it
- A fork or copy of this repository on GitHub

## 1. Set variables

```bash
export AWS_REGION=us-east-1
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export CLUSTER=self-healing-demo
export GITHUB_REPO=<your-github-user>/eks-self-healing-agent-bedrock
export GITHUB_BRANCH=master
```

Keep this shell open. Every later step uses these variables.

## 2. Create the cluster

```bash
eksctl create cluster -f infra/cluster.yaml
```

This takes about 15-20 minutes. It creates:

- one t3.medium node
- an IAM OIDC provider for IRSA
- no NAT gateway, to keep the demo cheap

Check the result:

```bash
kubectl get nodes
export OIDC_PROVIDER=$(aws eks describe-cluster --name $CLUSTER --region $AWS_REGION \
  --query "cluster.identity.oidc.issuer" --output text | sed 's|https://||')
echo $OIDC_PROVIDER
```

## 3. Create the ECR repository

```bash
aws ecr create-repository --repository-name self-healing-agent \
  --image-scanning-configuration scanOnPush=true --region $AWS_REGION
export AGENT_IMAGE=$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/self-healing-agent:latest
```

## 4. Create the agent's IAM role (IRSA)

The trust policy lets one service account, `self-healing-system/self-healing-agent` in this cluster, assume the role. The permission policy allows invoking Amazon Nova Pro and nothing else.

```bash
aws iam create-role --role-name self-healing-agent \
  --assume-role-policy-document "$(envsubst < iam/agent-trust-policy.json)"

aws iam put-role-policy --role-name self-healing-agent \
  --policy-name bedrock-nova-pro \
  --policy-document "$(envsubst < iam/agent-bedrock-policy.json)"

export AGENT_ROLE_ARN=arn:aws:iam::$ACCOUNT_ID:role/self-healing-agent
```

> If you change `BEDROCK_MODEL_ID` to a cross-Region inference profile, such as `us.amazon.nova-pro-v1:0`, add the inference profile ARN and the foundation model ARN in each Region it routes to.

## 5. Let GitHub Actions push images without keys (OIDC)

Create the GitHub OIDC provider. Do this once per AWS account, and skip it if the provider already exists:

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

Create a role that only workflows running on your repository's `master` branch can assume. Its policy allows pushing to one ECR repository:

```bash
aws iam create-role --role-name github-actions-ecr-push \
  --assume-role-policy-document "$(envsubst < iam/github-oidc-trust-policy.json)"

aws iam put-role-policy --role-name github-actions-ecr-push \
  --policy-name ecr-push \
  --policy-document "$(envsubst < iam/github-ecr-push-policy.json)"

echo arn:aws:iam::$ACCOUNT_ID:role/github-actions-ecr-push
```

In GitHub, open your repository's **Settings → Secrets and variables → Actions → Variables**. Add a variable named `AWS_ROLE_ARN` with the ARN printed above. It is a variable, not a secret, because it is not sensitive.

Push to `master`. The workflow runs the unit tests, builds the image and pushes it to ECR. Wait for it to finish before you start step 6.

## 6. Deploy

```bash
kubectl apply -f k8s/00-namespaces.yaml -f k8s/10-demo-app.yaml
envsubst '${AGENT_ROLE_ARN}' < k8s/20-agent-rbac.yaml | kubectl apply -f -
envsubst '${AGENT_IMAGE}'    < k8s/30-agent.yaml      | kubectl apply -f -

kubectl -n self-healing-system rollout status deploy/self-healing-agent
kubectl -n self-healing-system logs -f deploy/self-healing-agent
```

You should see the startup banner with `Mode : AUTO`. Within one scan, you should also see `Recorded known-good revision of demo-web`.

## 7. Open the demo app

```bash
kubectl -n demo port-forward svc/demo-web 8080:80
```

Then open <http://localhost:8080>. Nothing is exposed to the internet. Port-forward attaches to one pod, so run it again after each heal.

For a live uptime ticker that keeps working while pods change, run this in its own terminal:

```bash
kubectl -n demo run uptime --rm -it --restart=Never --image=curlimages/curl -- \
  sh -c 'while true; do echo "$(date +%T) $(curl -s -m 2 -o /dev/null -w %{http_code} http://demo-web)"; sleep 1; done'
```

Now run the demos in [demo-script.md](demo-script.md).

## Cleanup

```bash
eksctl delete cluster -f infra/cluster.yaml

aws iam delete-role-policy --role-name self-healing-agent --policy-name bedrock-nova-pro
aws iam delete-role --role-name self-healing-agent

aws iam delete-role-policy --role-name github-actions-ecr-push --policy-name ecr-push
aws iam delete-role --role-name github-actions-ecr-push

aws ecr delete-repository --repository-name self-healing-agent --force --region $AWS_REGION
```

The GitHub OIDC provider costs nothing. Keep it if you will use it again, or delete it in IAM → Identity providers.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `Bedrock call failed: AccessDeniedException` | Check that the ServiceAccount annotation has the right role ARN, that `OIDC_PROVIDER` matched the cluster when you created the trust policy, and that Nova Pro is available in your account |
| Agent pod in `ImagePullBackOff` | The GitHub Actions run has not pushed `:latest` yet, or `AGENT_IMAGE` is wrong |
| Agent logs `Known-good : none` | The agent only trusts revisions it saw fully rolled out. Run `kubectl -n demo rollout undo deployment/demo-web`, wait one scan, then break it again |
| Nothing happens after you break the app | Check the Deployment still has `self-healing/enabled=true`. The agent also waits `COOLDOWN_SECONDS` after each incident |
| `circuit breaker` in the logs | Three fixes in one hour. Run `kubectl -n self-healing-system rollout restart deploy/self-healing-agent` to reset it while you rehearse |
| GitHub Actions: `Not authorized to perform sts:AssumeRoleWithWebIdentity` | `GITHUB_REPO` or `GITHUB_BRANCH` in the trust policy does not match your repository |
