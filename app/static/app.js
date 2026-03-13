/**
 * Multimodal RAG Incident Analyzer — Frontend Application
 */

// ─── State ──────────────────────────────────────────────────────
const state = {
    currentTab: 'analyze',
    analyzing: false,
    logFile: null,
    screenshot: null,
};

// ─── Elements ───────────────────────────────────────────────────
const $ = (sel) => document.querySelector(sel);
const $$ = (sel) => document.querySelectorAll(sel);

// ─── Initialization ─────────────────────────────────────────────
document.addEventListener('DOMContentLoaded', () => {
    initTabs();
    initFileUploads();
    initButtons();
    checkHealth();
});

// ─── Tabs ───────────────────────────────────────────────────────
function initTabs() {
    $$('.nav-btn').forEach(btn => {
        btn.addEventListener('click', () => {
            const tab = btn.dataset.tab;
            switchTab(tab);
        });
    });
}

function switchTab(tab) {
    state.currentTab = tab;

    $$('.nav-btn').forEach(b => b.classList.remove('nav-btn--active'));
    $(`[data-tab="${tab}"]`).classList.add('nav-btn--active');

    $$('.tab-content').forEach(tc => tc.classList.remove('tab-content--active'));
    $(`#tab-${tab}`).classList.add('tab-content--active');

    if (tab === 'knowledge') {
        loadDocuments();
    }
}

// ─── File Uploads ───────────────────────────────────────────────
function initFileUploads() {
    // Log file
    setupFileUpload('log-file-drop', 'log-file-input', 'log-file-label', (file) => {
        state.logFile = file;
    });

    // Screenshot
    setupFileUpload('screenshot-drop', 'screenshot-input', 'screenshot-label', (file) => {
        state.screenshot = file;
    });
}

function setupFileUpload(dropId, inputId, labelId, onFile) {
    const drop = $(`#${dropId}`);
    const input = $(`#${inputId}`);
    const label = $(`#${labelId}`);

    drop.addEventListener('click', () => input.click());

    drop.addEventListener('dragover', (e) => {
        e.preventDefault();
        drop.classList.add('dragover');
    });

    drop.addEventListener('dragleave', () => {
        drop.classList.remove('dragover');
    });

    drop.addEventListener('drop', (e) => {
        e.preventDefault();
        drop.classList.remove('dragover');
        const file = e.dataTransfer.files[0];
        if (file) {
            onFile(file);
            label.textContent = file.name;
            drop.classList.add('has-file');
        }
    });

    input.addEventListener('change', () => {
        const file = input.files[0];
        if (file) {
            onFile(file);
            label.textContent = file.name;
            drop.classList.add('has-file');
        }
    });
}

// ─── Buttons ────────────────────────────────────────────────────
function initButtons() {
    $('#analyze-btn').addEventListener('click', runAnalysis);
    $('#clear-btn').addEventListener('click', clearForm);
    $('#sample-btn').addEventListener('click', loadSampleLog);
    $('#ingest-btn').addEventListener('click', ingestDocument);
    $('#load-samples-btn').addEventListener('click', loadSampleDocs);
}

// ─── Analysis ───────────────────────────────────────────────────
async function runAnalysis() {
    const logText = $('#log-input').value.trim();

    if (!logText && !state.logFile && !state.screenshot) {
        showToast('Please provide logs or a screenshot to analyze.', 'error');
        return;
    }

    state.analyzing = true;
    showLoading(true);

    const formData = new FormData();
    if (logText) formData.append('log_text', logText);
    if (state.logFile) formData.append('log_file', state.logFile);
    if (state.screenshot) formData.append('screenshot', state.screenshot);

    try {
        // Simulate loading steps
        updateLoadingStep('Parsing logs and extracting signals...');
        await delay(500);
        updateLoadingStep('Generating embeddings...');

        const response = await fetch('/api/analyze', {
            method: 'POST',
            body: formData,
        });

        const data = await response.json();

        if (data.success && data.report) {
            updateLoadingStep('Building incident report...');
            await delay(300);
            renderResults(data.report);
            showToast('Analysis complete!', 'success');
        } else {
            showToast(data.error || 'Analysis failed.', 'error');
            showLoading(false);
        }
    } catch (err) {
        showToast(`Request failed: ${err.message}`, 'error');
        showLoading(false);
    } finally {
        state.analyzing = false;
    }
}

