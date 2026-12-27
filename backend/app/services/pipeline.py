"""Unified investigation pipeline orchestrator backed by SQL database + permanent evidence storage."""

from __future__ import annotations

import json
import tempfile
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

from fastapi import UploadFile

from app.core.config import settings
from app.core.constants import LEGAL_DISCLAIMER, SCENARIO_CATALOG
from app.core.database import init_db
from app.repositories import investigation_repo
from app.schemas.investigation import (
    CaseEvidenceListResponse,
    CaseOverview,
    CommunicationMessage,
    CommunicationsResponse,
    EvaluationMetrics,
    EvidenceLine,
    EvidencePreviewResponse,
    ExtractedEntity,
    ExtractedOccurrence,
    FieldMappingConfig,
    FindingsResponse,
    GraphResponse,
    InspectFilePreview,
    ReportMetadata,
    RetrievalResponse,
    ScenarioDetail,
    ScenarioSummary,
    TimelineResponse,
)
from app.services import seed, storage
from app.services.correlation import build_correlation_graph, identify_suspect_profiles
from app.services.detection import detect_findings_and_gaps
from app.services.evaluation import evaluate_case, load_ground_truth
from app.services.extraction import extract_entities
from app.services.ingestion import IngestedFile, ingest_directory, inspect_uploaded_bytes
from app.services.integrity import compute_sha256_file, sanitize_filename
from app.services.normalisation import normalise_and_deduplicate
from app.services.reporting import generate_pdf_report
from app.services.retrieval import search_evidence
from app.services.timeline import build_timeline, format_ist_display, format_utc_iso


@dataclass
class AnalyzedCase:
    case_id: str
    overview: CaseOverview
    ingested_files: list[IngestedFile]
    occurrences: list[ExtractedOccurrence]
    entities: list[ExtractedEntity]
    graph: GraphResponse
    timeline: TimelineResponse
    findings: FindingsResponse
    evaluation: EvaluationMetrics
    evidence_dir: Path | None = None
    mappings: dict[str, FieldMappingConfig] | None = None
    category_overrides: dict[str, str] | None = None
    report_path: Path | None = None
    report_metadata: ReportMetadata | None = None


def _bundle_to_analyzed_case(case_id: str, bundle: dict) -> AnalyzedCase:
    return AnalyzedCase(
        case_id=case_id,
        overview=bundle["overview"],
        ingested_files=bundle["ingested_files"],
        occurrences=bundle["occurrences"],
        entities=bundle["entities"],
        graph=bundle["graph"],
        timeline=bundle["timeline"],
        findings=bundle["findings"],
        evaluation=bundle["evaluation"],
        evidence_dir=None,
        mappings=bundle["mappings"],
        category_overrides=bundle["category_overrides"],
        report_path=bundle["report_path"],
        report_metadata=bundle["report_metadata"],
    )


def get_scenario_dir(scenario_id: str) -> Path:
    if scenario_id == "scenario_a":
        return settings.SCENARIO_A_DIR
    if scenario_id == "scenario_b":
        return settings.SCENARIO_B_DIR
    raise KeyError(f"Unknown scenario_id: {scenario_id}")


def list_scenarios() -> list[ScenarioSummary]:
    summaries: list[ScenarioSummary] = []
    for sid, meta in SCENARIO_CATALOG.items():
        sdir = get_scenario_dir(sid)
        summaries.append(
            ScenarioSummary(
                scenario_id=sid,
                title=str(meta["title"]),
                subtitle=str(meta["subtitle"]),
                description=str(meta["description"]),
                default_clock_offsets_seconds=dict(meta["default_clock_offsets_seconds"]),  # type: ignore[arg-type]
                evidence_files=list(meta["evidence_files"]),  # type: ignore[arg-type]
                has_ground_truth=(sdir / "ground_truth.json").exists(),
            )
        )
    return summaries


