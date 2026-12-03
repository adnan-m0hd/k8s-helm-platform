# Runbook: Pod CrashLoopBackOff Triage

## Symptoms
- `kubectl get pods` shows status `CrashLoopBackOff` or high restart counts.
- Readiness and liveness probes fail repeatedly.

## Diagnostic Steps
1. Inspect recent container logs from the previous terminated instance:
   `kubectl logs <pod-name> --previous`
2. Check pod events, exit codes (e.g., `OOMKilled` exit code 137 vs config error exit code 1), and probe failures:
   `kubectl describe pod <pod-name>`
3. Verify mounted ConfigMaps, Secrets, and writable `/tmp` volume mounts when `readOnlyRootFilesystem: true` is enabled.

## Remediation
- If `OOMKilled` (exit code 137): increase `resources.limits.memory` in `values.yaml` and run `helm upgrade`.
- If broken release configuration: roll back immediately to the last healthy revision:
  `helm rollback <release-name> <previous-revision> --wait`
