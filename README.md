# k8s-helm-platform

A Kubernetes platform-engineering repository packaging a non-root Python Flask Runbook RAG API and a local Ollama LLM inference service (`qwen2.5:1.5b`) into a parameterized Helm chart with Calico-enforced `NetworkPolicy` isolation, Horizontal Pod Autoscaling (HPA), Metrics Server monitoring, and automated GitHub Actions CI validation on an ephemeral `kind` cluster.

## Execution Matrix (CI vs. Local)

| Area | GitHub Actions CI (`llm.enabled=false`) | Local `kind` Cluster (`llm.enabled=true`) |
| :--- | :--- | :--- |
| **Helm & Policy Gates** | `helm lint`, `helm template`, and Checkov static policy scan on every push/PR. | Same chart (`charts/flask-api`) with `5Gi` PVC storage for Ollama weights. |
| **CNI & NetworkPolicy** | Calico CNI enforces pod-selector ingress (`access: <release>-flask-api`) and allowed-vs-denied connectivity tests. | Calico CNI enforces API-only ingress to Ollama (`11434`) and zero outbound egress (`egress: []`) on the LLM pod. |
| **LLM Inference Backend** | Lightweight Python HTTP stub (`python:3.12-slim`) exercising `/ask` wiring, `helm upgrade`, and `helm rollback` quickly and at zero cloud cost. | Real Ollama (`ollama/ollama:0.5.4`) serving `qwen2.5:1.5b` on CPU (`2000m` CPU / `4Gi` RAM limit). |
| **HPA & Load Verification** | Metrics Server installed and verified healthy in CI. | Verified HPA scaling (`2 -> 5` replicas) on `/` and profiled serial CPU bottleneck on `/ask`. |

## Architecture & Security Controls

- **Runbook-Grounded RAG Endpoint (`POST /ask`):** Performs lightweight TF-IDF/keyword retrieval over mounted Kubernetes operational runbooks (`crashloopbackoff.md`, `high-cpu-hpa.md`, `networkpolicy-dns-timeout.md`), returning cited answers or short-circuiting out-of-scope queries (`No relevant runbook found.`) without invoking the LLM.
- **Zero-Egress Model Isolation (`NetworkPolicy`):**
  - `flask-api`: Allows ingress only from pods labeled `access: <release>-flask-api` on port `8080`; allows egress only to CoreDNS (`UDP/TCP 53`) and the `llm` service (`TCP 11434`).
  - `llm` (Ollama): Allows ingress exclusively from `flask-api` pods on port `11434` and enforces **zero egress (`egress: []`)** during normal operation so the model container cannot initiate outbound network traffic.
- **Pod & Container Hardening:** Enforces `runAsNonRoot: true` (`UID 1000`), `readOnlyRootFilesystem: true` with writable `emptyDir` (`/tmp`) and PVC (`/models`, `OLLAMA_MODELS=/models`) mounts, `allowPrivilegeEscalation: false`, and `capabilities.drop: ["ALL"]`.

## Local RAG Evaluation & Latency Benchmarks (`qwen2.5:1.5b`)

Measured locally on a 2-node `kind` cluster (`kind-config.yaml`) with Calico CNI and `ollama/ollama:0.5.4` (`qwen2.5:1.5b`, `maxTokens: 120`, `timeoutSeconds: 120`, `2000m` CPU limit):

| Metric | Measured Result | Notes |
| :--- | :--- | :--- |
| **Runbook Retrieval Accuracy** | **9 / 9 (100%)** | 8 in-domain troubleshooting queries matched exact source runbooks; 1 out-of-scope query rejected cleanly (`source: null`). |
| **Out-of-Scope Rejection Latency** | **0.01s** | Short-circuits before calling Ollama when retrieval similarity is below threshold. |
| **End-to-End `/ask` Latency (`p50`)** | **28.15s** | Warm single-request CPU inference (`qwen2.5:1.5b`). |
| **End-to-End `/ask` Latency (`p95`)** | **55.61s** | Longer multi-step remediation prompts on CPU-only inference. |
| **Concurrent Load (`6` parallel `/ask`)** | **121.15s – 133.08s** (`502` upstream timeout) | `platform-app-llm` saturated at `1974m / 2000m` CPU (`1430Mi` RAM) while `flask-api` stayed at `2% / 70%` HPA CPU target (`2` replicas). |

### Key Platform Finding (HPA vs. Inference Bottleneck)
Under 6 concurrent `/ask` requests, `kubectl top pods` confirmed `platform-app-llm` was pinned at `1974m` CPU while the stateless `platform-app-flask-api` pods used `3m` CPU each (`2%` of the `70%` HPA target) waiting on upstream HTTP responses. Because CPU-based HPA on the stateless API tier scales the wrong layer when a single stateful CPU inference pod is the serial bottleneck, production LLM serving requires queue-depth/latency-driven scaling or dedicated GPU/inference replicas rather than API-tier CPU autoscaling alone.

## Load-Test Verification (Stateless API HPA)

Verified locally on `kind` with Metrics Server installed and parallel HTTP load against `/`:

```text
NAME             REFERENCE                   TARGETS        MINPODS   MAXPODS   REPLICAS   AGE
demo-flask-api   Deployment/demo-flask-api   cpu: 66%/50%   2         5         5          19m
demo-flask-api   Deployment/demo-flask-api   cpu: 880%/50%  2         5         5          21m
demo-flask-api   Deployment/demo-flask-api   cpu: 306%/50%  2         5         5          21m
demo-flask-api   Deployment/demo-flask-api   cpu: 200%/50%  2         5         5          21m


#Run Locally
# 1. Lint Helm chart
helm lint charts/flask-api

# 2. Create kind cluster with default CNI disabled and install Calico
kind create cluster --name local-rag --config kind-config.yaml
kubectl apply -f [https://raw.githubusercontent.com/projectcalico/calico/v3.28.0/manifests/calico.yaml](https://raw.githubusercontent.com/projectcalico/calico/v3.28.0/manifests/calico.yaml)

# 3. Build and load the Flask RAG API image into kind
docker build -t flask-rag-api:dev ./app
kind load docker-image flask-rag-api:dev --name local-rag

# 4. Install the Helm release (with real Ollama backend)
helm install platform-app charts/flask-api --wait --timeout 600s

# 5. Verify pods, HPA, and NetworkPolicies
kubectl get pods,svc,hpa,networkpolicy