function renderResults(report) {
    const container = $('#results-content');

    container.innerHTML = `
        <!-- Root Cause + Severity -->
        <div class="result-header" style="animation: fadeIn 0.4s ease">
            <div class="result-header__content">
                <div class="result-header__title">Root Cause Hypothesis</div>
                <div class="result-header__text">${escapeHtml(report.root_cause)}</div>
                ${report.summary ? `<p style="margin-top:8px;font-size:0.85rem;color:var(--text-secondary)">${escapeHtml(report.summary)}</p>` : ''}
            </div>
            <div class="result-header__meta">
                <span class="badge badge--severity-${report.severity}">${report.severity.toUpperCase()}</span>
                <div class="confidence-bar">
                    <span>${Math.round(report.confidence * 100)}%</span>
                    <div class="confidence-bar__track">
                        <div class="confidence-bar__fill" style="width:${report.confidence * 100}%"></div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Key Signals -->
        ${report.key_signals && report.key_signals.length > 0 ? `
        <div class="result-section" style="animation: fadeIn 0.4s ease 0.1s both">
            <div class="result-section__title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12" y2="17"/></svg>
                Key Signals Detected
            </div>
            <div class="signals-grid">
                ${report.key_signals.map(s => `<span class="signal-tag">${escapeHtml(s)}</span>`).join('')}
            </div>
        </div>` : ''}

        <!-- Debugging Commands -->
        ${report.debugging_commands && report.debugging_commands.length > 0 ? `
        <div class="result-section" style="animation: fadeIn 0.4s ease 0.2s both">
            <div class="result-section__title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><polyline points="4 17 10 11 4 5"/><line x1="12" y1="19" x2="20" y2="19"/></svg>
                Debugging Commands
            </div>
            <ul class="command-list">
                ${report.debugging_commands.map(cmd => `
                    <li class="command-item" onclick="copyCommand(this, '${escapeAttr(cmd)}')">
                        <span class="command-item__prefix">$</span>
                        ${escapeHtml(cmd)}
                        <span class="command-item__copy">click to copy</span>
                    </li>
                `).join('')}
            </ul>
        </div>` : ''}

        <!-- Remediation Steps -->
        ${report.remediation_steps && report.remediation_steps.length > 0 ? `
        <div class="result-section" style="animation: fadeIn 0.4s ease 0.3s both">
            <div class="result-section__title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/></svg>
                Remediation Steps
            </div>
            <ol class="step-list">
                ${report.remediation_steps.map((step, i) => `
                    <li class="step-item">
                        <span class="step-item__number">${i + 1}</span>
                        <span class="step-item__text">${escapeHtml(step)}</span>
                    </li>
                `).join('')}
            </ol>
        </div>` : ''}

        <!-- Image Analysis -->
        ${report.image_analysis ? `
        <div class="result-section" style="animation: fadeIn 0.4s ease 0.35s both">
            <div class="result-section__title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"/><circle cx="8.5" cy="8.5" r="1.5"/><polyline points="21 15 16 10 5 21"/></svg>
                Screenshot Analysis
            </div>
            <div class="image-analysis">${escapeHtml(report.image_analysis)}</div>
        </div>` : ''}

        <!-- Retrieved Context -->
        ${report.retrieved_context && report.retrieved_context.length > 0 ? `
        <div class="result-section" style="animation: fadeIn 0.4s ease 0.4s both">
            <div class="result-section__title">
                <svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20"/><path d="M6.5 2H20v20H6.5A2.5 2.5 0 0 1 4 19.5v-15A2.5 2.5 0 0 1 6.5 2z"/></svg>
                Retrieved Context (${report.retrieved_context.length} docs)
            </div>
            <div class="context-list">
                ${report.retrieved_context.map(ctx => `
                    <div class="context-item">
                        <div class="context-item__header">
                            <span class="context-item__title">${escapeHtml(ctx.title)}</span>
                            <span class="context-item__score">${(ctx.relevance_score * 100).toFixed(0)}% match</span>
                        </div>
                        <div class="context-item__type">${escapeHtml(ctx.doc_type)}</div>
                        <div class="context-item__preview">${escapeHtml(ctx.content)}</div>
                    </div>
                `).join('')}
            </div>
        </div>` : ''}
    `;

    // Show results, hide loading/empty
    $('#empty-state').classList.add('hidden');
    $('#loading-state').classList.add('hidden');
    container.classList.remove('hidden');
}