def get_scenario_detail(scenario_id: str) -> ScenarioDetail:
    if scenario_id not in SCENARIO_CATALOG:
        raise KeyError(f"Unknown scenario_id: {scenario_id}")
    meta = SCENARIO_CATALOG[scenario_id]
    sdir = get_scenario_dir(scenario_id)
    files_metadata = []
    for fname in meta["evidence_files"]:  # type: ignore[attr-defined]
        fpath = sdir / str(fname)
        if fpath.exists():
            files_metadata.append(
                {
                    "file_name": fpath.name,
                    "size_bytes": fpath.stat().st_size,
                    "sha256": compute_sha256_file(fpath),
                    "line_count": len(fpath.read_text(encoding="utf-8", errors="replace").splitlines()),
                }
            )
    return ScenarioDetail(
        scenario_id=scenario_id,
        title=str(meta["title"]),
        subtitle=str(meta["subtitle"]),
        description=str(meta["description"]),
        default_clock_offsets_seconds=dict(meta["default_clock_offsets_seconds"]),  # type: ignore[arg-type]
        evidence_files=list(meta["evidence_files"]),  # type: ignore[arg-type]
        has_ground_truth=(sdir / "ground_truth.json").exists(),
        files_metadata=files_metadata,
    )


def run_investigation_on_directory(
    case_id: str,
    evidence_dir: Path,
    title: str,
    scenario_id: str | None = None,
    clock_offsets_seconds: dict[str, int] | None = None,
    ground_truth: dict | None = None,
    description: str | None = None,
    investigation_category: str = "CUSTOM DATASET",
    mappings: dict[str, FieldMappingConfig] | None = None,
    category_overrides: dict[str, str] | None = None,
    include_unsupported: bool = False,
    *,
    whatsapp_key: str | None = None,
    audit_action: str = "ANALYSIS_COMPLETED",
    audit_details: dict | None = None,
) -> AnalyzedCase:
    """Execute the full end-to-end deterministic forensic pipeline and persist to database + storage."""
    init_db()
    pipeline_start_ns = time.perf_counter_ns()

    ingested_files = ingest_directory(
        evidence_dir,
        clock_offsets=clock_offsets_seconds or {},
        ignore_files={"ground_truth.json", "case_meta.json"},
        mappings=mappings,
        category_overrides=category_overrides,
        include_unsupported=include_unsupported,
        case_id=case_id,
        whatsapp_key=whatsapp_key,
    )

    raw_bytes_by_file: dict[str, bytes] = {}
    for ingested in ingested_files:
        fpath = evidence_dir / ingested.info.file_name
        if fpath.is_file():
            raw_bytes_by_file[ingested.info.file_name] = fpath.read_bytes()

    occurrences = extract_entities(ingested_files)
    entities = normalise_and_deduplicate(occurrences)

    timeline_events, offsets_applied = build_timeline(ingested_files, occurrences)
    nx_graph, graph_response = build_correlation_graph(
        case_id=case_id,
        ingested_files=ingested_files,
        entities=entities,
        occurrences=occurrences,
    )

    findings, evidence_gaps, overall_risk_score, risk_level, score_breakdown = detect_findings_and_gaps(
        ingested_files=ingested_files,
        entities=entities,
        occurrences=occurrences,
        timeline_events=timeline_events,
    )

    severity_rank = {"critical": 4, "high": 3, "medium": 2, "low": 1, "info": 0}
    line_max_sev: dict[tuple[str, int], str] = {}
    file_max_sev: dict[str, str] = {}
    for item in findings + evidence_gaps:
        for ref in item.source_refs:
            for ln in range(ref.line_number, ref.line_end + 1):
                cur = line_max_sev.get((ref.file_name, ln), "info")
                if severity_rank.get(item.severity, 0) > severity_rank.get(cur, 0):
                    line_max_sev[(ref.file_name, ln)] = item.severity
            cur_f = file_max_sev.get(ref.file_name, "info")
            if severity_rank.get(item.severity, 0) > severity_rank.get(cur_f, 0):
                file_max_sev[ref.file_name] = item.severity

    file_primary_cat: dict[str, str] = {}
    for ev in timeline_events:
        file_primary_cat.setdefault(ev.source_file, ev.evidence_category)
        cited_sev = "info"
        for ln in range(ev.line_number, ev.line_end + 1):
            candidate = line_max_sev.get((ev.source_file, ln), "info")
            if severity_rank.get(candidate, 0) > severity_rank.get(cited_sev, 0):
                cited_sev = candidate
        if severity_rank.get(cited_sev, 0) > severity_rank.get(ev.severity_grade, 0):
            ev.severity_grade = cited_sev
        if ev.severity_grade in {"critical", "high"} and "suspicious-all" not in ev.preset_flags:
            ev.preset_flags.append("suspicious-all")
            if ev.evidence_category == "whatsapp" and "whatsapp-flagged" not in ev.preset_flags:
                ev.preset_flags.append("whatsapp-flagged")
            elif ev.evidence_category == "sms" and "sms-flagged" not in ev.preset_flags:
                ev.preset_flags.append("sms-flagged")
            elif ev.evidence_category == "email" and "email-flagged" not in ev.preset_flags:
                ev.preset_flags.append("email-flagged")
            ev.preset_flags.sort()
        cur_f = file_max_sev.get(ev.source_file, "info")
        if severity_rank.get(ev.severity_grade, 0) > severity_rank.get(cur_f, 0):
            file_max_sev[ev.source_file] = ev.severity_grade

    suspect_profiles, updated_nodes = identify_suspect_profiles(
        graph=nx_graph,
        entities=entities,
        findings=findings + evidence_gaps,
        overall_risk_score=overall_risk_score,
    )
    graph_response.nodes = updated_nodes

    total_processing_time_ms = (time.perf_counter_ns() - pipeline_start_ns) / 1_000_000.0

    evaluation = evaluate_case(
        case_id=case_id,
        scenario_id=scenario_id,
        ground_truth=ground_truth,
        ingested_files=ingested_files,
        entities=entities,
        occurrences=occurrences,
        graph=graph_response,
        timeline_events=timeline_events,
        findings=findings,
        evidence_gaps=evidence_gaps,
        total_processing_time_ms=total_processing_time_ms,
    )

    now_utc = datetime.now(timezone.utc)
    file_infos = [f.info for f in ingested_files]
    entities_per_file: dict[str, int] = {}
    for ent in entities:
        for sf in ent.source_files:
            entities_per_file[sf] = entities_per_file.get(sf, 0) + 1
    for fi in file_infos:
        lower_fn = fi.file_name.lower()
        default_cat = (
            "email"
            if fi.file_type in {"eml", "mbox"} or "email" in lower_fn
            else "whatsapp"
            if "whatsapp" in lower_fn or fi.file_type in {"crypt12", "crypt14", "crypt15"}
            else "sms"
            if fi.file_type == "xml" or "sms" in lower_fn
            else "auth_vpn"
            if "vpn" in lower_fn
            else "endpoint_ad"
            if "active_directory" in lower_fn
            else "network_firewall"
            if "firewall" in lower_fn or fi.file_type in {"pcap", "pcapng"}
            else "document"
            if fi.file_type in {"pdf", "docx", "xlsx"}
            else "cloud_storage"
            if fi.file_type == "json" or "cloud" in lower_fn
            else "financial"
            if "bank" in lower_fn or "transaction" in lower_fn
            else "web_access"
            if "web" in lower_fn
            else "device_triage"
            if "device" in lower_fn or fi.file_type in {"sqlite", "db", "jpg", "jpeg", "png"}
            else "system_log"
        )
        fi.evidence_category = file_primary_cat.get(fi.file_name, default_cat)
        fi.severity_grade = file_max_sev.get(fi.file_name, "info")
        fi.entity_count = entities_per_file.get(fi.file_name, 0)
    total_records = sum(fi.record_count for fi in file_infos)

    has_any_valid = any(
        fi.parse_status in {"ok", "partial"} and (fi.record_count > 0 or fi.entity_count > 0 or fi.file_type in {"crypt12", "crypt14", "crypt15"})
        for fi in file_infos
    )
    case_status = "analyzed" if has_any_valid or not file_infos else "error"

    overview = CaseOverview(
        case_id=case_id,
        scenario_id=scenario_id,
        title=title,
        description=description,
        investigation_category=investigation_category if not scenario_id else ("EMAIL" if scenario_id == "scenario_a" else "NETWORK"),
        status=case_status,
        created_at_utc=format_utc_iso(now_utc),
        created_at_ist=format_ist_display(now_utc),
        total_files=len(file_infos),
        total_records=total_records,
        total_entities=len(entities),
        total_relationships=graph_response.edge_count,
        total_timeline_events=len(timeline_events),
        total_findings=len(findings),
        total_evidence_gaps=len(evidence_gaps),
        overall_risk_score=overall_risk_score,
        risk_level=risk_level,
        primary_suspect=suspect_profiles[0] if suspect_profiles else None,
        evidence_files=file_infos,
        clock_offsets_applied=offsets_applied,
        disclaimer=LEGAL_DISCLAIMER,
    )

    timeline_resp = TimelineResponse(
        case_id=case_id,
        display_timezone=settings.DISPLAY_TIMEZONE,
        total_events=len(timeline_events),
        clock_offsets_applied=offsets_applied,
        events=timeline_events,
    )
    findings_resp = FindingsResponse(
        case_id=case_id,
        overall_risk_score=overall_risk_score,
        risk_level=risk_level,
        score_breakdown=score_breakdown,
        suspect_profiles=suspect_profiles,
        findings=findings,
        evidence_gaps=evidence_gaps,
    )

    investigation_repo.save_analyzed_case(
        case_id=case_id,
        overview=overview,
        ingested_files=ingested_files,
        raw_bytes_by_file=raw_bytes_by_file,
        occurrences=occurrences,
        entities=entities,
        graph=graph_response,
        timeline=timeline_resp,
        findings=findings_resp,
        evaluation=evaluation,
        mappings=mappings or {},
        category_overrides=category_overrides or {},
        ground_truth=ground_truth,
        audit_action=audit_action,
        audit_details=audit_details,
    )

    return AnalyzedCase(
        case_id=case_id,
        overview=overview,
        ingested_files=ingested_files,
        occurrences=occurrences,
        entities=entities,
        graph=graph_response,
        timeline=timeline_resp,
        findings=findings_resp,
        evaluation=evaluation,
        evidence_dir=None,
        mappings=mappings or {},
        category_overrides=category_overrides or {},
    )


