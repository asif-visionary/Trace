"""FastAPI route definitions for Trace."""

from __future__ import annotations

from fastapi import APIRouter, Body, File, Form, HTTPException, Query, UploadFile
from fastapi.responses import FileResponse

from app.core.config import settings
from app.core.constants import CANONICAL_FIELDS, TASK4_CATEGORIES
from app.core.database import check_db_health
from app.schemas.investigation import (
    AISummaryResponse,
    AnalyzeRequest,
    CaseEvidenceListResponse,
    CaseOverview,
    CaseUpdateRequest,
    CommunicationsResponse,
    EvaluationMetrics,
    EvidenceCapabilitiesResponse,
    EvidenceInspectResponse,
    EvidencePreviewResponse,
    ExtractedEntity,
    FieldMappingConfig,
    FieldMappingUpdateRequest,
    FindingsResponse,
    GraphResponse,
    ReanalyzeRequest,
    ReportMetadata,
    RetrievalResponse,
    ScenarioDetail,
    ScenarioSummary,
    SingleEvidenceMappingRequest,
    ThreatIntelResponse,
    TimelineResponse,
)
from app.services import ai_summary, capabilities, enrichment, pipeline

router = APIRouter(prefix="/api", tags=["trace"])


@router.get("/health")
def health_check() -> dict[str, object]:
    """Service liveness, timezone, and database mode check (never exposes secrets)."""
    db_info = check_db_health()
    return {
        "status": "ok" if db_info.get("connected") else "degraded",
        "service": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "display_timezone": settings.DISPLAY_TIMEZONE,
        "database_connected": bool(db_info.get("connected")),
        "database_dialect": str(db_info.get("dialect", "unknown")),
        "database_mode": str(db_info.get("mode", "unknown")),
    }


@router.get("/scenarios", response_model=list[ScenarioSummary])
def list_scenarios() -> list[ScenarioSummary]:
    """List available synthetic investigation scenarios."""
    return pipeline.list_scenarios()


