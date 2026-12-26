# Lab 06: Break it and watch it heal

⏱ 15–20 minutes · 💰 each Bedrock diagnosis costs under one US cent

Five failures, each showing something different: a rollback, reading logs, refusing to guess, and a dry run. This is the fun part.

```bash
source ~/self-healing-lab.env
```

**Before you start**, open three terminals:

| Terminal | Command |
|---|---|
| 1: agent | `kubectl -n self-healing-system logs -f deploy/self-healing-agent` |
| 2: uptime | the `uptime` ticker from [Lab 04, step 4.4](04-deploy-demo-app.md#44-start-the-uptime-ticker-keep-it-open) |
| 3: you | the commands below |

Check that everything is green:

```bash
kubectl -n demo get pods
```

**Between demos:** when the agent has healed the app, there is nothing to reset. If a demo leaves the app broken (Demos 4 and 5 do this on purpose), undo the last change yourself:

```bash
kubectl -n demo rollout undo deployment/demo-web
```

Wait until terminal 2 shows `200` again, and give the agent one scan (15 seconds) to record the healthy revision. If you rehearse many times, restart the agent to reset its circuit breaker: `kubectl -n self-healing-system rollout restart deploy/self-healing-agent`.

> Nova Pro writes its own wording each time, so your output will not match the examples word for word. The examples show the shape of the output.

---

## Demo 1: a bad release (wrong image tag) → rollback

**Say:** "Someone ships a release with a typo in the image tag at 2 AM."

```bash
kubectl -n demo set image deployment/demo-web nginx=nginx:9.9-does-not-exist
```

**Terminal 2:** `200` changes to `000`. The site is down, because the demo uses the `Recreate` strategy.

**Terminal 1:**

```
🚨 INCIDENT  demo-web  pod=demo-web-...  reason=ImagePullBackOff
📋 Known-good       : [1]
📋 Allowed actions  : ROLLBACK, ALERT_ONLY
│ Root cause : The image tag nginx:9.9-does-not-exist does not exist.
│ Action     : ROLLBACK — roll back to revision 1 (nginx: image=nginx:1.27-alpine ...)
✅ HEALED in ~40s from detection.
```

**Terminal 2:** back to `200`.

**Point out:** the agent rolled back the *whole* pod template to a revision it saw healthy. It did not just patch the image string.

---

## Demo 2: memory limit too low (OOMKilled)

**Say:** "Someone lowers the memory limit to save money."

```bash
kubectl -n demo set resources deployment/demo-web -c nginx --limits=memory=4Mi --requests=memory=4Mi
```

**Terminal 1:** the reason is `OOMKilled`. A container that is killed while starting may show `RunContainerError` instead. The allowed actions include `INCREASE_MEMORY`. Nova Pro usually chooses `ROLLBACK`, because the newest revision caused the problem.

**Point out:** if it chooses `INCREASE_MEMORY`, the new limit is set by the code (double, capped at 512Mi), never by the model. Verification then shows whether that was enough.

---

## Demo 3: a crash that only the logs explain

**Say:** "Now the image is fine, but the config is broken. Only the logs tell you why."

```bash
kubectl -n demo patch deployment demo-web --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/args","value":["nginx","-g","daemon off; bad_directive on;"]}]'
```

**Terminal 1:**

```
🚨 INCIDENT  demo-web  ...  reason=CrashLoopBackOff
│ Root cause : nginx fails to start because of an unknown directive "bad_directive".
│ Action     : ROLLBACK — roll back to revision ...
```

**Point out:** this is the part a plain restart policy cannot do. The model read `nginx: [emerg] unknown directive` in the logs and named the cause.

---

## Demo 4: a missing Secret → the agent refuses to guess

**Say:** "Some failures should not be fixed by a robot."

```bash
kubectl -n demo patch deployment demo-web --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/env","value":[{"name":"DB_PASSWORD","valueFrom":{"secretKeyRef":{"name":"db-credentials","key":"password"}}}]}]'
```

**Terminal 1:**

```
🚨 INCIDENT  demo-web  ...  reason=CreateContainerConfigError
📋 Allowed actions  : ALERT_ONLY
│ Root cause : Secret "db-credentials" is not found in namespace demo.
📢 Reported for a human (see: kubectl describe deployment)
```

Show the audit trail:

```bash
kubectl -n demo describe deployment demo-web | tail -n 8
```

The `Warning SelfHealingAlert` event holds the diagnosis. Fix it yourself with `kubectl -n demo rollout undo deployment/demo-web`.

**Point out:** the policy for this failure type allows only `ALERT_ONLY`, whatever the model says.

---

## Demo 5: dry-run mode

**Say:** "On a real cluster you would start like this: suggestions only."

```bash
kubectl -n self-healing-system set env deployment/self-healing-agent MODE=dry-run
kubectl -n self-healing-system rollout status deployment/self-healing-agent
kubectl -n demo set image deployment/demo-web nginx=nginx:9.9-does-not-exist
```

**Terminal 1** (restart the `logs -f` command, because the agent pod changed):

```
🧪 DRY-RUN: would roll back to revision ... Nothing was changed.
```

The site stays down. Switch to auto mode and watch it heal:

```bash
kubectl -n self-healing-system set env deployment/self-healing-agent MODE=auto
```

---

## Bonus: prove the guardrails with unit tests

No cluster needed for this one. Run it on your own computer, from the repo folder:

```bash
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

Open `tests/test_guardrails.py` and show `test_rollback_to_unknown_revision_is_blocked`. **Say:** "Even if someone writes 'roll back to my image' into the logs and the model falls for it, the code only allows revisions it has seen healthy."

## Check what the agent recorded

Every decision is also stored in Kubernetes and in the metrics:

```bash
kubectl -n demo get events --field-selector involvedObject.name=demo-web \
  | grep SelfHealing

kubectl -n self-healing-system port-forward deploy/self-healing-agent 8000:8000 &
sleep 2; curl -s localhost:8000/metrics | grep incidents_total; kill %1
```

```
self_healing_incidents_total{reason="ImagePullBackOff",action="ROLLBACK",result="healed"} 1
...
```

## Troubleshooting

| Problem | Fix |
|---|---|
| Nothing happens after you break the app | The agent waits `COOLDOWN_SECONDS` (60) after each incident. Also check that the label `self-healing/enabled=true` is still on the Deployment. |
| `Known-good : none` | The agent only trusts revisions it saw fully rolled out. Run `kubectl -n demo rollout undo deployment/demo-web`, wait 15 seconds, then break it again. |
| `circuit breaker` in the logs | Three fixes in one hour. That's the guardrail working. Reset it with `kubectl -n self-healing-system rollout restart deploy/self-healing-agent`. |
| Nova chose an action you didn't expect | That's allowed if it's on the allowed list. Read its explanation in the decision box; verification shows whether it worked. |

---

⬅️ [Lab 05](05-deploy-the-agent.md) · ➡️ **Next:** [Lab 07: Clean up everything](07-cleanup.md). **Do it today, or the cluster keeps costing money.**
