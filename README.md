# k8s-helm-platform

A Kubernetes deployment and platform-engineering repository packaging a non-root Python Flask microservice into a parameterized Helm chart with Horizontal Pod Autoscaling (HPA), NetworkPolicy isolation, Metrics Server monitoring, and automated GitHub Actions CI validation on an ephemeral `kind` cluster.

## Status

| Area | State |
| :--- | :--- |
| Helm chart (`charts/flask-api`) | Implemented. Linted with `helm lint` and templated in CI. |
| HPA & Metrics Server | Implemented & load-tested locally on `kind` (verified scaling from 2 to 5 replicas under load). |
| NetworkPolicy | Defined in chart (`Ingress` pod-selector isolation + DNS `Egress`). Enforced when paired with a NetworkPolicy-capable CNI (e.g., Calico/Cilium). |
| GitHub Actions `kind` CI | Implemented. Runs `helm lint`, Checkov Kubernetes policy scan, ephemeral `kind` cluster deployment, `/health` smoke test, and `helm rollback`. |

## Architecture & Features

- **Parameterized Helm Chart (`charts/flask-api`):** Configures `Deployment` (zero-downtime rolling updates with `maxUnavailable: 0`), `ClusterIP` `Service`, `HorizontalPodAutoscaler` (`autoscaling/v2`), `NetworkPolicy`, and liveness/readiness HTTP probes on `/health`.
- **Pod & Container Hardening:** Enforces `runAsNonRoot: true` (`UID 1000`), `readOnlyRootFilesystem: true` with an `emptyDir` `/tmp` mount, `allowPrivilegeEscalation: false`, and `capabilities.drop: ["ALL"]`.
- **CPU Autoscaling (HPA):** Scales pods dynamically between `2` and `5` replicas based on live CPU metrics collected via Kubernetes Metrics Server.
- **Component Isolation (`NetworkPolicy`):** Restricts pod ingress to traffic matching `access: <release>-flask-api` on port `8080` and limits egress to cluster DNS (`UDP/TCP 53`).
- **Ephemeral CI Cluster (`kind`):** Every push and pull request lints the chart, scans rendered manifests with Checkov, boots a `kind` Kubernetes cluster with Metrics Server, deploys the release, verifies `/health`, and tests `helm upgrade` + `helm rollback`.

## Load-Test Verification (HPA)

Verified locally on `kind` with Metrics Server installed and parallel HTTP load against `/`:

```text
NAME             REFERENCE                   TARGETS        MINPODS   MAXPODS   REPLICAS   AGE
demo-flask-api   Deployment/demo-flask-api   cpu: 66%/50%   2         5         5          19m
demo-flask-api   Deployment/demo-flask-api   cpu: 880%/50%  2         5         5          21m
demo-flask-api   Deployment/demo-flask-api   cpu: 306%/50%  2         5         5          21m
demo-flask-api   Deployment/demo-flask-api   cpu: 200%/50%  2         5         5          21m


<img width="872" height="159" alt="image" src="https://github.com/user-attachments/assets/22bc4364-760e-4d55-ab2a-3a4a95746804" />


Run Locally

\# 1. Lint Helm chart

helm lint charts/flask-api



\# 2. Create local kind cluster \& deploy

kind create cluster --name platform-lab

helm install demo charts/flask-api --wait --timeout 120s



\# 3. Install Metrics Server for kubectl top \& HPA

kubectl apply -f \[https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml](https://github.com/kubernetes-sigs/metrics-server/releases/latest/download/components.yaml)

kubectl patch deployment metrics-server -n kube-system --type='json' \\

&#x20; -p='\[{"op": "add", "path": "/spec/template/spec/containers/0/args/-", "value": "--kubelet-insecure-tls"}]'



\# 4. Verify resources \& clean up

kubectl get pods,svc,hpa,networkpolicy

kind delete cluster --name platform-lab





