"""API router for incident analysis."""

import os
import tempfile
import logging
from fastapi import APIRouter, UploadFile, File, Form
from typing import Optional
from app.models import AnalyzeResponse
from app.services.analyzer import analyze_incident

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["Analysis"])


@router.post("/analyze", response_model=AnalyzeResponse)
async def analyze_endpoint(
    log_text: Optional[str] = Form(default=None),
    log_file: Optional[UploadFile] = File(default=None),
    screenshot: Optional[UploadFile] = File(default=None),
):
    """
    Analyze an incident from logs and/or dashboard screenshots.

    Accepts:
    - log_text: raw log text (form field)
    - log_file: uploaded log file (.log, .txt)
    - screenshot: uploaded dashboard screenshot (image)
    """
    try:
        # ── Resolve log text ──────────────────────────────────────
        actual_log_text = log_text or ""

        if log_file:
            content = await log_file.read()
            actual_log_text += "\n" + content.decode("utf-8", errors="replace")

        if not actual_log_text.strip() and not screenshot:
            return AnalyzeResponse(
                success=False,
                error="Please provide log text, a log file, or a screenshot to analyze.",
            )

        # ── Save screenshot to temp file if provided ──────────────
        screenshot_path = None
        if screenshot:
            suffix = os.path.splitext(screenshot.filename or ".png")[1]
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(await screenshot.read())
                screenshot_path = tmp.name

        # ── Run analysis pipeline ─────────────────────────────────
        report = await analyze_incident(
            log_text=actual_log_text,
            screenshot_path=screenshot_path,
        )

        # ── Cleanup temp files ────────────────────────────────────
        if screenshot_path and os.path.exists(screenshot_path):
            os.unlink(screenshot_path)

        return AnalyzeResponse(success=True, report=report)

    except Exception as e:
        logger.exception("Analysis failed")
        return AnalyzeResponse(success=False, error=str(e))
