# Runbook: NetworkPolicy Traffic Block & DNS Egress Timeouts

## Symptoms
- Client pods receive connection timeouts when calling `http://<release-name>-flask-api/health` or `/ask`.
- Upstream service or DNS lookups hang inside hardened pods.

## Diagnostic Steps
1. Verify pod labels on the caller pod match the ingress selector (`access: <release-name>-flask-api`):
   `kubectl get pods --show-labels`
2. Inspect active NetworkPolicy ingress and egress rules:
   `kubectl describe networkpolicy <release-name>-flask-api-policy`
3. Verify an enforcing CNI (such as Calico or Cilium) is healthy in `kube-system`:
   `kubectl get pods -n kube-system`

## Remediation
- Add the required label `access=<release-name>-flask-api` to authorized client pods.
- Ensure egress rules explicitly allow TCP/UDP port `53` for CoreDNS resolution and TCP port `11434` to the Ollama inference service.