// ─── Knowledge Base ─────────────────────────────────────────────
async function loadDocuments() {
    try {
        const response = await fetch('/api/knowledge/documents');
        const docs = await response.json();
        renderDocumentList(docs);
    } catch (err) {
        console.error('Failed to load documents:', err);
    }
}

function renderDocumentList(docs) {
    const container = $('#docs-list');
    const badge = $('#doc-count-badge');

    badge.textContent = `${docs.length} docs`;

    if (docs.length === 0) {
        container.innerHTML = `
            <div class="empty-state">
                <p>No documents in the knowledge base yet.</p>
                <p>Ingest documents to enable context-aware analysis.</p>
            </div>`;
        return;
    }

    container.innerHTML = docs.map(doc => `
        <div class="doc-card" id="doc-${doc.id}">
            <div class="doc-card__info">
                <div class="doc-card__title">${escapeHtml(doc.title)}</div>
                <div class="doc-card__meta">${escapeHtml(doc.doc_type)}</div>
                <div class="doc-card__preview">${escapeHtml(doc.content_preview)}</div>
            </div>
            <button class="btn btn--danger btn--sm" onclick="deleteDocument('${doc.id}')">Delete</button>
        </div>
    `).join('');
}

async function ingestDocument() {
    const title = $('#doc-title').value.trim();
    const content = $('#doc-content').value.trim();
    const docType = $('#doc-type').value;

    if (!title || !content) {
        showToast('Please fill in both title and content.', 'error');
        return;
    }

    if (content.length < 10) {
        showToast('Content must be at least 10 characters.', 'error');
        return;
    }

    try {
        const response = await fetch('/api/knowledge/ingest', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ title, content, doc_type: docType }),
        });

        const data = await response.json();

        if (data.success) {
            showToast(`Document "${title}" ingested successfully!`, 'success');
            $('#doc-title').value = '';
            $('#doc-content').value = '';
            loadDocuments();
        } else {
            showToast(data.detail || 'Ingestion failed.', 'error');
        }
    } catch (err) {
        showToast(`Ingestion failed: ${err.message}`, 'error');
    }
}

async function deleteDocument(docId) {
    try {
        const response = await fetch(`/api/knowledge/documents/${docId}`, { method: 'DELETE' });
        const data = await response.json();
        if (data.success) {
            showToast('Document deleted.', 'info');
            loadDocuments();
        } else {
            showToast('Delete failed.', 'error');
        }
    } catch (err) {
        showToast(`Delete failed: ${err.message}`, 'error');
    }
}

// ─── Sample Data ────────────────────────────────────────────────
function loadSampleLog() {
    $('#log-input').value = `Mar 13 14:22:01 prod-web-01 kernel: [42531.099] java invoked oom-killer: gfp_mask=0x14200ca(GFP_HIGHUSER_MOVABLE), order=0, oom_score_adj=0
Mar 13 14:22:01 prod-web-01 kernel: [42531.099] Mem-Info:
Mar 13 14:22:01 prod-web-01 kernel: [42531.099] active_anon:1048576 inactive_anon:524288 isolated_anon:0
Mar 13 14:22:01 prod-web-01 kernel: [42531.100] Node 0 Normal free:12456kB min:15800kB low:19750kB high:23700kB
Mar 13 14:22:01 prod-web-01 kernel: [42531.101] Out of memory: Killed process 15234 (java) total-vm:4096000kB, anon-rss:3145728kB, file-rss:8192kB
Mar 13 14:22:01 prod-web-01 kernel: [42531.102] oom_reaper: reaped process 15234 (java), now anon-rss:0kB, file-rss:0kB
Mar 13 14:22:02 prod-web-01 systemd[1]: app-payment-service.service: Main process exited, code=killed, status=9/KILL
Mar 13 14:22:02 prod-web-01 systemd[1]: app-payment-service.service: Failed with result 'signal'.
Mar 13 14:22:05 prod-web-01 systemd[1]: app-payment-service.service: Scheduled restart job, restart counter is at 5.
Mar 13 14:22:05 prod-web-01 systemd[1]: Started Payment Processing Service.
Mar 13 14:22:06 prod-web-01 payment-service[15240]: ERROR: Failed to connect to database: connection refused
Mar 13 14:22:06 prod-web-01 payment-service[15240]: FATAL: Payment queue backlog exceeding threshold: 15000 pending
Mar 13 14:22:10 prod-web-01 nginx[890]: 502 Bad Gateway - upstream connection refused for /api/payments
Mar 13 14:22:15 prod-web-01 prometheus[1024]: ALERT PaymentServiceDown firing - payment_service_up == 0 for 5m`;
    showToast('Sample OOM incident logs loaded.', 'info');
}

