"""Pydantic models for request/response schemas."""

from pydantic import BaseModel, Field
from typing import Optional
from enum import Enum


class Severity(str, Enum):
    """Incident severity levels."""
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class DocType(str, Enum):
    """Document types for the knowledge base."""
    RUNBOOK = "runbook"
    ARCHITECTURE = "architecture"
    LOG_PATTERN = "log_pattern"
    TROUBLESHOOTING = "troubleshooting"
    GENERAL = "general"


# ─── Request Models ───────────────────────────────────────────────

class DocumentIngest(BaseModel):
    """Request to ingest a document into the knowledge base."""
    title: str = Field(..., description="Document title", min_length=1, max_length=200)
    content: str = Field(..., description="Document content", min_length=10)
    doc_type: DocType = Field(default=DocType.GENERAL, description="Document type")


# ─── Response Models ──────────────────────────────────────────────

class RetrievedContext(BaseModel):
    """A single piece of retrieved context from the vector database."""
    title: str
    content: str
    doc_type: str
    relevance_score: float


class IncidentReport(BaseModel):
    """Structured incident analysis report."""
    root_cause: str = Field(..., description="Hypothesized root cause")
    severity: Severity = Field(..., description="Assessed severity level")
    confidence: float = Field(..., ge=0.0, le=1.0, description="Confidence score 0-1")
    debugging_commands: list[str] = Field(default_factory=list, description="Suggested debugging commands")
    remediation_steps: list[str] = Field(default_factory=list, description="Step-by-step remediation")
    key_signals: list[str] = Field(default_factory=list, description="Key signals extracted from logs")
    retrieved_context: list[RetrievedContext] = Field(default_factory=list, description="Retrieved docs")
    image_analysis: Optional[str] = Field(default=None, description="Image analysis summary")
    summary: str = Field(default="", description="Human-readable summary")


class HealthResponse(BaseModel):
    """Health check response."""
    status: str
    qdrant_connected: bool
    models_loaded: bool
    openai_configured: bool


class DocumentResponse(BaseModel):
    """Response for a stored document."""
    id: str
    title: str
    doc_type: str
    content_preview: str


class IngestResponse(BaseModel):
    """Response after ingesting a document."""
    success: bool
    document_id: str
    message: str


class AnalyzeResponse(BaseModel):
    """Top-level analysis response."""
    success: bool
    report: Optional[IncidentReport] = None
    error: Optional[str] = None
