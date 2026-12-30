# Lab 03: Build and push the agent image

⏱ 10 minutes · 💰 a few cents per month for ECR storage

By the end of this step the agent's container image will be in **Amazon ECR**. There are two ways to get it there. Choose one:

| | Option A: GitHub Actions + OIDC | Option B: build it yourself |
|---|---|---|
| You need | A fork of this repo and the GitHub CLI | Docker Desktop, or Docker on Linux |
| You learn | Keyless CI/CD from GitHub to AWS | The basic ECR workflow |
| Access keys | None | None (it uses your CLI sign-in) |

```bash
source ~/self-healing-lab.env
```

This loads your saved settings into the terminal (the file was created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). Run it once in every new terminal, from the repo's main folder.

---

## 3.1 Create the ECR repository (both options)

```bash
aws ecr create-repository --repository-name self-healing-agent \
  --image-scanning-configuration scanOnPush=true --region $AWS_REGION \
  --query repository.repositoryUri --output text

echo "export AGENT_IMAGE=$ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com/self-healing-agent:latest" >> ~/self-healing-lab.env
source ~/self-healing-lab.env
```

```
<ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/self-healing-agent
```

---

## Option A: GitHub Actions with OIDC (no stored secrets)

GitHub proves to AWS which repo and branch a workflow runs from. AWS then gives it a short-lived role for that run only.

### A1. Create GitHub's OIDC provider in your account

Do this once per AWS account. If it already exists, the command reports `EntityAlreadyExists`, which is fine.

```bash
aws iam create-open-id-connect-provider \
  --url https://token.actions.githubusercontent.com \
  --client-id-list sts.amazonaws.com
```

### A2. Find the exact identity GitHub will send

GitHub's token contains a `sub` claim saying which repo and branch the workflow runs from. Newer repos use **immutable IDs** in it, for example `repo:octo@1234/eks-self-healing-agent-bedrock@5678:ref:refs/heads/master`, so the older `repo:octo/eks-self-healing-agent-bedrock:...` format that many tutorials show **will not match**. Ask GitHub for your repo's exact prefix:

```bash
gh auth login     # only the first time
prefix=$(gh api repos/$GITHUB_REPO/actions/oidc/customization/sub --jq '.sub_claim_prefix // empty')
[ -n "$prefix" ] || prefix="repo:$GITHUB_REPO"
echo "export GITHUB_OIDC_SUB=$prefix:ref:refs/heads/$GITHUB_BRANCH" >> ~/self-healing-lab.env
source ~/self-healing-lab.env
echo $GITHUB_OIDC_SUB
```

```
repo:<you>@<user-id>/eks-self-healing-agent-bedrock@<repo-id>:ref:refs/heads/master
```

### A3. Create the CI role

Open [`iam/github-oidc-trust-policy.json`](../../iam/github-oidc-trust-policy.json). Only the `master` branch of **your** repo may use this role. The permission policy, [`iam/github-ecr-push-policy.json`](../../iam/github-ecr-push-policy.json), can push to one ECR repository only.

```bash
sh scripts/fill.sh iam/github-oidc-trust-policy.json | grep sub   # must match the GITHUB_OIDC_SUB above

aws iam create-role --role-name github-actions-ecr-push \
  --assume-role-policy-document "$(sh scripts/fill.sh iam/github-oidc-trust-policy.json)" \
  --query Role.Arn --output text

aws iam put-role-policy --role-name github-actions-ecr-push \
  --policy-name ecr-push \
  --policy-document "$(sh scripts/fill.sh iam/github-ecr-push-policy.json)"
```

### A4. Tell your repo which role to use

The role ARN is not a secret, so store it as a repository **variable**:

```bash
gh variable set AWS_ROLE_ARN -R $GITHUB_REPO --body "arn:aws:iam::$ACCOUNT_ID:role/github-actions-ecr-push"
```

You can also do this in the browser: **Settings → Secrets and variables → Actions → Variables → New repository variable**.

### A5. Run the pipeline

```bash
gh workflow run ci.yml -R $GITHUB_REPO --ref master
sleep 10
gh run watch -R $GITHUB_REPO --exit-status \
  $(gh run list -R $GITHUB_REPO --workflow ci.yml --limit 1 --json databaseId --jq '.[0].databaseId')
```

### ✅ Expected output

```
✓ test             (22 unit tests)
✓ build-and-push   Pushed <ACCOUNT_ID>.dkr.ecr.us-east-1.amazonaws.com/self-healing-agent:<sha>
```

If `build-and-push` is **skipped**, the `AWS_ROLE_ARN` variable is missing (step A4).

![A successful pipeline run](images/lab03-ci.png)

---

## Option B: build and push with Docker

```bash
aws ecr get-login-password --region $AWS_REGION \
  | docker login --username AWS --password-stdin $ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com

docker build --platform linux/amd64 -t $AGENT_IMAGE .
docker push $AGENT_IMAGE
```

`--platform linux/amd64` matters on Apple Silicon Macs, because the cluster's node is x86.

---

## 3.2 ✅ Check that the image is in ECR (both options)

```bash
aws ecr describe-images --repository-name self-healing-agent --region $AWS_REGION \
  --query 'imageDetails[].imageTags' --output text
```

You should see `latest`, plus a commit SHA if you used Option A.

![The image in ECR, tagged with the commit and latest](images/lab03-ecr.png)

## Troubleshooting

| Problem | Fix |
|---|---|
| `Not authorized to perform sts:AssumeRoleWithWebIdentity` in Actions | The trust policy's `sub` doesn't match what GitHub sends. Redo step A2, then update the role: `aws iam update-assume-role-policy --role-name github-actions-ecr-push --policy-document "$(sh scripts/fill.sh iam/github-oidc-trust-policy.json)"` and run the pipeline again. |
| `no basic auth credentials` on `docker push` | Run the `docker login` line again. Its token expires after 12 hours. |

---

⬅️ [Lab 02](02-iam-for-the-agent.md) · ➡️ **Next:** [Lab 04: Deploy the demo app](04-deploy-demo-app.md)
