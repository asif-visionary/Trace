"""Pydantic v2 models for the Trace API and investigation pipeline."""

from __future__ import annotations

from typing import Any
from pydantic import BaseModel, Field


class SourceReference(BaseModel):
    file_name: str
    line_number: int = Field(..., ge=1)
    line_end: int = Field(..., ge=1)
    snippet: str = ""
    location_type: str = "line"
    location_label: str | None = None


class EvidenceFileInfo(BaseModel):
    file_id: str
    file_name: str
    file_type: str
    size_bytes: int
    sha256: str
    line_count: int
    record_count: int
    parse_status: str = "ok"
    parse_warnings: list[str] = Field(default_factory=list)
    clock_offset_seconds: int = 0
    processing_time_ms: float = 0.0
    evidence_category: str = "system_log"
    domain_category: str = "CUSTOM DATASET"
    severity_grade: str = "info"
    parser_name: str = "generic_text"
    support_level: str = "FULLY SUPPORTED"
    mapping_required: bool = False
    applied_mapping: dict[str, str] = Field(default_factory=dict)
    entity_count: int = 0
    raw_metadata: dict[str, Any] = Field(default_factory=dict)


class ParsedRecord(BaseModel):
    record_id: str
    source_file: str
    line_number: int = Field(..., ge=1)
    line_end: int = Field(..., ge=1)
    raw_text: str
    timestamp_raw: str | None = None
    event_type: str = "GENERIC_EVENT"
    actor: str | None = None
    fields: dict[str, Any] = Field(default_factory=dict)


class ExtractedOccurrence(BaseModel):
    entity_type: str
    raw_value: str
    canonical_value: str
    source_ref: SourceReference
    extraction_method: str = "regex"


class ExtractedEntity(BaseModel):
    entity_id: str
    entity_type: str
    raw_values: list[str] = Field(default_factory=list)
    canonical_value: str
    display_label: str
    occurrences: int = 0
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_files: list[str] = Field(default_factory=list)
    source_refs: list[SourceReference] = Field(default_factory=list)


class GraphNode(BaseModel):
    id: str
    label: str
    entity_type: str
    risk_score: float = 0.0
    is_suspect: bool = False
    occurrence_count: int = 0
    source_files: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class GraphEdge(BaseModel):
    id: str
    source: str
    target: str
    relationship_type: str
    reason: str
    confidence: float = Field(..., ge=0.0, le=1.0)
    source_refs: list[SourceReference] = Field(default_factory=list)


class GraphResponse(BaseModel):
    case_id: str
    nodes: list[GraphNode] = Field(default_factory=list)
    edges: list[GraphEdge] = Field(default_factory=list)
    node_count: int = 0
    edge_count: int = 0


class TimelineEvent(BaseModel):
    event_id: str
    source_file: str
    line_number: int = Field(..., ge=1)
    line_end: int = Field(..., ge=1)
    event_type: str
    actor: str | None = None
    summary: str
    raw_timestamp: str
    utc_timestamp: str
    corrected_utc_timestamp: str
    display_timestamp_ist: str
    clock_offset_seconds: int = 0
    clock_corrected: bool = False
    evidence_category: str = "system_log"
    severity_grade: str = "info"
    tags: list[str] = Field(default_factory=list)
    preset_flags: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    details: dict[str, Any] = Field(default_factory=dict)


class TimelineResponse(BaseModel):
    case_id: str
    display_timezone: str = "Asia/Kolkata"
    total_events: int = 0
    clock_offsets_applied: dict[str, int] = Field(default_factory=dict)
    events: list[TimelineEvent] = Field(default_factory=list)


class Finding(BaseModel):
    finding_id: str
    rule_id: str
    title: str
    category: str
    severity: str
    risk_contribution: float = 0.0
    confidence: float = Field(..., ge=0.0, le=1.0)
    is_gap: bool = False
    description: str
    rationale: str
    entities_involved: list[str] = Field(default_factory=list)
    source_refs: list[SourceReference] = Field(default_factory=list)
    timestamp_ist: str | None = None


class RiskScoreBreakdownItem(BaseModel):
    rule_id: str
    title: str
    contribution: float
    severity: str


class SuspectProfile(BaseModel):
    suspect_id: str
    label: str
    entity_type: str
    risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: str
    linked_entities: list[str] = Field(default_factory=list)
    rationale: str
    disclaimer: str
    source_refs: list[SourceReference] = Field(default_factory=list)