def analyze_scenario(
    scenario_id: str,
    clock_offsets_override: dict[str, int] | None = None,
) -> AnalyzedCase:
    """Idempotently load or re-analyze one of the built-in synthetic scenarios via unified DB pipeline."""
    init_db()
    if scenario_id not in SCENARIO_CATALOG:
        raise KeyError(f"Unknown scenario_id: {scenario_id}")
    result = seed.ensure_scenario_seeded(
        scenario_id,
        clock_offsets_override=clock_offsets_override,
        force=clock_offsets_override is not None,
    )
    if isinstance(result, dict):
        return _bundle_to_analyzed_case(scenario_id, result)
    return result


def create_custom_case_shell(
    title: str,
    description: str | None = None,
    investigation_category: str = "CUSTOM DATASET",
    clock_offsets_seconds: dict[str, int] | None = None,
) -> AnalyzedCase:
    """Create a persistent custom investigation case container in PostgreSQL/DB ready for evidence upload."""
    init_db()
    case_id = f"case-{uuid.uuid4().hex[:8]}"
    with tempfile.TemporaryDirectory() as empty_dir:
        return run_investigation_on_directory(
            case_id=case_id,
            evidence_dir=Path(empty_dir),
            title=title or f"Custom Investigation ({case_id})",
            description=description,
            investigation_category=investigation_category or "CUSTOM DATASET",
            scenario_id=None,
            clock_offsets_seconds=clock_offsets_seconds or {},
            ground_truth=None,
            include_unsupported=True,
            audit_action="CASE_CREATED",
            audit_details={"empty_shell": True},
        )


