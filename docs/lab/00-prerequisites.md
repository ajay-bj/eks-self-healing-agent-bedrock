# Lab 00: Prerequisites

⏱ 15 minutes · 💰 free

By the end of this step you will have every tool installed, the AWS CLI signed in, Amazon Nova Pro answering, and a variables file that every later step uses.

---

## 0.1 Pick a terminal

Every command in this lab is **bash**.

| Your computer | Use |
|---|---|
| Windows | **Git Bash** (installed with [Git for Windows](https://git-scm.com/download/win)). WSL also works. |
| macOS | Terminal |
| Linux | Your normal terminal |

> Avoid AWS CloudShell for this lab. It closes idle sessions after about 20 minutes, and creating the cluster takes about that long.

## 0.2 Install the tools

You need these tools:

- `git`
- AWS CLI v2
- `kubectl`
- `eksctl`
- `envsubst`, which fills your account details into the policy and manifest templates
- GitHub CLI, only if you use the GitHub Actions option in Lab 03
- Docker, only if you build the image yourself in Lab 03

**Windows.** Run these in PowerShell, then close and reopen Git Bash:

```powershell
winget install -e --id Git.Git
winget install -e --id Amazon.AWSCLI
winget install -e --id Kubernetes.kubectl
winget install -e --id eksctl.eksctl
winget install -e --id GitHub.cli
```

**macOS** (with [Homebrew](https://brew.sh)):

```bash
brew install awscli kubectl eksctl gettext gh
```

**Linux (Ubuntu/Debian):** install the [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) and [eksctl](https://eksctl.io/installation/) from their official pages, then run:

```bash
sudo apt-get install -y gettext-base git
```

### ✅ Check

```bash
aws --version && kubectl version --client && eksctl version && envsubst --version | head -1
```

Expected output (your version numbers will differ):

```
aws-cli/2.x.x Python/3.x ...
Client Version: v1.3x.x
0.2xx.x
envsubst (GNU gettext-runtime) ...
```

If `envsubst` is missing in Git Bash, use WSL. On macOS, run `brew link --force gettext`.

## 0.3 Sign in the AWS CLI

Use an IAM Identity Center (SSO) user, or an IAM user with admin rights **in a learning account**:

```bash
aws configure sso     # recommended, or: aws configure
```

### ✅ Check

```bash
aws sts get-caller-identity
```

You should see your account ID and your user or role ARN.

## 0.4 Check that Amazon Nova Pro answers

The agent's whole job depends on this call, so test it now. It costs a fraction of a cent.

```bash
aws bedrock-runtime converse --region us-east-1 \
  --model-id amazon.nova-pro-v1:0 \
  --messages '[{"role":"user","content":[{"text":"Reply with the single word OK"}]}]' \
  --query 'output.message.content[0].text' --output text
```

### ✅ Expected output

```
OK
```

If you get `AccessDeniedException` or a message about model access, open the **Amazon Bedrock console** in `us-east-1`. Go to **Model catalog → Amazon Nova Pro**, make sure you can use it, and try again.

## 0.5 Get the code

Choose how you'll build the agent's image in [Lab 03](03-build-and-push-image.md):

- **Option A, GitHub Actions:** fork this repository on GitHub, then clone **your fork**.
- **Option B, build it yourself with Docker:** clone this repository directly.

```bash
git clone https://github.com/<your-github-user>/eks-self-healing-agent-bedrock.git
cd eks-self-healing-agent-bedrock
```

## 0.6 Save your variables

Every step uses the same values. Save them in a file, so a new terminal can load them with one command:

```bash
cat > ~/self-healing-lab.env <<EOF
export AWS_REGION=us-east-1
export CLUSTER=self-healing-demo
export ACCOUNT_ID=$(aws sts get-caller-identity --query Account --output text)
export GITHUB_REPO=<your-github-user>/eks-self-healing-agent-bedrock
export GITHUB_BRANCH=master
EOF
source ~/self-healing-lab.env
```

Replace `<your-github-user>` before you run it. You only need it for Option A in Lab 03.

### ✅ Check

```bash
echo "$ACCOUNT_ID $AWS_REGION $CLUSTER"
```

This should print a 12-digit account ID, `us-east-1` and `self-healing-demo`.

> **Opened a new terminal?** Run `source ~/self-healing-lab.env` first. Later labs add more lines to this file.

---

➡️ **Next:** [Lab 01: Create the EKS cluster](01-create-eks-cluster.md)
