"""Incident Analyzer — orchestrates the full multimodal RAG pipeline."""

import logging
from typing import Optional
from app.services.log_parser import parse_logs
from app.services.embeddings import get_text_embedder, get_image_embedder
from app.services.retriever import retrieve_context_for_signals, retrieve_context
from app.services.llm import build_prompt, diagnose_with_llm, fallback_diagnosis
from app.models import IncidentReport, RetrievedContext, Severity
from app.config import settings

logger = logging.getLogger(__name__)


async def analyze_incident(
    log_text: Optional[str] = None,
    screenshot_path: Optional[str] = None,
) -> IncidentReport:
    """
    Full incident analysis pipeline:
    1. Parse logs → extract key signals
    2. Embed log text → retrieve relevant docs from vector DB
    3. If screenshot → generate CLIP embedding + description
    4. Build prompt with logs + context + image info
    5. Call LLM (or fallback) → return structured IncidentReport
    """
    key_signals = []
    log_summary = ""
    severity = "medium"
    image_description = None
    error_lines_text = ""

    # ── Step 1: Parse logs ────────────────────────────────────────
    if log_text and log_text.strip():
        parsed = parse_logs(log_text)
        key_signals = parsed.key_signals
        log_summary = parsed.summary
        severity = parsed.detected_severity
        error_lines_text = "\n".join(parsed.error_lines[:20])
        logger.info(f"Parsed logs: {parsed.line_count} lines, {len(parsed.error_lines)} errors, severity={severity}")
    else:
        log_text = ""

    # ── Step 2: Retrieve relevant context ─────────────────────────
    context_docs = []
    try:
        if key_signals:
            context_docs = retrieve_context_for_signals(key_signals, top_k=5)
        elif log_text:
            context_docs = retrieve_context(log_text[:500], top_k=5)
        logger.info(f"Retrieved {len(context_docs)} context documents")
    except Exception as e:
        logger.warning(f"Context retrieval failed (Qdrant may be unavailable): {e}")

    # ── Step 3: Process screenshot if provided ────────────────────
    if screenshot_path:
        try:
            image_embedder = get_image_embedder(settings.clip_model)
            image_description = image_embedder.describe_image(screenshot_path)
            logger.info(f"Image analysis: {image_description}")
        except Exception as e:
            logger.warning(f"Image processing failed: {e}")
            image_description = "Image analysis failed — could not process the uploaded screenshot."

    # ── Step 4: Build prompt ──────────────────────────────────────
    prompt = build_prompt(
        logs=error_lines_text if error_lines_text else log_text[:2000],
        log_summary=log_summary,
        context_docs=context_docs,
        image_description=image_description,
    )

    # ── Step 5: Get diagnosis ─────────────────────────────────────
    diagnosis = await diagnose_with_llm(prompt)

    if diagnosis is None:
        # Fallback to heuristic analysis
        diagnosis = fallback_diagnosis(log_text, key_signals, severity)
        logger.info("Using fallback heuristic diagnosis")

    # ── Build the structured report ───────────────────────────────
    retrieved_ctx = [
        RetrievedContext(
            title=doc.get("title", ""),
            content=doc.get("content", "")[:300],
            doc_type=doc.get("doc_type", "general"),
            relevance_score=doc.get("score", 0.0),
        )
        for doc in context_docs
    ]

    # Map severity string to enum
    sev_str = diagnosis.get("severity", severity).lower()
    try:
        sev_enum = Severity(sev_str)
    except ValueError:
        sev_enum = Severity.MEDIUM

    report = IncidentReport(
        root_cause=diagnosis.get("root_cause", "Unable to determine"),
        severity=sev_enum,
        confidence=float(diagnosis.get("confidence", 0.5)),
        debugging_commands=diagnosis.get("debugging_commands", []),
        remediation_steps=diagnosis.get("remediation_steps", []),
        key_signals=key_signals,
        retrieved_context=retrieved_ctx,
        image_analysis=image_description,
        summary=diagnosis.get("summary", ""),
    )

    logger.info(f"Analysis complete: severity={report.severity}, confidence={report.confidence}")
    return report