def list_all_cases() -> list[CaseOverview]:
    """List all persisted investigations from database (custom + seeded scenarios)."""
    init_db()
    return investigation_repo.list_investigations()


def update_case_metadata(
    case_id: str,
    *,
    title: str | None = None,
    description: str | None = None,
    investigation_category: str | None = None,
    status: str | None = None,
) -> CaseOverview:
    init_db()
    return investigation_repo.update_investigation_metadata(
        case_id,
        title=title,
        description=description,
        investigation_category=investigation_category,
        status=status,
    )


async def inspect_uploaded_files(
    files: list[UploadFile],
    default_category: str | None = None,
) -> list[InspectFilePreview]:
    """Inspect multiple uploaded files without modifying any active investigation case."""
    previews: list[InspectFilePreview] = []
    for upload in files:
        raw_bytes = await upload.read()
        fname = upload.filename or "evidence.txt"
        previews.append(inspect_uploaded_bytes(fname, raw_bytes, category_override=default_category))
    return previews


async def ingest_uploaded_evidence(
    files: list[UploadFile],
    title: str | None = None,
    clock_offsets_json: str | None = None,
    case_id: str | None = None,
    description: str | None = None,
    investigation_category: str | None = None,
    field_mappings_json: str | None = None,
    file_categories_json: str | None = None,
    whatsapp_key: str | None = None,
) -> AnalyzedCase:
    """
    Preserve original uploaded evidence bytes in permanent storage before parsing,
    merge safely with any existing stored evidence for the case, and persist to DB.
    """
    init_db()
    existing_bundle = investigation_repo.get_persisted_case_bundle(case_id) if case_id else None
    resolved_case_id = case_id if existing_bundle else (case_id if case_id and case_id.startswith("case-") else f"case-{uuid.uuid4().hex[:8]}")
    if case_id and not existing_bundle and case_id not in SCENARIO_CATALOG:
        raise KeyError(f"Case not found: {case_id}")

    existing_ov: CaseOverview | None = existing_bundle["overview"] if existing_bundle else None
    clock_offsets: dict[str, int] = dict(existing_ov.clock_offsets_applied) if existing_ov else {}
    if clock_offsets_json:
        parsed_offsets = json.loads(clock_offsets_json)
        if not isinstance(parsed_offsets, dict):
            raise ValueError("clock_offsets_json must be a JSON object.")
        clock_offsets.update({str(k): int(v) for k, v in parsed_offsets.items()})

    mappings: dict[str, FieldMappingConfig] = dict(existing_bundle["mappings"]) if existing_bundle else {}
    if field_mappings_json:
        parsed_maps = json.loads(field_mappings_json)
        if isinstance(parsed_maps, list):
            for entry in parsed_maps:
                cfg = FieldMappingConfig.model_validate(entry)
                mappings[cfg.file_name] = cfg
        elif isinstance(parsed_maps, dict):
            for fname, entry in parsed_maps.items():
                if isinstance(entry, dict) and "field_map" in entry:
                    cfg = FieldMappingConfig.model_validate({"file_name": fname, **entry})
                else:
                    cfg = FieldMappingConfig(file_name=fname, field_map=entry)
                mappings[fname] = cfg

    category_overrides: dict[str, str] = dict(existing_bundle["category_overrides"]) if existing_bundle else {}
    if file_categories_json:
        parsed_cats = json.loads(file_categories_json)
        if isinstance(parsed_cats, dict):
            category_overrides.update({str(k): str(v) for k, v in parsed_cats.items()})

    resolved_title = title or (existing_ov.title if existing_ov else f"Uploaded Evidence Investigation ({resolved_case_id})")
    resolved_desc = description if description is not None else (existing_ov.description if existing_ov else None)
    resolved_inv_cat = investigation_category or (existing_ov.investigation_category if existing_ov else "CUSTOM DATASET")

    with tempfile.TemporaryDirectory() as run_tmp:
        run_dir = Path(run_tmp)

        # Hydrate previously preserved evidence files for this investigation
        if existing_bundle:
            for ev_row, stored_bytes in investigation_repo.get_stored_evidence_artifacts(resolved_case_id):
                safe_name = sanitize_filename(ev_row.file_name)
                (run_dir / safe_name).write_bytes(stored_bytes)

        # Preserve newly uploaded files BEFORE parsing
        for upload in files:
            raw_bytes = await upload.read()
            safe_name = sanitize_filename(upload.filename or "evidence.txt")
            storage.preserve_original_evidence(
                case_id=resolved_case_id,
                original_filename=safe_name,
                raw_bytes=raw_bytes,
            )
            (run_dir / safe_name).write_bytes(raw_bytes)

        analyzed = run_investigation_on_directory(
            case_id=resolved_case_id,
            evidence_dir=run_dir,
            title=resolved_title,
            description=resolved_desc,
            investigation_category=resolved_inv_cat,
            scenario_id=existing_ov.scenario_id if existing_ov else None,
            clock_offsets_seconds=clock_offsets,
            ground_truth=existing_bundle.get("ground_truth") if existing_bundle else None,
            mappings=mappings,
            category_overrides=category_overrides,
            include_unsupported=True,
            whatsapp_key=whatsapp_key,
            audit_action="EVIDENCE_UPLOADED",
            audit_details={"uploaded_count": len(files)},
        )

    file_infos = analyzed.overview.evidence_files
    if file_infos and all(
        fi.parse_status in {"error", "rejected"} and fi.record_count == 0
        for fi in file_infos
    ):
        err_msgs = "; ".join(
            f"{fi.file_name}: {fi.parse_warnings[0] if fi.parse_warnings else fi.parse_status}"
            for fi in file_infos
        )
        raise ValueError(f"No supported evidence records could be extracted ({err_msgs})")

    return analyzed