class FindingsResponse(BaseModel):
    case_id: str
    overall_risk_score: float = Field(..., ge=0.0, le=100.0)
    risk_level: str
    score_breakdown: list[RiskScoreBreakdownItem] = Field(default_factory=list)
    suspect_profiles: list[SuspectProfile] = Field(default_factory=list)
    findings: list[Finding] = Field(default_factory=list)
    evidence_gaps: list[Finding] = Field(default_factory=list)


class RetrievalMatch(BaseModel):
    file_name: str
    line_number: int = Field(..., ge=1)
    snippet: str
    matched_entities: list[str] = Field(default_factory=list)
    score: float


class RetrievalResponse(BaseModel):
    case_id: str
    query: str
    total_matches: int = 0
    matches: list[RetrievalMatch] = Field(default_factory=list)


class EvaluationSampleSizes(BaseModel):
    evidence_files: int
    ground_truth_entities: int
    extracted_entities: int
    ground_truth_relationships: int
    ground_truth_ordered_events: int
    retrieval_queries: int
    findings_and_claims: int


class EvaluationMetrics(BaseModel):
    case_id: str
    scenario_id: str | None = None
    ground_truth_available: bool = False
    entity_precision: float = 0.0
    entity_recall: float = 0.0
    entity_f1: float = 0.0
    relationship_precision: float = 0.0
    relationship_recall: float = 0.0
    relationship_f1: float = 0.0
    relationship_accuracy: float = 0.0
    event_ordering_accuracy: float = 0.0
    avg_processing_time_ms_per_file: float = 0.0
    total_processing_time_ms: float = 0.0
    evidence_retrieval_pct: float = 0.0
    report_traceability_pct: float = 0.0
    sample_sizes: EvaluationSampleSizes
    methodology: dict[str, str] = Field(default_factory=dict)
    details: dict[str, Any] = Field(default_factory=dict)


class ScenarioSummary(BaseModel):
    scenario_id: str
    title: str
    subtitle: str
    description: str
    default_clock_offsets_seconds: dict[str, int] = Field(default_factory=dict)
    evidence_files: list[str] = Field(default_factory=list)
    has_ground_truth: bool = False


class ScenarioDetail(ScenarioSummary):
    files_metadata: list[dict[str, Any]] = Field(default_factory=list)


class CaseOverview(BaseModel):
    case_id: str
    scenario_id: str | None = None
    title: str
    description: str | None = None
    investigation_category: str = "CUSTOM DATASET"
    status: str = "analyzed"
    created_at_utc: str
    created_at_ist: str
    total_files: int = 0
    total_records: int = 0
    total_entities: int = 0
    total_relationships: int = 0
    total_timeline_events: int = 0
    total_findings: int = 0
    total_evidence_gaps: int = 0
    overall_risk_score: float = 0.0
    risk_level: str = "LOW"
    primary_suspect: SuspectProfile | None = None
    evidence_files: list[EvidenceFileInfo] = Field(default_factory=list)
    clock_offsets_applied: dict[str, int] = Field(default_factory=dict)
    disclaimer: str


class AnalyzeRequest(BaseModel):
    clock_offsets_seconds: dict[str, int] | None = None


class ReportMetadata(BaseModel):
    case_id: str
    report_file_name: str
    report_path: str
    generated_at_ist: str
    total_cited_items: int
    verified_cited_items: int
    traceability_pct: float


class EvidenceLine(BaseModel):
    line_number: int = Field(..., ge=1)
    text: str


class EvidencePreviewResponse(BaseModel):
    case_id: str
    file_name: str
    file_type: str
    sha256: str
    line_count: int
    clock_offset_seconds: int = 0
    lines: list[EvidenceLine] = Field(default_factory=list)


class CommunicationMessage(BaseModel):
    message_id: str
    channel: str  # whatsapp | sms | email | chat
    source_file: str
    line_number: int = Field(..., ge=1)
    line_end: int = Field(..., ge=1)
    sender: str
    recipient: str | None = None
    subject: str | None = None
    body: str
    raw_timestamp: str
    display_timestamp_ist: str
    corrected_utc_timestamp: str
    severity_grade: str = "info"
    tags: list[str] = Field(default_factory=list)
    entities: list[str] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)


