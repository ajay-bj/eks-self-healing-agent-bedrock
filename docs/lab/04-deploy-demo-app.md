# Lab 04: Deploy the demo app

⏱ 5 minutes · 💰 free

By the end of this step a small nginx website will be running in the `demo` namespace. That's the app the agent will watch and heal.

```bash
source ~/self-healing-lab.env
```

This loads your saved settings into the terminal (the file was created in [Lab 00, step 0.6](00-prerequisites.md#06-save-your-variables)). Run it once in every new terminal, from the repo's main folder.

---

## 4.1 Create the two namespaces

| Namespace | What runs there |
|---|---|
| `demo` | The website. The agent can act **only** here. |
| `self-healing-system` | The agent itself. It has no rights here, so it can never "fix" itself. |

```bash
kubectl apply -f k8s/00-namespaces.yaml
```

```
namespace/demo created
namespace/self-healing-system created
```

## 4.2 Deploy the app

Open [`k8s/10-demo-app.yaml`](../../k8s/10-demo-app.yaml) and notice two things:

- The label `self-healing/enabled: "true"` **opts this Deployment in**. The agent ignores anything without it.
- `strategy: Recreate` stops the old pod before it starts the new one, so a bad change really takes the site down. That makes the demo honest. With the default `RollingUpdate`, the old pod keeps serving and the rollout just hangs. The agent handles both cases.

```bash
kubectl apply -f k8s/10-demo-app.yaml
kubectl -n demo rollout status deployment/demo-web
```

### ✅ Expected output

```
deployment "demo-web" successfully rolled out
```

```bash
kubectl -n demo get deploy,pods,svc
```

```
NAME                       READY   UP-TO-DATE   AVAILABLE
deployment.apps/demo-web   1/1     1            1

NAME                            READY   STATUS    RESTARTS
pod/demo-web-xxxxxxxxxx-xxxxx   1/1     Running   0

NAME               TYPE        CLUSTER-IP     PORT(S)
service/demo-web   ClusterIP   10.100.x.x     80/TCP
```

The Service is `ClusterIP`, so **nothing is exposed to the internet**. No security group needs opening.

![The demo app is running](images/lab04-deploy.png)

## 4.3 Open it in your browser

```bash
kubectl -n demo port-forward svc/demo-web 8080:80
```

Open <http://localhost:8080>. You should see **"Demo web: ● Service healthy"**. Press `Ctrl+C` to stop.

> Port-forward attaches to one pod. When a pod is replaced during the demos, start it again.

![The demo page at http://localhost:8080](images/lab04-browser.png)

## 4.4 Start the uptime ticker (keep it open)

The ticker shows `200` when the site is up and `000` when it's down, once per second, and it keeps working while pods change. Run it in **its own terminal**, and keep it open for Labs 05 and 06:

```bash
kubectl -n demo run uptime --rm -it --restart=Never --image=curlimages/curl -- \
  sh -c 'while true; do echo "$(date +%T) $(curl -s -m 2 -o /dev/null -w %{http_code} http://demo-web)"; sleep 1; done'
```

```
10:42:01 200
10:42:02 200
```

> In Git Bash on Windows, if you see `Unable to use a TTY`, put `winpty` in front of the command.

---

⬅️ [Lab 03](03-build-and-push-image.md) · ➡️ **Next:** [Lab 05: Deploy the agent and check it](05-deploy-the-agent.md)