def list_case_evidence(case_id: str) -> CaseEvidenceListResponse:
    """Return all evidence files ingested for a case with capabilities, SHA-256, and statuses."""
    case = get_case(case_id)
    return CaseEvidenceListResponse(
        case_id=case.case_id,
        investigation_category=case.overview.investigation_category,
        evidence_files=case.overview.evidence_files,
    )


def update_case_field_mappings(
    case_id: str,
    mapping_configs: list[FieldMappingConfig],
    reanalyze: bool = True,
) -> AnalyzedCase:
    """Persist updated field mappings for an investigation and re-analyze from permanent storage."""
    case = get_case(case_id)
    if case.overview.scenario_id:
        return analyze_scenario(case.overview.scenario_id, clock_offsets_override=case.overview.clock_offsets_applied)

    updated_mappings = dict(case.mappings or {})
    updated_cats = dict(case.category_overrides or {})
    for cfg in mapping_configs:
        updated_mappings[cfg.file_name] = cfg
        if cfg.evidence_category:
            updated_cats[cfg.file_name] = cfg.evidence_category

    case.mappings = updated_mappings
    case.category_overrides = updated_cats

    if not reanalyze:
        investigation_repo.record_audit_event(
            "MAPPING_UPDATED",
            case_id=case_id,
            details={"files": [c.file_name for c in mapping_configs]},
        )
        return case

    return reanalyze_case(
        case_id=case_id,
        clock_offsets_seconds=case.overview.clock_offsets_applied,
        mapping_configs=list(updated_mappings.values()),
    )


