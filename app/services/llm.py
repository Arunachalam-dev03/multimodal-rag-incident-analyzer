"""LLM integration for incident diagnosis — OpenAI with template fallback."""

import json
import logging
from typing import Optional
from app.config import settings

logger = logging.getLogger(__name__)


# ─── Prompt Template ──────────────────────────────────────────────

DIAGNOSIS_PROMPT = """You are an expert DevOps Site Reliability Engineer and incident responder.

Analyze the following production incident data and provide a structured diagnosis.

## Incident Logs
{logs}

## Log Analysis Summary
{log_summary}

{image_section}

## Relevant Documentation Retrieved
{context_docs}

---

Based on the above data, provide your analysis as a JSON object with these exact fields:
{{
    "root_cause": "A clear, specific hypothesis of the root cause",
    "severity": "critical|high|medium|low|info",
    "confidence": 0.85,
    "debugging_commands": ["command1", "command2", "..."],
    "remediation_steps": ["step1", "step2", "..."],
    "summary": "A 2-3 sentence human-readable summary of the incident and recommended actions"
}}

Rules:
- debugging_commands should be real Linux/Kubernetes commands that an engineer can run
- remediation_steps should be actionable, ordered from immediate to long-term
- confidence should be between 0.0 and 1.0
- severity should reflect the impact on production systems
- Be specific — avoid generic advice
- Return ONLY the JSON object, no other text
"""


def build_prompt(
    logs: str,
    log_summary: str,
    context_docs: list[dict],
    image_description: Optional[str] = None,
) -> str:
    """Build the diagnosis prompt from incident data."""
    # Format context docs
    if context_docs:
        docs_text = "\n\n".join(
            f"### {doc.get('title', 'Untitled')} (relevance: {doc.get('score', 0):.2f})\n{doc.get('content', '')}"
            for doc in context_docs
        )
    else:
        docs_text = "No relevant documentation found in the knowledge base."

    # Image section
    image_section = ""
    if image_description:
        image_section = f"## Dashboard Screenshot Analysis\n{image_description}"

    return DIAGNOSIS_PROMPT.format(
        logs=logs[:3000],  # Limit log length
        log_summary=log_summary,
        image_section=image_section,
        context_docs=docs_text,
    )


