# Runbook: High CPU Utilization & HPA Scaling

## Symptoms
- CPU utilization exceeds the HorizontalPodAutoscaler target (`70%`), or `kubectl get hpa` shows `<unknown>` metrics.
- Latency increases under burst HTTP traffic.

## Diagnostic Steps
1. Check current HPA targets, replica counts, and scaling events:
   `kubectl get hpa -w`
   `kubectl describe hpa <release-name>-flask-api`
2. Inspect live pod CPU and memory usage via Metrics Server:
   `kubectl top pods`
3. If `kubectl get hpa` reports `<unknown>`, verify Metrics Server is running in `kube-system`:
   `kubectl get pods -n kube-system -l k8s-app=metrics-server`

## Remediation
- Confirm `resources.requests.cpu` is set on the Deployment; HPA cannot calculate utilization percentages without CPU requests.
- Temporarily raise `autoscaling.maxReplicas` during sustained traffic spikes:
  `helm upgrade <release-name> charts/flask-api --set autoscaling.maxReplicas=8 --wait`
