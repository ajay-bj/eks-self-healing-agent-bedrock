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
brew install awscli kubectl eksctl gh
```

**Linux (Ubuntu/Debian):** install the [AWS CLI](https://docs.aws.amazon.com/cli/latest/userguide/getting-started-install.html), [kubectl](https://kubernetes.io/docs/tasks/tools/install-kubectl-linux/) and [eksctl](https://eksctl.io/installation/) from their official pages, then run:

```bash
sudo apt-get install -y git
```

### ✅ Check

```bash
aws --version && kubectl version --client && eksctl version
```

Expected output (your version numbers will differ):

```
aws-cli/2.x.x Python/3.x ...
Client Version: v1.3x.x
0.2xx.x
```

If a command is not found in Git Bash right after installing, close Git Bash and open it again, so it picks up the new PATH.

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

![What the checks look like (AWS CLI version, who you are signed in as, and Nova Pro answering OK)](images/lab00-checks.png)

## 0.5 Get the code

Choose how you'll build the agent's image in [Lab 03](03-build-and-push-image.md):

- **Option A, GitHub Actions:** fork this repository on GitHub, then clone **your fork**.
- **Option B, build it yourself with Docker:** clone this repository directly.

```bash
git clone https://github.com/<your-github-user>/eks-self-healing-agent-bedrock.git
cd eks-self-healing-agent-bedrock
```

## 0.6 Save your variables

**What this is, in plain words.** The labs use the same few values again and again: your AWS region, the cluster's name, your AWS account number and your GitHub repository. Instead of typing them into every command, you write them once into a small text file in your home folder, `~/self-healing-lab.env` (`~` means your home folder). After that, commands can say `$CLUSTER` or `$AWS_REGION`, and the terminal fills in the value.

- `cat > ~/self-healing-lab.env <<EOF` … `EOF` **creates** the file and writes the lines in between into it.
- Each `export NAME=value` line is one setting. `$(aws sts get-caller-identity ...)` asks AWS for your account number and puts it in.
- `source ~/self-healing-lab.env` **loads** the file into the terminal you are using.

A terminal forgets these values when you close it. That's why **every lab starts with `source ~/self-healing-lab.env`**: run it once in each new terminal window or tab. You create the file **only once, here**. Some later steps add a line to it (`>>` adds to the end of a file), and [Lab 07](07-cleanup.md) deletes it.

> ⚠️ **Replace `<your-github-user>` with your GitHub user name _before_ you press Enter.** If you leave it in, `source` fails with `bash: your-github-user: No such file or directory`. To fix that, run the block again with your name in it.

Run this once:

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

`GITHUB_REPO` is only used for Option A in Lab 03, but the line must still be valid.

> **Run every lab command from the repo's main folder** (`eks-self-healing-agent-bedrock`), not from a sub-folder such as `infra/`. Paths like `infra/cluster.yaml` are relative to the main folder. Run `pwd` if you're not sure where you are.

### ✅ Check

```bash
echo "$ACCOUNT_ID $AWS_REGION $CLUSTER"
```

This should print a 12-digit account ID, `us-east-1` and `self-healing-demo`.

> **Opened a new terminal?** Run `source ~/self-healing-lab.env` first. Later labs add more lines to this file.

---

➡️ **Next:** [Lab 01: Create the EKS cluster](01-create-eks-cluster.md)
