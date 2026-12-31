# Lab 07: Clean up everything

⏱ 15 minutes (mostly waiting) · 💰 stops all charges

**Don't skip this.** A forgotten cluster costs over $100 a month. You'll delete everything in reverse order, then **check** that each piece is gone.

```bash
source ~/self-healing-lab.env
```

This loads your saved settings into the terminal (the file was created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). Run it once in every new terminal, from the repo's main folder.

---

## 7.1 Delete the cluster

This removes:

- the node
- the VPC
- both CloudFormation stacks
- the cluster's OIDC provider
- everything inside Kubernetes (the agent, the app, the namespaces)

```bash
eksctl delete cluster -f infra/cluster.yaml --wait
```

```
✔  all cluster resources were deleted
```

## 7.2 IAM roles

```bash
aws iam delete-role-policy --role-name self-healing-agent --policy-name bedrock-nova-pro
aws iam delete-role --role-name self-healing-agent
```

Only if you used Option A in Lab 03:

```bash
aws iam delete-role-policy --role-name github-actions-ecr-push --policy-name ecr-push
aws iam delete-role --role-name github-actions-ecr-push
gh variable delete AWS_ROLE_ARN -R $GITHUB_REPO
```

Deleting the repo variable matters: without it, the pipeline skips the `build-and-push` job. If you leave it, every later push fails, because the role it points to is gone.

The GitHub OIDC provider is free. Keep it for next time, or delete it:

```bash
aws iam delete-open-id-connect-provider \
  --open-id-connect-provider-arn arn:aws:iam::$ACCOUNT_ID:oidc-provider/token.actions.githubusercontent.com
```

## 7.3 ECR repository

```bash
aws ecr delete-repository --repository-name self-healing-agent --force --region $AWS_REGION
```

---

## 7.4 ✅ Check that everything is gone

Run each command. The expected result is in the comment.

```bash
eksctl get cluster --region $AWS_REGION
# No clusters found

aws cloudformation list-stacks --region $AWS_REGION \
  --stack-status-filter CREATE_COMPLETE UPDATE_COMPLETE DELETE_FAILED \
  --query "StackSummaries[?contains(StackName, 'self-healing-demo')].StackName"
# []

aws ec2 describe-instances --region $AWS_REGION \
  --filters Name=tag:eks:cluster-name,Values=self-healing-demo Name=instance-state-name,Values=pending,running,stopping,stopped \
  --query 'Reservations[].Instances[].InstanceId'
# []

aws ec2 describe-volumes --region $AWS_REGION \
  --filters Name=tag:eks:cluster-name,Values=self-healing-demo \
  --query 'Volumes[].VolumeId'
# []

aws iam get-role --role-name self-healing-agent 2>&1 | grep -o NoSuchEntity
# NoSuchEntity

aws ecr describe-repositories --repository-names self-healing-agent --region $AWS_REGION 2>&1 | grep -o RepositoryNotFoundException
# RepositoryNotFoundException

gh variable list -R $GITHUB_REPO
# (no AWS_ROLE_ARN line)
```

![Every check comes back empty](images/lab07-checks.png)

Finally, remove your local variables file:

```bash
rm ~/self-healing-lab.env
```

## 7.5 Check the bill the next day

Open **Billing and Cost Management → Bills** (or **Cost Explorer**) the next day. Charges for EKS and EC2 should stop at the time you deleted the cluster. To get an email before a forgotten resource gets expensive, set up an **AWS Budget** with a small monthly limit, for example $5.

## Troubleshooting

| Problem | Fix |
|---|---|
| `eksctl delete` fails, or a stack shows `DELETE_FAILED` | Open **CloudFormation**, select the stack, read **Events**, then **Delete** it again. A leftover network interface or security group is the usual cause. Delete it in the EC2 console, then retry. |
| `DeleteConflict` on `delete-role` | An inline policy is still attached. Run the `delete-role-policy` line first. |

---

🎉 **You're done.** You built an AI agent on EKS that diagnoses failures with Amazon Nova Pro, fixes them within guardrails, and uses no access keys anywhere. Then you cleaned up after yourself.

If this helped, star the repo, and tell me in the [YouTube comments](https://www.youtube.com/watch?v=LtbCaQ0xAaQ) which failure the agent should learn next.

⬅️ [Lab 06](06-self-healing-demos.md) · 🏠 [Back to the README](../../README.md)
