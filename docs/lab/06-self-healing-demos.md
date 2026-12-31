# Lab 06: Break it and watch it heal

⏱ 15–20 minutes · 💰 each Bedrock diagnosis costs under one US cent

Five failures, each showing something different: a rollback, reading logs, refusing to guess, and a dry run. This is the fun part.

```bash
source ~/self-healing-lab.env
```

This loads your saved settings into the terminal (the file was created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). Run it once in every new terminal, from the repo's main folder.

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

**Between demos:** when the agent has healed the app, there is nothing to reset. Wait 60 seconds (the agent's cooldown) before the next demo. Demo 4 leaves the app broken on purpose; it tells you how to undo it.

> Only run `rollout undo` while the app is **still broken**. If the agent already healed it, `undo` goes back to the broken revision and the agent has to fix it again. Check with `kubectl -n demo get pods` first.

Wait until terminal 2 shows `200` again, and give the agent one scan (15 seconds) to record the healthy revision.

**Reset to the original app** (do this after Demo 2, and any time things look messy). It recreates `demo-web` exactly as in Lab 04 and clears its revision history:

```bash
kubectl -n demo delete deployment demo-web
kubectl apply -f k8s/10-demo-app.yaml
kubectl -n demo rollout status deployment/demo-web
sleep 20   # let the agent record the new healthy revision
```

If you rehearse many times, the agent's circuit breaker stops it after 3 fixes in an hour. Reset it by restarting the agent: `kubectl -n self-healing-system rollout restart deploy/self-healing-agent`.

> Nova Pro writes its own wording each time, so your output will not match the examples word for word. The examples show the shape of the output.

---

## Demo 1: a bad release (wrong image tag) → rollback

**Say:** "Someone ships a release with a typo in the image tag at 2 AM."

```bash
kubectl -n demo set image deployment/demo-web nginx=nginx:9.9-does-not-exist
```

**Terminal 2:** `200` changes to `000`. The site is down, because the demo uses the `Recreate` strategy.

**Terminal 1** (real output from a test run):

![Demo 1: the agent rolls back a bad image tag](images/demo1-bad-image.png)

The reason may show as `ErrImagePull` or `ImagePullBackOff`, depending on when the agent looks.

**Terminal 2:** back to `200`. In the test run the site was down for about 8 seconds.

![Uptime ticker during Demo 1](images/demo1-uptime.png)

**Point out:** the agent rolled back the *whole* pod template to a revision it saw healthy. It did not just patch the image string.

---

## Demo 2: a release that needs more memory (OOMKilled)

**Say:** "A new release loads a 200 MB cache at startup, but its memory limit is still 128Mi."

```bash
kubectl -n demo patch deployment demo-web --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/command","value":["sh","-c","head -c 200m /dev/zero | tail; exec nginx -g \"daemon off;\""]}]'
```

The first part (`head ... | tail`) just holds 200 MB in memory for a moment, like a cache warming up. Then nginx starts as normal.

**Terminal 1:** the reason is `OOMKilled`, and the allowed actions include `INCREASE_MEMORY`.

![Demo 2: Nova chooses INCREASE_MEMORY and the code sets 256Mi](images/demo2-oom.png)

 Both answers really work here: `ROLLBACK` goes back to the release without the cache, and `INCREASE_MEMORY` doubles the limit to 256Mi, which is enough for 200 MB.

**Point out:** if Nova chooses `INCREASE_MEMORY`, the new number comes from the code (double, capped at 512Mi), never from the model. Verification then shows whether that was enough.

**Then reset the app** with the "Reset to the original app" commands at the top of this page, so the 200 MB start-up step is gone before Demo 3.

> Why not just set `--limits=memory=4Mi`? nginx only uses about 3Mi, so a low limit never causes a real OOMKill. Below about 4Mi the container cannot even start, and the error (`RunContainerError`) says nothing about memory.

---

## Demo 3: a crash that only the logs explain

**Say:** "Now the image is fine, but the config is broken. Only the logs tell you why."

```bash
kubectl -n demo patch deployment demo-web --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/command","value":["nginx","-g","daemon off; bad_directive on;"]}]'
```

**Terminal 1:**

![Demo 3: Nova reads the nginx error in the logs and rolls back](images/demo3-crash.png)

**Point out:** this is the part a plain restart policy cannot do. The model read `nginx: [emerg] unknown directive` in the logs and named the cause.

---

## Demo 4: a missing Secret → the agent refuses to guess

**Say:** "Some failures should not be fixed by a robot."

```bash
kubectl -n demo patch deployment demo-web --type=json \
  -p='[{"op":"add","path":"/spec/template/spec/containers/0/env","value":[{"name":"DB_PASSWORD","valueFrom":{"secretKeyRef":{"name":"db-credentials","key":"password"}}}]}]'
```

**Terminal 1:**

![Demo 4: only ALERT_ONLY is allowed, so the agent reports and changes nothing](images/demo4-alert.png)

Show the audit trail:

```bash
kubectl -n demo describe deployment demo-web | tail -n 8
```

![The agent's events on the Deployment](images/demo4-events.png)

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

![Demo 5: dry-run mode only suggests](images/demo5-dry-run.png)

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
kubectl -n demo get events --field-selector involvedObject.name=demo-web --sort-by=.lastTimestamp \
  | grep SelfHealing

kubectl -n self-healing-system port-forward deploy/self-healing-agent 8000:8000 >/dev/null &
until curl -s localhost:8000/healthz >/dev/null; do sleep 1; done
curl -s localhost:8000/metrics | grep incidents_total; kill %1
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
| `circuit breaker` in the logs | Three fixes in one hour. That's the guardrail working (see the picture below). Reset it with `kubectl -n self-healing-system rollout restart deploy/self-healing-agent`. |
| Nova chose an action you didn't expect | That's allowed if it's on the allowed list. Read its explanation in the decision box; verification shows whether it worked. |


What the circuit breaker looks like: Nova still diagnoses the problem, but the agent refuses to change anything and reports it instead.

![Circuit breaker blocking a fourth fix](images/circuit-breaker.png)

---

⬅️ [Lab 05](05-deploy-the-agent.md) · ➡️ **Next:** [Lab 07: Clean up everything](07-cleanup.md). **Do it today, or the cluster keeps costing money.**
