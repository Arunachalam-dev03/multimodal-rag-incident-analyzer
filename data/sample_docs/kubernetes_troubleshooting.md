# Kubernetes OOM Troubleshooting Guide

## Overview
When a container in Kubernetes is killed due to Out of Memory (OOM), the kernel's OOM killer terminates the process that caused memory exhaustion. This is one of the most common production issues.

## Symptoms
- Pod status shows `OOMKilled` in `kubectl describe pod`
- Container restart count keeps increasing
- `dmesg` on the node shows `oom-killer` invocations
- Application becomes intermittently unavailable
- Prometheus alerts fire for high memory usage

## Common Root Causes

### 1. Memory Limits Too Low
The container's memory limit is set below what the application actually needs under load.

**Detection:**
```bash
kubectl describe pod <pod-name> | grep -A5 "Last State"
kubectl top pod <pod-name>
```

**Fix:** Increase memory limits in the deployment spec.

### 2. Memory Leak
The application gradually consumes more memory over time without releasing it.

**Detection:**
```bash
# Watch memory growth over time
kubectl top pod <pod-name> --containers
# Check application heap dumps
kubectl exec <pod-name> -- jmap -heap <pid>
```

**Fix:** Profile the application, identify the leak source, and fix the code.

### 3. JVM Heap Misconfiguration
For Java applications, the JVM heap size may not be aligned with container memory limits.

**Best Practice:** Set `-Xmx` to approximately 75% of the container memory limit to leave room for non-heap memory (metaspace, stack, native).

### 4. Traffic Spike
A sudden increase in requests causes memory usage to spike beyond limits.

**Fix:** Implement HorizontalPodAutoscaler (HPA) and set appropriate memory-based scaling.

## Debugging Commands
```bash
# Check pod status and events
kubectl describe pod <pod-name>

# View logs from the crashed container
kubectl logs <pod-name> --previous

# Check memory usage
kubectl top pods --sort-by=memory

# Check node-level memory
kubectl top nodes

# View kernel OOM events on the node
dmesg | grep -i 'oom\|killed process'

# Check resource quotas
kubectl describe resourcequota -n <namespace>
```

## Remediation Steps
1. **Immediate:** Increase memory limits by 50% as a temporary fix
2. **Short-term:** Analyze memory usage patterns to right-size limits
3. **Medium-term:** Implement memory-based HPA for auto-scaling
4. **Long-term:** Profile application and eliminate memory leaks
