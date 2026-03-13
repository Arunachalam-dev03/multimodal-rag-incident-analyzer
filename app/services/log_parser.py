"""Log parser for extracting structured signals from raw log text."""

import re
import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# ─── Common patterns ──────────────────────────────────────────────

SYSLOG_PATTERN = re.compile(
    r"^(?P<timestamp>\w{3}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2})\s+"
    r"(?P<hostname>\S+)\s+"
    r"(?P<process>\S+?)(?:\[(?P<pid>\d+)\])?"
    r":\s+(?P<message>.+)$",
    re.MULTILINE,
)

K8S_EVENT_PATTERN = re.compile(
    r"(?P<timestamp>\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\S*)\s+"
    r"(?P<level>WARN|WARNING|ERROR|INFO|DEBUG|FATAL)\s+"
    r"(?P<message>.+)",
    re.MULTILINE,
)

ERROR_KEYWORDS = [
    "error", "fatal", "critical", "panic", "exception", "fail",
    "OOMKilled", "oom-killer", "out of memory", "OOM",
    "connection refused", "connection timed out", "timeout",
    "disk full", "no space left on device",
    "permission denied", "access denied",
    "segfault", "segmentation fault",
    "CrashLoopBackOff", "ImagePullBackOff", "ErrImagePull",
    "killed process", "SIGKILL", "SIGTERM",
    "unhealthy", "readiness probe failed", "liveness probe failed",
    "certificate expired", "SSL", "TLS handshake",
    "503", "502", "500", "504", "429",
]

SEVERITY_KEYWORDS = {
    "critical": ["fatal", "panic", "critical", "OOMKilled", "oom-killer", "segfault", "SIGKILL"],
    "high": ["error", "exception", "CrashLoopBackOff", "connection refused", "no space left"],
    "medium": ["warning", "warn", "timeout", "unhealthy", "probe failed", "429"],
    "low": ["info", "notice", "debug"],
}


@dataclass
class ParsedLog:
    """Structured representation of parsed log data."""
    raw_text: str
    line_count: int = 0
    error_lines: list[str] = field(default_factory=list)
    key_signals: list[str] = field(default_factory=list)
    detected_severity: str = "medium"
    log_format: str = "generic"  # syslog, k8s, generic
    timestamps: list[str] = field(default_factory=list)
    processes: list[str] = field(default_factory=list)
    summary: str = ""


def parse_logs(raw_text: str) -> ParsedLog:
    """Parse raw log text and extract structured signals."""
    lines = raw_text.strip().split("\n")
    result = ParsedLog(raw_text=raw_text, line_count=len(lines))

    # Try to detect format
    syslog_matches = list(SYSLOG_PATTERN.finditer(raw_text))
    k8s_matches = list(K8S_EVENT_PATTERN.finditer(raw_text))

    if len(syslog_matches) > len(k8s_matches) and syslog_matches:
        result.log_format = "syslog"
        result.timestamps = list(set(m.group("timestamp") for m in syslog_matches))[:10]
        result.processes = list(set(m.group("process") for m in syslog_matches))[:10]
    elif k8s_matches:
        result.log_format = "kubernetes"
        result.timestamps = list(set(m.group("timestamp") for m in k8s_matches))[:10]

    # Extract error lines and key signals
    seen_signals = set()
    for line in lines:
        line_lower = line.lower()
        for keyword in ERROR_KEYWORDS:
            if keyword.lower() in line_lower:
                result.error_lines.append(line.strip())
                if keyword not in seen_signals:
                    seen_signals.add(keyword)
                    result.key_signals.append(keyword)
                break

    # Determine severity
    result.detected_severity = _detect_severity(raw_text)

    # Build summary
    result.summary = _build_summary(result)

    return result


def _detect_severity(text: str) -> str:
    """Determine incident severity based on keyword analysis."""
    text_lower = text.lower()
    for severity, keywords in SEVERITY_KEYWORDS.items():
        for kw in keywords:
            if kw.lower() in text_lower:
                return severity
    return "medium"


def _build_summary(parsed: ParsedLog) -> str:
    """Build a human-readable summary of the parsed log."""
    parts = [f"Analyzed {parsed.line_count} log lines ({parsed.log_format} format)."]

    if parsed.error_lines:
        parts.append(f"Found {len(parsed.error_lines)} error/warning lines.")

    if parsed.key_signals:
        signals = ", ".join(parsed.key_signals[:5])
        parts.append(f"Key signals: {signals}.")

    if parsed.processes:
        procs = ", ".join(parsed.processes[:5])
        parts.append(f"Involved processes: {procs}.")

    parts.append(f"Assessed severity: {parsed.detected_severity}.")
    return " ".join(parts)