def update_single_file_mapping(
    case_id: str,
    evidence_identifier: str,
    mapping_config: FieldMappingConfig,
    reanalyze: bool = True,
) -> AnalyzedCase:
    """Resolve evidence_id (file_id, UUID, or filename) and apply field mapping."""
    case = get_case(case_id)
    matched = next(
        (
            fi
            for fi in case.overview.evidence_files
            if fi.file_id == evidence_identifier or fi.file_name == evidence_identifier
        ),
        None,
    )
    if matched is None:
        # Also check DB UUID
        artifacts = investigation_repo.get_stored_evidence_artifacts(case_id)
        for ev_row, _ in artifacts:
            if str(ev_row.id) == evidence_identifier or ev_row.file_id == evidence_identifier or ev_row.file_name == evidence_identifier:
                matched = next(
                    (fi for fi in case.overview.evidence_files if fi.file_name == ev_row.file_name),
                    None,
                )
                break
    if matched is None:
        raise KeyError(f"Evidence '{evidence_identifier}' not found in case '{case_id}'.")

    cfg = FieldMappingConfig(
        file_name=matched.file_name,
        field_map=mapping_config.field_map,
        timestamp_format=mapping_config.timestamp_format,
        timezone=mapping_config.timezone,
        evidence_category=mapping_config.evidence_category,
    )
    return update_case_field_mappings(case_id, [cfg], reanalyze=reanalyze)