async function loadSampleDocs() {
    const sampleDocs = [
        {
            title: "Kubernetes OOM Troubleshooting Guide",
            doc_type: "troubleshooting",
            content: `When a container is OOM (Out of Memory) killed in Kubernetes, the container runtime terminates the process that exceeds memory limits.

Symptoms:
- Pod status shows OOMKilled
- Container restart count increases
- dmesg shows oom-killer invocations

Root Causes:
- Memory limits set too low for the application workload
- Memory leak in the application
- JVM heap size misconfigured (for Java applications)
- Sudden spike in traffic causing increased memory usage

Debugging Steps:
1. Check pod status: kubectl describe pod <pod-name>
2. View previous logs: kubectl logs <pod-name> --previous
3. Check memory usage: kubectl top pods
4. Review resource limits in deployment spec
5. Check node-level memory: kubectl top nodes

Solutions:
- Increase memory limits gradually (e.g., 1.5x current usage)
- Set memory requests equal to limits for guaranteed QoS
- For JVM: set -Xmx to 75% of container memory limit
- Implement HPA for horizontal scaling
- Profile application for memory leaks`
        },
        {
            title: "Linux Disk Space Management Runbook",
            doc_type: "runbook",
            content: `Disk space exhaustion is a common cause of service outages.

Detection:
- df -h shows filesystem at 100%
- Application logs show "No space left on device"
- Prometheus alert: node_filesystem_avail_bytes < threshold

Common Causes:
- Unrotated log files growing unbounded
- Docker images and containers consuming space
- Temp files not cleaned up
- Database WAL files accumulating
- Core dumps from crashed processes

Emergency Response:
1. Identify largest directories: du -sh /* | sort -rh | head -10
2. Find large files: find / -xdev -size +100M -exec ls -lh {} \\;
3. Clear old logs: journalctl --vacuum-size=500M
4. Clean Docker: docker system prune -a
5. Check for deleted but open files: lsof | grep deleted

Prevention:
- Configure logrotate for all application logs
- Set up monitoring at 80% and 90% thresholds
- Implement disk cleanup cron jobs
- Use separate volumes for data and logs`
        },
        {
            title: "Nginx 502 Bad Gateway Troubleshooting",
            doc_type: "troubleshooting",
            content: `502 Bad Gateway errors from Nginx indicate the upstream server is not responding properly.

Common Causes:
- Upstream application crashed or not running
- Upstream application overloaded and not accepting connections
- Incorrect upstream configuration (wrong port, host)
- Connection timeout between Nginx and upstream
- PHP-FPM pool exhausted (for PHP applications)

Debugging:
1. Check upstream service: systemctl status <service>
2. Check Nginx error log: tail -f /var/log/nginx/error.log
3. Verify upstream connectivity: curl -v http://upstream:port/health
4. Check socket/port availability: ss -tlnp | grep <port>
5. Review Nginx upstream config: nginx -T | grep upstream

Solutions:
- Restart the upstream service
- Increase upstream timeout: proxy_read_timeout 300s;
- Scale upstream instances
- Fix upstream application errors
- Increase connection pool size`
        },
        {
            title: "Prometheus Alerting Best Practices",
            doc_type: "architecture",
            content: `Prometheus alerting should follow a tiered approach for effective incident response.

Critical Alerts (page immediately):
- Service completely down (up == 0 for > 2m)
- Error rate > 10% for > 5m
- Latency p99 > 5s for > 5m
- Disk usage > 95%
- Memory usage > 95% for > 5m

Warning Alerts (notify team channel):
- Error rate > 1% for > 15m
- Latency p99 > 2s for > 10m
- Disk usage > 80%
- Certificate expiring in < 14 days
- Pod restart count > 3 in 1h

Alert Design Rules:
- Always use 'for' duration to avoid flapping
- Include runbook_url in annotations
- Group related alerts
- Use severity labels consistently
- Include relevant metadata in labels

Recording Rules for common queries:
- rate(http_requests_total[5m])
- histogram_quantile(0.99, rate(http_request_duration_seconds_bucket[5m]))
- sum by (namespace) (container_memory_usage_bytes)`
        },
        {
            title: "Network Connectivity Debugging Guide",
            doc_type: "troubleshooting",
            content: `Network connectivity issues between services manifest as connection refused, timeout, or DNS resolution failures.

Diagnostic Flow:
1. DNS Resolution: nslookup <service-name> / dig <service-name>
2. Port Availability: telnet <host> <port> / nc -zv <host> <port>
3. Route Tracing: traceroute <host> / mtr <host>
4. Firewall Rules: iptables -L -n / nft list ruleset
5. Network Policies (K8s): kubectl get networkpolicy -A

Common Kubernetes Issues:
- Service has no endpoints (pods not ready)
- NetworkPolicy blocking communication
- DNS not resolving (CoreDNS issues)
- Pod CIDR conflicts

Quick Fixes:
- Restart CoreDNS: kubectl rollout restart deployment coredns -n kube-system
- Check endpoints: kubectl get endpoints <service-name>
- Verify service selectors match pod labels
- Test from within cluster: kubectl run debug --rm -it --image=busybox -- /bin/sh`
        }
    ];

    let ingested = 0;
    for (const doc of sampleDocs) {
        try {
            const response = await fetch('/api/knowledge/ingest', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(doc),
            });
            const data = await response.json();
            if (data.success) ingested++;
        } catch (err) {
            console.error(`Failed to ingest "${doc.title}":`, err);
        }
    }

    showToast(`Loaded ${ingested}/${sampleDocs.length} sample documents.`, ingested > 0 ? 'success' : 'error');
    loadDocuments();
}