class CommunicationsResponse(BaseModel):
    case_id: str
    total_messages: int = 0
    channel_counts: dict[str, int] = Field(default_factory=dict)
    flagged_count: int = 0
    messages: list[CommunicationMessage] = Field(default_factory=list)


class EvidenceCapabilityItem(BaseModel):
    capability_id: str
    evidence_category: str
    evidence_type: str
    supported_extensions: list[str] = Field(default_factory=list)
    parser_used: str
    support_level: str  # FULLY SUPPORTED | PARTIALLY SUPPORTED | NOT SUPPORTED
    extractable_information: list[str] = Field(default_factory=list)
    known_limitations: list[str] = Field(default_factory=list)
    manual_mapping_required: bool = False
    additional_software_required: str | None = None


class EvidenceCapabilitiesResponse(BaseModel):
    categories: list[str] = Field(default_factory=list)
    support_levels: list[str] = Field(default_factory=list)
    supported_extensions: list[str] = Field(default_factory=list)
    canonical_fields: list[str] = Field(default_factory=list)
    ocr_engine_available: bool = False
    max_upload_bytes: int
    capabilities: list[EvidenceCapabilityItem] = Field(default_factory=list)


class FieldMappingConfig(BaseModel):
    file_name: str
    field_map: dict[str, str] = Field(default_factory=dict)
    timestamp_format: str | None = None
    timezone: str = "UTC"
    evidence_category: str | None = None


class InspectFilePreview(BaseModel):
    file_name: str
    file_type: str
    size_bytes: int
    sha256: str
    detected_category: str
    support_level: str
    parser_name: str
    is_supported: bool = True
    mapping_required: bool = False
    warnings: list[str] = Field(default_factory=list)
    headers: list[str] = Field(default_factory=list)
    sample_rows: list[dict[str, Any]] = Field(default_factory=list)
    suggested_mappings: dict[str, str] = Field(default_factory=dict)
    metadata: dict[str, Any] = Field(default_factory=dict)


class EvidenceInspectResponse(BaseModel):
    files: list[InspectFilePreview] = Field(default_factory=list)
    canonical_fields: list[str] = Field(default_factory=list)
    categories: list[str] = Field(default_factory=list)


class CaseEvidenceListResponse(BaseModel):
    case_id: str
    investigation_category: str = "CUSTOM DATASET"
    evidence_files: list[EvidenceFileInfo] = Field(default_factory=list)


class FieldMappingUpdateRequest(BaseModel):
    mappings: list[FieldMappingConfig] = Field(default_factory=list)
    reanalyze: bool = True


class ReanalyzeRequest(BaseModel):
    clock_offsets_seconds: dict[str, int] | None = None
    mappings: list[FieldMappingConfig] | None = None


class CaseUpdateRequest(BaseModel):
    title: str | None = None
    description: str | None = None
    investigation_category: str | None = None
    status: str | None = None


class SingleEvidenceMappingRequest(BaseModel):
    field_map: dict[str, str] = Field(default_factory=dict)
    timestamp_format: str | None = None
    timezone: str = "UTC"
    evidence_category: str | None = None
    reanalyze: bool = True


class ThreatIntelItem(BaseModel):
    indicator: str
    indicator_type: str = "ip"
    status: str  # reserved_offline | enriched | unconfigured | error
    is_public_routable: bool = False
    cached: bool = False
    fetched_at_utc: str | None = None
    sources: list[str] = Field(default_factory=list)
    asn: str | None = None
    as_name: str | None = None
    country: str | None = None
    abuse_confidence_score: int | None = None
    total_reports: int | None = None
    notes: str = ""


class ThreatIntelResponse(BaseModel):
    case_id: str
    providers_configured: list[str] = Field(default_factory=list)
    total_indicators: int = 0
    public_queried: int = 0
    reserved_skipped: int = 0
    items: list[ThreatIntelItem] = Field(default_factory=list)
    disclaimer: str = (
        "Public indicator enrichment only. Private, loopback, and RFC 5737 test IPs are never queried externally."
    )


class AISummaryResponse(BaseModel):
    case_id: str
    available: bool = False
    provider: str = "Groq (Advisory Only)"
    model: str | None = None
    generated_at_utc: str
    summary_markdown: str
    disclaimer: str = (
        "Advisory AI Narrative — Observed evidence records, SHA-256 provenance, and deterministic rules "
        "take precedence. AI text must never be treated as proof of identity or guilt."
    )