def reanalyze_case(
    case_id: str,
    clock_offsets_seconds: dict[str, int] | None = None,
    mapping_configs: list[FieldMappingConfig] | None = None,
) -> AnalyzedCase:
    """Re-run forensic ingestion, correlation, timeline, and rule detection from persistent storage."""
    init_db()
    bundle = investigation_repo.get_persisted_case_bundle(case_id)
    if bundle is None and case_id in SCENARIO_CATALOG:
        return analyze_scenario(case_id, clock_offsets_override=clock_offsets_seconds)
    if bundle is None:
        raise KeyError(f"Case not found: {case_id}")

    ov: CaseOverview = bundle["overview"]
    if ov.scenario_id:
        offsets = clock_offsets_seconds if clock_offsets_seconds is not None else ov.clock_offsets_applied
        return analyze_scenario(ov.scenario_id, clock_offsets_override=offsets)

    mappings = dict(bundle["mappings"] or {})
    cat_overrides = dict(bundle["category_overrides"] or {})
    for cfg in mapping_configs or []:
        mappings[cfg.file_name] = cfg
        if cfg.evidence_category:
            cat_overrides[cfg.file_name] = cfg.evidence_category

    offsets = clock_offsets_seconds if clock_offsets_seconds is not None else ov.clock_offsets_applied

    with tempfile.TemporaryDirectory() as run_tmp:
        run_dir = Path(run_tmp)
        for ev_row, stored_bytes in investigation_repo.get_stored_evidence_artifacts(case_id):
            (run_dir / sanitize_filename(ev_row.file_name)).write_bytes(stored_bytes)

        return run_investigation_on_directory(
            case_id=ov.case_id,
            evidence_dir=run_dir,
            title=ov.title,
            description=ov.description,
            investigation_category=ov.investigation_category,
            scenario_id=None,
            clock_offsets_seconds=offsets,
            ground_truth=bundle.get("ground_truth"),
            mappings=mappings,
            category_overrides=cat_overrides,
            include_unsupported=True,
            audit_action="REANALYSIS_COMPLETED",
        )


def get_case(case_id: str) -> AnalyzedCase:
    """Retrieve a persisted case from SQL database, auto-seeding built-in scenarios cleanly."""
    init_db()
    bundle = investigation_repo.get_persisted_case_bundle(case_id)
    if bundle is not None:
        return _bundle_to_analyzed_case(case_id, bundle)
    if case_id in SCENARIO_CATALOG:
        return analyze_scenario(case_id)
    raise KeyError(f"Case not found: {case_id}")


def query_case_evidence(case_id: str, query: str, limit: int = 50) -> RetrievalResponse:
    case = get_case(case_id)
    return search_evidence(case_id, case.ingested_files, case.occurrences, query=query, limit=limit)