// ─── Health Check ───────────────────────────────────────────────
async function checkHealth() {
    const dot = $('#status-dot');
    const text = $('#status-text');

    try {
        const response = await fetch('/health');
        const data = await response.json();

        if (data.qdrant_connected) {
            dot.classList.add('connected');
            text.textContent = 'Connected';
        } else {
            dot.classList.add('error');
            text.textContent = 'Qdrant Offline';
        }
    } catch (err) {
        dot.classList.add('error');
        text.textContent = 'API Offline';
    }
}

// ─── Helpers ────────────────────────────────────────────────────
function showLoading(show) {
    if (show) {
        $('#empty-state').classList.add('hidden');
        $('#results-content').classList.add('hidden');
        $('#loading-state').classList.remove('hidden');
        $('#analyze-btn').disabled = true;
    } else {
        $('#loading-state').classList.add('hidden');
        $('#analyze-btn').disabled = false;
    }
}

function updateLoadingStep(step) {
    const el = $('#loading-step');
    if (el) el.textContent = step;
}

function clearForm() {
    $('#log-input').value = '';
    state.logFile = null;
    state.screenshot = null;
    $('#log-file-label').textContent = 'Drop log file or click';
    $('#screenshot-label').textContent = 'Drop image or click';
    $('#log-file-drop').classList.remove('has-file');
    $('#screenshot-drop').classList.remove('has-file');
    $('#log-file-input').value = '';
    $('#screenshot-input').value = '';
    $('#empty-state').classList.remove('hidden');
    $('#results-content').classList.add('hidden');
    $('#loading-state').classList.add('hidden');
}

function copyCommand(el, cmd) {
    navigator.clipboard.writeText(cmd).then(() => {
        const copyLabel = el.querySelector('.command-item__copy');
        const original = copyLabel.textContent;
        copyLabel.textContent = 'copied!';
        copyLabel.style.opacity = '1';
        copyLabel.style.color = 'var(--accent-green)';
        setTimeout(() => {
            copyLabel.textContent = original;
            copyLabel.style.color = '';
            copyLabel.style.opacity = '';
        }, 1500);
    });
}

function showToast(message, type = 'info') {
    const container = $('#toast-container');
    const toast = document.createElement('div');
    toast.className = `toast toast--${type}`;
    toast.innerHTML = `<span class="toast__message">${escapeHtml(message)}</span>`;
    container.appendChild(toast);

    setTimeout(() => {
        toast.classList.add('toast--removing');
        setTimeout(() => toast.remove(), 300);
    }, 4000);
}

function escapeHtml(text) {
    const div = document.createElement('div');
    div.textContent = text;
    return div.innerHTML;
}

function escapeAttr(text) {
    return text.replace(/'/g, "\\'").replace(/"/g, '\\"');
}

function delay(ms) {
    return new Promise(resolve => setTimeout(resolve, ms));
}
