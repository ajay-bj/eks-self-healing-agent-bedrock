# Talk outline: 3 slides and a live demo

This outline is for a 25-minute session: 10 minutes of slides and 15 minutes of demo. It is aimed at DevOps engineers who know basic Kubernetes and AWS.

## Slide 1: from scripts to agents

| 2015–2018 | 2019–2022 | 2023 onwards |
|---|---|---|
| Scripts, Ansible, cron, Jenkins | Platforms, GitOps, self-service | LLM-powered agents |
| "Automate the repeatable" | "Let developers serve themselves" | "Let software diagnose and act, within limits" |

**Say:** each era builds on the last. The agent still uses the same Kubernetes API and IAM you already know. It adds a step that reads the evidence and picks a fix.

## Slide 2: the pattern

```
observe → gather context → ask the model → CHECK → act → verify → record
```

**Say:** the important word is *check*. The model suggests; code decides. Show the guardrails table from the README.

Other places this pattern fits, each with an approval step:

- Just-in-time access requests
- Explaining a failed pipeline from its logs
- Turning a cost-anomaly alert into the resources that caused it

## Slide 3: what we are building

Show the architecture diagram from the README, then name the parts:

- **IRSA:** the pod gets short-lived AWS credentials, and no keys exist.
- **Amazon Nova Pro through the Converse API:** one API for every Bedrock model.
- **A namespaced Role:** the agent can touch one namespace only.
- **Events and Prometheus metrics:** every decision leaves a record.

**Say:** this is a learning project and a pattern to build on, not a product. In production you would start in `dry-run` mode and add an approval step for anything risky.

## Live demo

Follow [Lab 06](lab/06-self-healing-demos.md). If you are short on time, run Demo 1 (rollback), Demo 3 (logs explain the crash) and Demo 4 (refuses to guess).

## Questions to prepare for

| Question | Answer |
|---|---|
| How much does Bedrock cost here? | About 1,500 tokens in and 150 out per incident, which is under one US cent with Nova Pro. Check current pricing. |
| What if the model is wrong? | It can only choose allowed actions and known-good revisions, low confidence means no action, and there is a circuit breaker. Verification tells you if the fix did not work. |
| Can someone attack it through logs? | They can try. Logs are redacted and marked as untrusted, and the guardrails apply even if the model is fooled. There is a unit test for exactly this. |
| Why not just rely on Kubernetes restarts? | Restarts cannot fix a bad image, a bad config or a wrong limit. This agent reads why it failed. |
| Will this replace SREs? | No. It handles known failure patterns and hands everything else to a human, with a diagnosis. |
| Why Bedrock? | Data stays in your AWS account and Region, it uses IAM for authentication, and you can switch models with one setting. |