async def diagnose_with_llm(prompt: str) -> dict:
    """Send prompt to OpenAI and parse structured response."""
    if not settings.openai_api_key:
        logger.warning("No OpenAI API key configured — using fallback diagnosis")
        return None

    try:
        from openai import AsyncOpenAI

        client = AsyncOpenAI(api_key=settings.openai_api_key)

        response = await client.chat.completions.create(
            model=settings.llm_model,
            messages=[
                {
                    "role": "system",
                    "content": "You are an expert DevOps incident diagnostician. Always respond with valid JSON.",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.3,
            max_tokens=2000,
            response_format={"type": "json_object"},
        )

        content = response.choices[0].message.content
        result = json.loads(content)
        logger.info("LLM diagnosis completed successfully")
        return result

    except Exception as e:
        logger.error(f"LLM diagnosis failed: {e}")
        return None


# ─── Fallback Heuristic Diagnosis ─────────────────────────────────

HEURISTIC_RULES = [
    {
        "keywords": ["oom-killer", "oomkilled", "out of memory", "oom", "cannot allocate memory"],
        "root_cause": "Out of Memory (OOM) — a process exceeded memory limits and was killed by the kernel OOM killer",
        "severity": "critical",
        "commands": [
            "dmesg | grep -i 'oom\\|killed process' | tail -20",
            "free -h",
            "top -bn1 -o %MEM | head -20",
            "kubectl top pods --sort-by=memory -A",
            "kubectl describe pod <POD_NAME> | grep -A5 'Last State'",
            "journalctl -k | grep -i oom",
        ],
        "remediation": [
            "Increase memory limits in the pod/container spec",
            "Add memory requests to ensure proper scheduling: resources.requests.memory",
            "Investigate the application for memory leaks using profiling tools (e.g., pprof, heapdump)",
            "Configure a HorizontalPodAutoscaler to distribute load across more pods",
            "Set up OOM monitoring alerts in Prometheus: container_memory_usage_bytes / container_spec_memory_limit_bytes > 0.9",
        ],
    },
    {
        "keywords": ["no space left on device", "disk full", "filesystem full", "quota exceeded"],
        "root_cause": "Disk space exhaustion — a filesystem has run out of available space",
        "severity": "high",
        "commands": [
            "df -h",
            "du -sh /* 2>/dev/null | sort -rh | head -10",
            "find /var/log -name '*.log' -size +100M -exec ls -lh {} \\;",
            "journalctl --disk-usage",
            "docker system df",
            "kubectl get pvc -A",
        ],
        "remediation": [
            "Identify and remove large unnecessary files: find / -xdev -size +500M -exec ls -lh {} \\;",
            "Rotate and compress old log files: logrotate -f /etc/logrotate.conf",
            "Clean Docker resources: docker system prune -a --volumes",
            "Expand the disk volume or PersistentVolumeClaim",
            "Set up disk usage monitoring and alerts at 80% and 90% thresholds",
        ],
    },
    {
        "keywords": ["connection refused", "connection timed out", "timeout", "no route to host"],
        "root_cause": "Network connectivity failure — services are unable to establish connections",
        "severity": "high",
        "commands": [
            "ping -c 4 <TARGET_HOST>",
            "curl -v telnet://<TARGET_HOST>:<PORT>",
            "netstat -tlnp | grep <PORT>",
            "ss -tlnp | grep <PORT>",
            "kubectl get svc -A",
            "kubectl get endpoints -A",
            "iptables -L -n | head -50",
        ],
        "remediation": [
            "Verify the target service is running and listening on the expected port",
            "Check network policies and security groups for blocked ports",
            "Validate DNS resolution: nslookup <SERVICE_NAME>",
            "Check Kubernetes Service and Endpoint configurations",
            "Review recent firewall or NetworkPolicy changes",
            "Implement circuit breakers and retry logic in the application",
        ],
    },
    {
        "keywords": ["crashloopbackoff", "error pulling image", "imagepullbackoff", "errimagepull"],
        "root_cause": "Kubernetes pod crash loop — containers are failing to start or crashing immediately",
        "severity": "high",
        "commands": [
            "kubectl get pods -A | grep -E 'CrashLoop|Error|ImagePull'",
            "kubectl describe pod <POD_NAME> -n <NAMESPACE>",
            "kubectl logs <POD_NAME> -n <NAMESPACE> --previous",
            "kubectl get events -n <NAMESPACE> --sort-by='.lastTimestamp' | tail -20",
            "kubectl get deployment <DEPLOY_NAME> -o yaml | grep -A10 'image:'",
        ],
        "remediation": [
            "Check pod logs for the crash reason: kubectl logs <POD_NAME> --previous",
            "Verify the container image exists and is accessible from the cluster",
            "Check resource requests/limits — pod may be OOM-killed instantly",
            "Validate environment variables and ConfigMap/Secret mounts",
            "Check readiness/liveness probe configurations for overly aggressive settings",
            "Review recent deployment changes and consider rollback: kubectl rollout undo deployment/<NAME>",
        ],
    },
    {
        "keywords": ["certificate expired", "ssl", "tls handshake", "x509"],
        "root_cause": "TLS/SSL certificate issue — expired or invalid certificate causing connection failures",
        "severity": "high",
        "commands": [
            "openssl s_client -connect <HOST>:443 -servername <HOST> 2>/dev/null | openssl x509 -noout -dates",
            "kubectl get certificate -A",
            "kubectl describe certificate <CERT_NAME>",
            "curl -vI https://<HOST> 2>&1 | grep -E 'expire|subject|issuer'",
        ],
        "remediation": [
            "Renew the expired certificate immediately",
            "If using cert-manager, check the Issuer/ClusterIssuer status",
            "Verify the certificate chain is complete (intermediate certs included)",
            "Set up certificate expiry monitoring and alerting (e.g., blackbox_exporter)",
            "Consider switching to automated cert management with Let's Encrypt + cert-manager",
        ],
    },
    {
        "keywords": ["503", "502", "504", "bad gateway", "service unavailable", "gateway timeout"],
        "root_cause": "HTTP gateway/proxy error — upstream service is unavailable or overloaded",
        "severity": "high",
        "commands": [
            "kubectl get pods -A -o wide | grep -v Running",
            "kubectl top pods -A --sort-by=cpu",
            "curl -sI http://<SERVICE_URL>",
            "kubectl get ingress -A",
            "nginx -t 2>&1 || cat /var/log/nginx/error.log | tail -20",
        ],
        "remediation": [
            "Check if the upstream pods/services are running and healthy",
            "Review the load balancer or ingress controller configuration",
            "Scale up the upstream service if it's overloaded",
            "Check proxy timeout settings and increase if needed",
            "Review recent deployments that might have broken the upstream service",
        ],
    },
]


def fallback_diagnosis(log_text: str, key_signals: list[str], severity: str) -> dict:
    """Heuristic-based diagnosis when no LLM is available."""
    text_lower = log_text.lower()

    for rule in HEURISTIC_RULES:
        for kw in rule["keywords"]:
            if kw.lower() in text_lower:
                return {
                    "root_cause": rule["root_cause"],
                    "severity": rule["severity"],
                    "confidence": 0.65,
                    "debugging_commands": rule["commands"],
                    "remediation_steps": rule["remediation"],
                    "summary": f"Heuristic analysis detected: {rule['root_cause']}. "
                    f"Key signals found: {', '.join(key_signals[:3]) if key_signals else 'none'}. "
                    f"Review the suggested debugging commands and remediation steps.",
                }

    # Generic fallback
    return {
        "root_cause": "Unable to determine specific root cause from the provided logs. Manual investigation required.",
        "severity": severity,
        "confidence": 0.3,
        "debugging_commands": [
            "dmesg | tail -50",
            "journalctl -xe --no-pager | tail -100",
            "systemctl list-units --failed",
            "kubectl get events -A --sort-by='.lastTimestamp' | tail -30",
            "top -bn1 | head -20",
            "df -h",
            "free -h",
        ],
        "remediation_steps": [
            "Review the full system logs for additional context",
            "Check all service health endpoints",
            "Verify recent deployment or configuration changes",
            "Escalate to the on-call team with the collected diagnostics",
        ],
        "summary": f"Could not identify a specific root cause. "
        f"Key signals found: {', '.join(key_signals[:3]) if key_signals else 'none'}. "
        f"Recommended: run the debugging commands and review the output.",
    }