@router.get("/scenarios/{scenario_id}", response_model=ScenarioDetail)
def get_scenario(scenario_id: str) -> ScenarioDetail:
    """Retrieve scenario metadata and evidence inventory."""
    try:
        return pipeline.get_scenario_detail(scenario_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/scenarios/{scenario_id}/load-demo", response_model=CaseOverview)
def load_demo_scenario(scenario_id: str) -> CaseOverview:
    """Load and analyze a built-in synthetic scenario with default clock-drift settings."""
    try:
        analyzed = pipeline.analyze_scenario(scenario_id)
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/scenarios/{scenario_id}/analyze", response_model=CaseOverview)
def analyze_scenario(scenario_id: str, request: AnalyzeRequest | None = None) -> CaseOverview:
    """Run or re-run analysis on a scenario with optional clock-offset overrides."""
    try:
        override = request.clock_offsets_seconds if request else None
        analyzed = pipeline.analyze_scenario(scenario_id, clock_offsets_override=override)
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/evidence/capabilities", response_model=EvidenceCapabilitiesResponse)
def get_evidence_capabilities() -> EvidenceCapabilitiesResponse:
    """Return the central backend registry of supported, partially supported, and unsupported evidence formats."""
    return capabilities.get_evidence_capabilities()


@router.post("/evidence/inspect", response_model=EvidenceInspectResponse)
async def inspect_evidence(
    files: list[UploadFile] = File(...),
    default_category: str | None = Form(default=None),
) -> EvidenceInspectResponse:
    """Inspect uploaded evidence headers, 10-row sample, SHA-256, and suggested field mappings before ingestion."""
    if not files:
        raise HTTPException(status_code=400, detail="At least one evidence file is required for inspection.")
    previews = await pipeline.inspect_uploaded_files(files, default_category=default_category)
    return EvidenceInspectResponse(
        files=previews,
        canonical_fields=list(CANONICAL_FIELDS),
        categories=list(TASK4_CATEGORIES),
    )


@router.get("/cases", response_model=list[CaseOverview])
def list_cases() -> list[CaseOverview]:
    """List all persisted investigations from database (custom + seeded scenarios)."""
    return pipeline.list_all_cases()


@router.post("/cases", response_model=CaseOverview)
async def create_custom_case(
    title: str = Form(default="Custom Digital Forensics Investigation"),
    description: str | None = Form(default=None),
    investigation_category: str = Form(default="CUSTOM DATASET"),
    clock_offsets_json: str | None = Form(default=None),
    field_mappings_json: str | None = Form(default=None),
    file_categories_json: str | None = Form(default=None),
    whatsapp_key: str | None = Form(default=None),
    files: list[UploadFile] | None = File(default=None),
) -> CaseOverview:
    """Create a custom investigation case with metadata and optional multi-file mapped ingestion."""
    try:
        if files:
            analyzed = await pipeline.ingest_uploaded_evidence(
                files=files,
                title=title,
                description=description,
                investigation_category=investigation_category,
                clock_offsets_json=clock_offsets_json,
                field_mappings_json=field_mappings_json,
                file_categories_json=file_categories_json,
                whatsapp_key=whatsapp_key,
            )
            return analyzed.overview
        offsets = {}
        if clock_offsets_json:
            import json
            parsed = json.loads(clock_offsets_json)
            if isinstance(parsed, dict):
                offsets = {str(k): int(v) for k, v in parsed.items()}
        analyzed = pipeline.create_custom_case_shell(
            title=title,
            description=description,
            investigation_category=investigation_category,
            clock_offsets_seconds=offsets,
        )
        return analyzed.overview
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid custom case parameters: {exc}") from exc


@router.get("/cases/{case_id}", response_model=CaseOverview)
def get_case_detail(case_id: str) -> CaseOverview:
    """Get persisted investigation summary (alias for /overview)."""
    try:
        return pipeline.get_case(case_id).overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.put("/cases/{case_id}", response_model=CaseOverview)
def update_case_detail(case_id: str, request: CaseUpdateRequest) -> CaseOverview:
    """Update title, description, category, or status of a persisted investigation."""
    try:
        return pipeline.update_case_metadata(
            case_id,
            title=request.title,
            description=request.description,
            investigation_category=request.investigation_category,
            status=request.status,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/evidence/upload", response_model=CaseOverview)
async def upload_evidence(
    files: list[UploadFile] = File(...),
    case_id: str | None = Form(default=None),
    title: str | None = Form(default=None),
    description: str | None = Form(default=None),
    investigation_category: str | None = Form(default=None),
    clock_offsets_json: str | None = Form(default=None),
    field_mappings_json: str | None = Form(default=None),
    file_categories_json: str | None = Form(default=None),
    whatsapp_key: str | None = Form(default=None),
) -> CaseOverview:
    """Preserve uploaded evidence files and execute the full investigation pipeline."""
    if not files:
        raise HTTPException(status_code=400, detail="At least one evidence file is required.")
    try:
        analyzed = await pipeline.ingest_uploaded_evidence(
            files=files,
            case_id=case_id,
            title=title,
            description=description,
            investigation_category=investigation_category,
            clock_offsets_json=clock_offsets_json,
            field_mappings_json=field_mappings_json,
            file_categories_json=file_categories_json,
            whatsapp_key=whatsapp_key,
        )
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid upload parameters: {exc}") from exc


@router.post("/cases/{case_id}/evidence", response_model=CaseOverview)
async def upload_case_evidence(
    case_id: str,
    files: list[UploadFile] = File(...),
    title: str | None = Form(default=None),
    description: str | None = Form(default=None),
    investigation_category: str | None = Form(default=None),
    clock_offsets_json: str | None = Form(default=None),
    field_mappings_json: str | None = Form(default=None),
    file_categories_json: str | None = Form(default=None),
    whatsapp_key: str | None = Form(default=None),
) -> CaseOverview:
    """Upload one or more evidence files directly into an existing persisted investigation."""
    if not files:
        raise HTTPException(status_code=400, detail="At least one evidence file is required.")
    try:
        analyzed = await pipeline.ingest_uploaded_evidence(
            files=files,
            case_id=case_id,
            title=title,
            description=description,
            investigation_category=investigation_category,
            clock_offsets_json=clock_offsets_json,
            field_mappings_json=field_mappings_json,
            file_categories_json=file_categories_json,
            whatsapp_key=whatsapp_key,
        )
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=f"Invalid upload parameters: {exc}") from exc


@router.get("/cases/{case_id}/evidence", response_model=CaseEvidenceListResponse)
def get_case_evidence(case_id: str) -> CaseEvidenceListResponse:
    """List ingested evidence files, capabilities, SHA-256 digests, and statuses for a case."""
    try:
        return pipeline.list_case_evidence(case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/cases/{case_id}/evidence/{evidence_id}/mapping", response_model=CaseOverview)
def map_single_case_evidence(
    case_id: str,
    evidence_id: str,
    request: SingleEvidenceMappingRequest,
) -> CaseOverview:
    """Apply field mapping for one specific evidence artifact and optionally re-analyze."""
    try:
        analyzed = pipeline.update_single_file_mapping(
            case_id=case_id,
            evidence_identifier=evidence_id,
            mapping_config=FieldMappingConfig(
                file_name=evidence_id,
                field_map=request.field_map,
                timestamp_format=request.timestamp_format,
                timezone=request.timezone,
                evidence_category=request.evidence_category,
            ),
            reanalyze=request.reanalyze,
        )
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/cases/{case_id}/field-mapping", response_model=CaseOverview)
def apply_case_field_mapping(case_id: str, request: FieldMappingUpdateRequest) -> CaseOverview:
    """Apply or update column-to-canonical field mappings and re-analyze a custom case."""
    try:
        analyzed = pipeline.update_case_field_mappings(
            case_id=case_id,
            mapping_configs=request.mappings,
            reanalyze=request.reanalyze,
        )
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/cases/{case_id}/analyze", response_model=CaseOverview)
@router.post("/cases/{case_id}/reanalyze", response_model=CaseOverview)
def reanalyze_case_endpoint(
    case_id: str,
    request: ReanalyzeRequest | None = Body(default=None),
) -> CaseOverview:
    """Re-run forensic ingestion, correlation, timeline, and rule detection on an existing case."""
    try:
        analyzed = pipeline.reanalyze_case(
            case_id=case_id,
            clock_offsets_seconds=request.clock_offsets_seconds if request else None,
            mapping_configs=request.mappings if request else None,
        )
        return analyzed.overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.get("/cases/{case_id}/overview", response_model=CaseOverview)
def get_case_overview(case_id: str) -> CaseOverview:
    """Get case overview summary, file hashes, and primary suspect lead."""
    try:
        return pipeline.get_case(case_id).overview
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/entities", response_model=list[ExtractedEntity])
def get_case_entities(
    case_id: str,
    entity_type: str | None = Query(default=None),
) -> list[ExtractedEntity]:
    """Get extracted, normalized, deduplicated entities with source references."""
    try:
        entities = pipeline.get_case(case_id).entities
        if entity_type:
            return [e for e in entities if e.entity_type == entity_type]
        return entities
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/graph", response_model=GraphResponse)
def get_case_graph(case_id: str) -> GraphResponse:
    """Get entity correlation graph nodes and edges with reasons and source references."""
    try:
        return pipeline.get_case(case_id).graph
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/timeline", response_model=TimelineResponse)
def get_case_timeline(case_id: str) -> TimelineResponse:
    """Get chronological UTC-sorted timeline with original timestamps and Asia/Kolkata display times."""
    try:
        return pipeline.get_case(case_id).timeline
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/findings", response_model=FindingsResponse)
def get_case_findings(case_id: str) -> FindingsResponse:
    """Get rule-based suspicious findings, evidence gaps, suspect profiles, and risk score breakdown."""
    try:
        return pipeline.get_case(case_id).findings
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/evaluation", response_model=EvaluationMetrics)
def get_case_evaluation(case_id: str) -> EvaluationMetrics:
    """Get ground-truth evaluation metrics and measured execution timings."""
    try:
        return pipeline.get_case(case_id).evaluation
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/search", response_model=RetrievalResponse)
def search_case_evidence(
    case_id: str,
    q: str = Query(..., min_length=1),
    limit: int = Query(default=50, ge=1, le=200),
) -> RetrievalResponse:
    """Perform keyword and entity-backed evidence retrieval across case files."""
    try:
        return pipeline.query_case_evidence(case_id, query=q, limit=limit)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/reports", response_model=list[ReportMetadata])
def list_case_reports(case_id: str) -> list[ReportMetadata]:
    """List all persisted report metadata entries for an investigation."""
    try:
        return pipeline.list_case_reports(case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/report")
def download_case_report(case_id: str) -> FileResponse:
    """Generate and return the source-linked PDF investigation report."""
    try:
        pdf_path, _ = pipeline.generate_case_report(case_id)
        return FileResponse(
            path=pdf_path,
            media_type="application/pdf",
            filename=pdf_path.name,
        )
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/report/metadata", response_model=ReportMetadata)
def get_case_report_metadata(case_id: str) -> ReportMetadata:
    """Generate the PDF report and return report traceability metadata."""
    try:
        _, metadata = pipeline.generate_case_report(case_id)
        return metadata
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/communications", response_model=CommunicationsResponse)
def get_case_communications(case_id: str) -> CommunicationsResponse:
    """Get unified WhatsApp, SMS, Email, and Chat communication records with provenance and severity grading."""
    try:
        return pipeline.get_case_communications(case_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.get("/cases/{case_id}/evidence/{file_name}", response_model=EvidencePreviewResponse)
def get_case_evidence_preview(case_id: str, file_name: str) -> EvidencePreviewResponse:
    """Return raw lines with 1-based line numbers for an ingested evidence file."""
    try:
        return pipeline.get_evidence_preview(case_id, file_name)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/cases/{case_id}/enrich", response_model=ThreatIntelResponse)
def enrich_case_indicators(case_id: str) -> ThreatIntelResponse:
    """Optionally enrich extracted public IP indicators via cached external threat intel."""
    try:
        case = pipeline.get_case(case_id)
        return enrichment.enrich_case_ips(case_id, case.entities)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/cases/{case_id}/ai-summary", response_model=AISummaryResponse)
def draft_case_ai_summary(case_id: str) -> AISummaryResponse:
    """Generate an optional advisory AI investigator narrative using sanitized deterministic findings."""
    try:
        case = pipeline.get_case(case_id)
        return ai_summary.generate_advisory_ai_summary(case)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