def get_case_communications(case_id: str) -> CommunicationsResponse:
    """Build a unified WhatsApp / SMS / Email / Chat view for the given case."""
    case = get_case(case_id)
    ev_by_key = {(ev.source_file, ev.line_number): ev for ev in case.timeline.events}
    messages: list[CommunicationMessage] = []
    channel_counts: dict[str, int] = {"whatsapp": 0, "sms": 0, "email": 0, "chat": 0}
    flagged_count = 0

    for ingested in case.ingested_files:
        fname = ingested.info.file_name
        for rec in ingested.records:
            et = rec.event_type.upper()
            ev = ev_by_key.get((fname, rec.line_number))
            chan: str | None = None
            if et.startswith("WHATSAPP") or str(rec.fields.get("channel", "")).lower() == "whatsapp" or "whatsapp" in fname.lower():
                chan = "whatsapp"
            elif et.startswith("SMS") or str(rec.fields.get("channel", "")).lower() == "sms" or "sms" in fname.lower() or ingested.info.file_type == "xml":
                chan = "sms"
            elif et in {"PHISHING_EMAIL_DELIVERY", "EMAIL_MESSAGE"} or ingested.info.file_type in {"eml", "mbox"} or "subject" in rec.fields:
                chan = "email"
            elif et == "CHAT_MESSAGE" or ("message" in rec.fields and "sender" in rec.fields):
                chan = "chat"

            if chan is None:
                continue

            sender = str(
                rec.fields.get("from")
                or rec.fields.get("sender")
                or rec.fields.get("address")
                or rec.actor
                or "Unknown"
            )
            recipient_raw = rec.fields.get("to") or rec.fields.get("recipient")
            recipient = str(recipient_raw) if recipient_raw else None
            subject_raw = rec.fields.get("subject")
            subject = str(subject_raw) if subject_raw else None
            body = str(
                rec.fields.get("body")
                or rec.fields.get("message")
                or rec.raw_text.strip()
            )
            sev = ev.severity_grade if ev else "info"
            tags = ev.tags if ev else []
            if sev in {"critical", "high"}:
                flagged_count += 1
            channel_counts[chan] = channel_counts.get(chan, 0) + 1

            meta = {
                k: v
                for k, v in rec.fields.items()
                if k in {"reply_to", "direction", "channel", "platform", "contact_name", "chat_name", "attachment_ref", "location_label"} and v
            }
            if isinstance(rec.fields.get("received"), list):
                meta["received_hops"] = len(rec.fields["received"])

            messages.append(
                CommunicationMessage(
                    message_id=f"MSG-{len(messages) + 1:04d}",
                    channel=chan,
                    source_file=fname,
                    line_number=rec.line_number,
                    line_end=rec.line_end,
                    sender=sender,
                    recipient=recipient,
                    subject=subject,
                    body=body,
                    raw_timestamp=rec.timestamp_raw or "",
                    display_timestamp_ist=ev.display_timestamp_ist if ev else (rec.timestamp_raw or "Unspecified"),
                    corrected_utc_timestamp=ev.corrected_utc_timestamp if ev else "",
                    severity_grade=sev,
                    tags=tags,
                    entities=ev.entities if ev else [],
                    metadata=meta,
                )
            )

    messages.sort(key=lambda m: (m.corrected_utc_timestamp or m.raw_timestamp, m.source_file, m.line_number))
    return CommunicationsResponse(
        case_id=case_id,
        total_messages=len(messages),
        channel_counts=channel_counts,
        flagged_count=flagged_count,
        messages=messages,
    )


def generate_case_report(case_id: str) -> tuple[Path, ReportMetadata]:
    case = get_case(case_id)
    comms = get_case_communications(case_id)
    pdf_path, metadata = generate_pdf_report(
        overview=case.overview,
        graph=case.graph,
        timeline_events=case.timeline.events,
        findings=case.findings.findings,
        evidence_gaps=case.findings.evidence_gaps,
        suspect_profiles=case.findings.suspect_profiles,
        evaluation=case.evaluation,
        entities=case.entities,
        communications=comms.messages,
    )
    report_row = investigation_repo.save_generated_report(case_id, metadata, pdf_path.read_bytes())
    metadata.report_path = report_row.storage_relative_path
    stored_pdf_path = storage.get_storage_path_for_internal_use(report_row.storage_relative_path)
    return stored_pdf_path, metadata


def list_case_reports(case_id: str) -> list[ReportMetadata]:
    init_db()
    get_case(case_id)  # Ensure case exists / auto-seed if scenario
    return investigation_repo.list_case_reports(case_id)


def get_evidence_preview(case_id: str, file_name: str) -> EvidencePreviewResponse:
    case = get_case(case_id)
    target = next((f for f in case.ingested_files if f.info.file_name == file_name), None)
    if target is None:
        raise KeyError(f"Evidence file '{file_name}' not found in case '{case_id}'.")
    return EvidencePreviewResponse(
        case_id=case_id,
        file_name=target.info.file_name,
        file_type=target.info.file_type,
        sha256=target.info.sha256,
        line_count=target.info.line_count,
        clock_offset_seconds=target.info.clock_offset_seconds,
        lines=[
            EvidenceLine(line_number=idx, text=line)
            for idx, line in enumerate(target.raw_lines, start=1)
        ],
    )
