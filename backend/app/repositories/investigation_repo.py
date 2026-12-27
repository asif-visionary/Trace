"""PostgreSQL/SQLAlchemy repository for Trace investigations, evidence, and analysis runs."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.core.constants import LEGAL_DISCLAIMER
from app.core.database import session_scope
from app.models.investigation_models import (
    AnalysisRun,
    AuditEventRow,
    EntityMentionRow,
    EntityRow,
    EventRow,
    EvidenceFileRow,
    FindingRow,
    InvestigationRow,
    ParsedRecordRow,
    RelationshipRow,
    ReportRow,
)
from app.schemas.investigation import (
    CaseOverview,
    EvaluationMetrics,
    EvidenceFileInfo,
    ExtractedEntity,
    ExtractedOccurrence,
    FieldMappingConfig,
    Finding,
    FindingsResponse,
    GraphEdge,
    GraphNode,
    GraphResponse,
    ParsedRecord,
    ReportMetadata,
    RiskScoreBreakdownItem,
    SourceReference,
    SuspectProfile,
    TimelineEvent,
    TimelineResponse,
)
from app.services import storage
from app.services.ingestion import IngestedFile
from app.services.timeline import format_ist_display


def _derive_processing_status(info: EvidenceFileInfo) -> str:
    if info.mapping_required and info.parse_status != "ok":
        return "Mapping Required"
    if info.parse_status == "ok":
        return "Processed"
    if info.parse_status == "partial":
        return "Partially Processed"
    if info.parse_status in {"error", "rejected", "failed"}:
        return "Failed"
    return "Pending"


def record_audit_event(
    action: str,
    *,
    case_id: str | None = None,
    investigation_uuid: uuid.UUID | None = None,
    actor: str = "investigator",
    status: str = "success",
    details: dict[str, Any] | None = None,
) -> None:
    """Append an audit trail entry cleanly in its own transaction."""
    with session_scope() as db:
        inv_id = investigation_uuid
        if inv_id is None and case_id:
            inv_id = db.scalar(
                select(InvestigationRow.id).where(InvestigationRow.case_id == case_id)
            )
        db.add(
            AuditEventRow(
                investigation_id=inv_id,
                action=action,
                actor=actor,
                status=status,
                details_json=details or {},
                created_at_utc=datetime.now(timezone.utc),
            )
        )


def save_analyzed_case(
    *,
    case_id: str,
    overview: CaseOverview,
    ingested_files: list[IngestedFile],
    raw_bytes_by_file: dict[str, bytes] | None = None,
    occurrences: list[ExtractedOccurrence],
    entities: list[ExtractedEntity],
    graph: GraphResponse,
    timeline: TimelineResponse,
    findings: FindingsResponse,
    evaluation: EvaluationMetrics,
    mappings: dict[str, FieldMappingConfig] | None = None,
    category_overrides: dict[str, str] | None = None,
    ground_truth: dict[str, Any] | None = None,
    audit_action: str = "ANALYSIS_COMPLETED",
    audit_details: dict[str, Any] | None = None,
) -> InvestigationRow:
    """
    Persist an entire analyzed investigation transactionally across all relational tables
    and preserve original evidence bytes cleanly under backend/storage/.
    """
    raw_map = raw_bytes_by_file or {}
    mapping_cfg = mappings or {}
    cat_cfg = category_overrides or {}

    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        if inv is None:
            inv = InvestigationRow(
                case_id=case_id,
                scenario_id=overview.scenario_id,
                title=overview.title,
                description=overview.description,
                investigation_category=overview.investigation_category,
                status=overview.status,
                created_at_utc=overview.created_at_utc,
                created_at_ist=overview.created_at_ist,
                disclaimer=overview.disclaimer or LEGAL_DISCLAIMER,
                clock_offsets_json=dict(overview.clock_offsets_applied),
                ground_truth_json=ground_truth,
            )
            db.add(inv)
            db.flush()
        else:
            inv.scenario_id = overview.scenario_id
            inv.title = overview.title
            inv.description = overview.description
            inv.investigation_category = overview.investigation_category
            inv.status = overview.status
            inv.clock_offsets_json = dict(overview.clock_offsets_applied)
            if ground_truth is not None:
                inv.ground_truth_json = ground_truth
            inv.updated_at_utc = datetime.now(timezone.utc)

        inv.total_files = overview.total_files
        inv.total_records = overview.total_records
        inv.total_entities = overview.total_entities
        inv.total_relationships = overview.total_relationships
        inv.total_timeline_events = overview.total_timeline_events
        inv.total_findings = overview.total_findings
        inv.total_evidence_gaps = overview.total_evidence_gaps
        inv.overall_risk_score = float(overview.overall_risk_score)
        inv.risk_level = overview.risk_level
        inv.primary_suspect_json = (
            overview.primary_suspect.model_dump(mode="json") if overview.primary_suspect else None
        )

        # Upsert preserved evidence_files safely (never overwrite original immutable bytes)
        existing_ev_rows = {
            row.file_name: row
            for row in db.scalars(
                select(EvidenceFileRow).where(EvidenceFileRow.investigation_id == inv.id)
            )
        }
        ev_id_by_filename: dict[str, uuid.UUID] = {}

        for ingested in ingested_files:
            info = ingested.info
            existing = existing_ev_rows.get(info.file_name)
            ev_uuid = str(existing.id) if existing else str(uuid.uuid4())

            # Ensure original bytes live safely in backend/storage/evidence/{case_id}/{ev_uuid}/original/
            if existing and storage.stored_file_exists(existing.storage_relative_path) and existing.sha256 == info.sha256:
                rel_path = existing.storage_relative_path
                mime_type = existing.mime_type
            else:
                file_bytes = raw_map.get(info.file_name)
                if file_bytes is None:
                    file_bytes = "\n".join(ingested.raw_lines).encode("utf-8")
                stored = storage.preserve_original_evidence(
                    case_id=case_id,
                    original_filename=info.file_name,
                    raw_bytes=file_bytes,
                    evidence_uuid=ev_uuid,
                )
                rel_path = stored.relative_path
                mime_type = stored.mime_type
                ev_uuid = stored.evidence_uuid

            derived_rel = storage.save_derived_records(
                case_id=case_id,
                evidence_uuid=ev_uuid,
                payload={
                    "file_name": info.file_name,
                    "sha256": info.sha256,
                    "parser_name": info.parser_name,
                    "record_count": len(ingested.records),
                    "records": [r.model_dump(mode="json") for r in ingested.records],
                },
            )

            proc_status = _derive_processing_status(info)
            fm_cfg = mapping_cfg.get(info.file_name)
            cat_override = cat_cfg.get(info.file_name)
            if existing is None:
                ev_row = EvidenceFileRow(
                    id=uuid.UUID(ev_uuid) if len(ev_uuid) == 36 else uuid.uuid4(),
                    investigation_id=inv.id,
                    file_id=info.file_id,
                    file_name=info.file_name,
                    original_filename=info.file_name,
                    file_type=info.file_type,
                    mime_type=mime_type,
                    size_bytes=info.size_bytes,
                    sha256=info.sha256,
                    evidence_category=info.evidence_category,
                    domain_category=cat_override or info.domain_category,
                    severity_grade=info.severity_grade,
                    parser_name=info.parser_name,
                    support_level=info.support_level,
                    processing_status=proc_status,
                    parse_status=info.parse_status,
                    storage_relative_path=rel_path,
                    derived_relative_path=derived_rel,
                    line_count=info.line_count,
                    record_count=info.record_count,
                    entity_count=info.entity_count,
                    clock_offset_seconds=info.clock_offset_seconds,
                    processing_time_ms=info.processing_time_ms,
                    mapping_required=info.mapping_required,
                    applied_mapping_json=dict(info.applied_mapping),
                    field_mapping_config_json=fm_cfg.model_dump(mode="json") if fm_cfg else None,
                    parse_warnings_json=list(info.parse_warnings),
                    raw_metadata_json=dict(info.raw_metadata),
                    raw_lines_json=list(ingested.raw_lines),
                    skipped_header_lines_json=sorted(ingested.skipped_email_header_lines),
                )
                db.add(ev_row)
                db.flush()
                ev_id_by_filename[info.file_name] = ev_row.id
            else:
                existing.evidence_category = info.evidence_category
                existing.domain_category = cat_override or info.domain_category
                existing.severity_grade = info.severity_grade
                existing.parser_name = info.parser_name
                existing.support_level = info.support_level
                existing.processing_status = proc_status
                existing.parse_status = info.parse_status
                existing.storage_relative_path = rel_path
                existing.derived_relative_path = derived_rel
                existing.line_count = info.line_count
                existing.record_count = info.record_count
                existing.entity_count = info.entity_count
                existing.clock_offset_seconds = info.clock_offset_seconds
                existing.processing_time_ms = info.processing_time_ms
                existing.mapping_required = info.mapping_required
                existing.applied_mapping_json = dict(info.applied_mapping)
                existing.field_mapping_config_json = fm_cfg.model_dump(mode="json") if fm_cfg else existing.field_mapping_config_json
                existing.parse_warnings_json = list(info.parse_warnings)
                existing.raw_metadata_json = dict(info.raw_metadata)
                existing.raw_lines_json = list(ingested.raw_lines)
                existing.skipped_header_lines_json = sorted(ingested.skipped_email_header_lines)
                ev_id_by_filename[info.file_name] = existing.id

        # Atomically replace derived analysis tables so re-runs never duplicate records
        for tbl in (
            EntityMentionRow,
            EntityRow,
            RelationshipRow,
            EventRow,
            FindingRow,
            ParsedRecordRow,
        ):
            db.execute(delete(tbl).where(tbl.investigation_id == inv.id))

        # Parsed records
        for ingested in ingested_files:
            ev_fk = ev_id_by_filename[ingested.info.file_name]
            for rec in ingested.records:
                db.add(
                    ParsedRecordRow(
                        investigation_id=inv.id,
                        evidence_file_id=ev_fk,
                        record_id=rec.record_id,
                        source_file=rec.source_file,
                        file_type=ingested.info.file_type,
                        evidence_category=ingested.info.evidence_category,
                        parser_name=ingested.info.parser_name,
                        processing_status=_derive_processing_status(ingested.info),
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        record_type=rec.event_type,
                        event_type=rec.event_type,
                        raw_timestamp=rec.timestamp_raw or "",
                        clock_offset_seconds=ingested.info.clock_offset_seconds,
                        actor=rec.actor,
                        summary=rec.raw_text[:240],
                        raw_text=rec.raw_text,
                        severity_grade=ingested.info.severity_grade,
                        attributes_json=dict(rec.fields),
                        warnings_json=list(ingested.info.parse_warnings),
                        source_reference_json={
                            "file_name": rec.source_file,
                            "line_number": rec.line_number,
                            "line_end": rec.line_end,
                            "location_type": rec.fields.get("location_type", "line"),
                            "location_label": rec.fields.get("location_label"),
                        },
                    )
                )

        # Entities & Entity Mentions
        occ_by_canon: dict[tuple[str, str], list[ExtractedOccurrence]] = {}
        for occ in occurrences:
            occ_by_canon.setdefault((occ.entity_type, occ.canonical_value), []).append(occ)

        for ent in entities:
            ent_row = EntityRow(
                investigation_id=inv.id,
                entity_id=ent.entity_id,
                entity_type=ent.entity_type,
                canonical_value=ent.canonical_value,
                display_label=ent.display_label,
                occurrences=ent.occurrences,
                confidence=float(ent.confidence),
                raw_values_json=list(ent.raw_values),
                source_files_json=list(ent.source_files),
                metadata_json={
                    "source_refs": [ref.model_dump(mode="json") for ref in ent.source_refs],
                },
            )
            db.add(ent_row)
            db.flush()

            matched_occs = occ_by_canon.get((ent.entity_type, ent.canonical_value), [])
            if matched_occs:
                for occ in matched_occs:
                    db.add(
                        EntityMentionRow(
                            investigation_id=inv.id,
                            entity_row_id=ent_row.id,
                            evidence_file_id=ev_id_by_filename.get(occ.source_ref.file_name),
                            file_name=occ.source_ref.file_name,
                            line_number=occ.source_ref.line_number,
                            line_end=occ.source_ref.line_end,
                            location_type=occ.source_ref.location_type,
                            location_label=occ.source_ref.location_label,
                            raw_value=occ.raw_value,
                            snippet=occ.source_ref.snippet,
                            confidence=float(ent.confidence),
                        )
                    )
            else:
                for ref in ent.source_refs:
                    db.add(
                        EntityMentionRow(
                            investigation_id=inv.id,
                            entity_row_id=ent_row.id,
                            evidence_file_id=ev_id_by_filename.get(ref.file_name),
                            file_name=ref.file_name,
                            line_number=ref.line_number,
                            line_end=ref.line_end,
                            location_type=ref.location_type,
                            location_label=ref.location_label,
                            raw_value=ent.raw_values[0] if ent.raw_values else ent.canonical_value,
                            snippet=ref.snippet,
                            confidence=float(ent.confidence),
                        )
                    )

        # Relationships
        for edge in graph.edges:
            db.add(
                RelationshipRow(
                    investigation_id=inv.id,
                    edge_id=edge.id,
                    source_entity_id=edge.source,
                    target_entity_id=edge.target,
                    relationship_type=edge.relationship_type,
                    reason=edge.reason,
                    confidence=float(edge.confidence),
                    source_refs_json=[r.model_dump(mode="json") for r in edge.source_refs],
                )
            )

        # Timeline events
        for ev in timeline.events:
            db.add(
                EventRow(
                    investigation_id=inv.id,
                    evidence_file_id=ev_id_by_filename.get(ev.source_file),
                    event_id=ev.event_id,
                    source_file=ev.source_file,
                    line_number=ev.line_number,
                    line_end=ev.line_end,
                    event_type=ev.event_type,
                    actor=ev.actor,
                    summary=ev.summary,
                    raw_timestamp=ev.raw_timestamp,
                    utc_timestamp=ev.utc_timestamp,
                    corrected_utc_timestamp=ev.corrected_utc_timestamp,
                    display_timestamp_ist=ev.display_timestamp_ist,
                    clock_offset_seconds=ev.clock_offset_seconds,
                    clock_corrected=ev.clock_corrected,
                    evidence_category=ev.evidence_category,
                    severity_grade=ev.severity_grade,
                    tags_json=list(ev.tags),
                    preset_flags_json=list(ev.preset_flags),
                    entities_json=list(ev.entities),
                    details_json=dict(ev.details),
                )
            )

        # Findings + Evidence Gaps
        serialized_breakdown = [sb.model_dump(mode="json") for sb in findings.score_breakdown]
        for item in findings.findings:
            db.add(
                FindingRow(
                    investigation_id=inv.id,
                    finding_id=item.finding_id,
                    rule_id=item.rule_id,
                    title=item.title,
                    severity=item.severity,
                    risk_score=float(item.risk_contribution),
                    is_evidence_gap=False,
                    explanation=item.description,
                    supporting_entities_json=list(item.entities_involved),
                    source_refs_json=[r.model_dump(mode="json") for r in item.source_refs],
                    metadata_json={
                        "category": item.category,
                        "confidence": float(item.confidence),
                        "rationale": item.rationale,
                        "timestamp_ist": item.timestamp_ist,
                        "is_gap": bool(item.is_gap),
                        "score_breakdown": serialized_breakdown,
                    },
                )
            )
        for item in findings.evidence_gaps:
            db.add(
                FindingRow(
                    investigation_id=inv.id,
                    finding_id=item.finding_id,
                    rule_id=item.rule_id,
                    title=item.title,
                    severity=item.severity,
                    risk_score=float(item.risk_contribution),
                    is_evidence_gap=True,
                    explanation=item.description,
                    supporting_entities_json=list(item.entities_involved),
                    source_refs_json=[r.model_dump(mode="json") for r in item.source_refs],
                    metadata_json={
                        "category": item.category,
                        "confidence": float(item.confidence),
                        "rationale": item.rationale,
                        "timestamp_ist": item.timestamp_ist,
                        "is_gap": True,
                        "score_breakdown": serialized_breakdown,
                    },
                )
            )

        prev_max_run = db.scalar(
            select(func.max(AnalysisRun.run_number)).where(AnalysisRun.investigation_id == inv.id)
        )
        next_run = int(prev_max_run or 0) + 1
        db.add(
            AnalysisRun(
                investigation_id=inv.id,
                run_number=next_run,
                status="completed",
                started_at_utc=datetime.now(timezone.utc),
                completed_at_utc=datetime.now(timezone.utc),
                clock_offsets_json=dict(overview.clock_offsets_applied),
                graph_nodes_json=[n.model_dump(mode="json") for n in graph.nodes],
                suspects_json=[s.model_dump(mode="json") for s in findings.suspect_profiles],
                evaluation_json=evaluation.model_dump(mode="json"),
                notes=f"Score breakdown items: {len(findings.score_breakdown)}",
            )
        )

        db.add(
            AuditEventRow(
                investigation_id=inv.id,
                action=audit_action,
                actor="investigator",
                status="success",
                details_json={
                    "case_id": case_id,
                    "run_number": next_run,
                    "total_files": overview.total_files,
                    "total_entities": overview.total_entities,
                    "total_relationships": overview.total_relationships,
                    "total_findings": overview.total_findings,
                    **(audit_details or {}),
                },
                created_at_utc=datetime.now(timezone.utc),
            )
        )

        return inv


def save_generated_report(case_id: str, metadata: ReportMetadata, pdf_bytes: bytes) -> ReportRow:
    """Persist PDF report artifact under backend/storage/reports/ and save metadata in reports table."""
    rel_path, digest = storage.save_report_bytes(case_id, metadata.report_file_name, pdf_bytes)
    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        if inv is None:
            raise KeyError(f"Case not found: {case_id}")
        latest_run = db.scalar(
            select(AnalysisRun)
            .where(AnalysisRun.investigation_id == inv.id)
            .order_by(AnalysisRun.run_number.desc())
            .limit(1)
        )
        row = ReportRow(
            investigation_id=inv.id,
            analysis_run_id=latest_run.id if latest_run else None,
            report_file_name=metadata.report_file_name,
            storage_relative_path=rel_path,
            sha256=digest,
            generated_at_utc=datetime.now(timezone.utc),
            generated_at_ist=metadata.generated_at_ist,
            total_cited_items=metadata.total_cited_items,
            verified_cited_items=metadata.verified_cited_items,
            traceability_pct=float(metadata.traceability_pct),
        )
        db.add(row)
        db.add(
            AuditEventRow(
                investigation_id=inv.id,
                action="REPORT_GENERATED",
                actor="investigator",
                status="success",
                details_json={
                    "report_file_name": metadata.report_file_name,
                    "storage_relative_path": rel_path,
                    "sha256": digest,
                    "traceability_pct": metadata.traceability_pct,
                },
                created_at_utc=datetime.now(timezone.utc),
            )
        )
        db.flush()
        return row


def list_investigations() -> list[CaseOverview]:
    """Return all investigations stored in PostgreSQL/DB ordered by most recently updated."""
    with session_scope() as db:
        rows = db.scalars(
            select(InvestigationRow).order_by(InvestigationRow.updated_at_utc.desc())
        ).all()
        overviews: list[CaseOverview] = []
        for inv in rows:
            overviews.append(_build_overview_from_row(db, inv))
        return overviews


def update_investigation_metadata(
    case_id: str,
    *,
    title: str | None = None,
    description: str | None = None,
    investigation_category: str | None = None,
    status: str | None = None,
) -> CaseOverview:
    """Update mutable metadata fields on an existing investigation."""
    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        if inv is None:
            raise KeyError(f"Case not found: {case_id}")
        if title is not None and title.strip():
            inv.title = title.strip()
        if description is not None:
            inv.description = description
        if investigation_category is not None and investigation_category.strip():
            inv.investigation_category = investigation_category.strip()
        if status is not None and status.strip():
            inv.status = status.strip()
        inv.updated_at_utc = datetime.now(timezone.utc)
        db.add(
            AuditEventRow(
                investigation_id=inv.id,
                action="CASE_UPDATED",
                actor="investigator",
                status="success",
                details_json={"case_id": case_id, "title": inv.title},
                created_at_utc=datetime.now(timezone.utc),
            )
        )
        db.flush()
        return _build_overview_from_row(db, inv)


def list_case_reports(case_id: str) -> list[ReportMetadata]:
    """Return report metadata records persisted for a case."""
    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        if inv is None:
            raise KeyError(f"Case not found: {case_id}")
        rows = db.scalars(
            select(ReportRow)
            .where(ReportRow.investigation_id == inv.id)
            .order_by(ReportRow.generated_at_utc.desc())
        ).all()
        return [
            ReportMetadata(
                case_id=case_id,
                report_file_name=r.report_file_name,
                report_path=r.storage_relative_path,  # strictly relative storage path, never absolute host path
                generated_at_ist=r.generated_at_ist or format_ist_display(r.generated_at_utc),
                total_cited_items=r.total_cited_items,
                verified_cited_items=r.verified_cited_items,
                traceability_pct=r.traceability_pct,
            )
            for r in rows
        ]


def get_stored_evidence_artifacts(case_id: str) -> list[tuple[EvidenceFileRow, bytes]]:
    """Return preserved raw evidence bytes for every stored file of a case (survives restarts)."""
    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        if inv is None:
            raise KeyError(f"Case not found: {case_id}")
        rows = db.scalars(
            select(EvidenceFileRow)
            .where(EvidenceFileRow.investigation_id == inv.id)
            .order_by(EvidenceFileRow.file_name.asc())
        ).all()
        result: list[tuple[EvidenceFileRow, bytes]] = []
        for row in rows:
            if storage.stored_file_exists(row.storage_relative_path):
                raw_bytes = storage.load_stored_bytes(row.storage_relative_path)
            else:
                raw_bytes = "\n".join(row.raw_lines_json or []).encode("utf-8")
            result.append((row, raw_bytes))
        return result


def get_persisted_case_bundle(case_id: str) -> dict[str, Any] | None:
    """Hydrate complete persisted investigation bundle from DB tables."""
    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        if inv is None:
            return None

        ev_rows = db.scalars(
            select(EvidenceFileRow)
            .where(EvidenceFileRow.investigation_id == inv.id)
            .order_by(EvidenceFileRow.file_name.asc())
        ).all()
        rec_rows = db.scalars(
            select(ParsedRecordRow)
            .where(ParsedRecordRow.investigation_id == inv.id)
            .order_by(ParsedRecordRow.source_file.asc(), ParsedRecordRow.line_number.asc())
        ).all()
        ent_rows = db.scalars(
            select(EntityRow)
            .where(EntityRow.investigation_id == inv.id)
            .order_by(EntityRow.entity_type.asc(), EntityRow.canonical_value.asc())
        ).all()
        mention_rows = db.scalars(
            select(EntityMentionRow).where(EntityMentionRow.investigation_id == inv.id)
        ).all()
        rel_rows = db.scalars(
            select(RelationshipRow).where(RelationshipRow.investigation_id == inv.id)
        ).all()
        event_rows = db.scalars(
            select(EventRow)
            .where(EventRow.investigation_id == inv.id)
            .order_by(EventRow.corrected_utc_timestamp.asc(), EventRow.source_file.asc(), EventRow.line_number.asc())
        ).all()
        finding_rows = db.scalars(
            select(FindingRow).where(FindingRow.investigation_id == inv.id)
        ).all()
        latest_run = db.scalar(
            select(AnalysisRun)
            .where(AnalysisRun.investigation_id == inv.id)
            .order_by(AnalysisRun.run_number.desc())
            .limit(1)
        )
        latest_report = db.scalar(
            select(ReportRow)
            .where(ReportRow.investigation_id == inv.id)
            .order_by(ReportRow.generated_at_utc.desc())
            .limit(1)
        )

        # Group parsed records by evidence_file_id
        records_by_ev: dict[uuid.UUID, list[ParsedRecord]] = {}
        for r in rec_rows:
            records_by_ev.setdefault(r.evidence_file_id, []).append(
                ParsedRecord(
                    record_id=r.record_id,
                    source_file=r.source_file,
                    line_number=r.line_number,
                    line_end=r.line_end,
                    raw_text=r.raw_text,
                    timestamp_raw=r.raw_timestamp or None,
                    event_type=r.event_type,
                    actor=r.actor,
                    fields=dict(r.attributes_json or {}),
                )
            )

        mappings: dict[str, FieldMappingConfig] = {}
        category_overrides: dict[str, str] = {}
        ingested_files: list[IngestedFile] = []

        for ev_row in ev_rows:
            if ev_row.field_mapping_config_json:
                mappings[ev_row.file_name] = FieldMappingConfig.model_validate(
                    ev_row.field_mapping_config_json
                )
            if ev_row.domain_category:
                category_overrides[ev_row.file_name] = ev_row.domain_category

            raw_lines = list(ev_row.raw_lines_json or [])
            if not raw_lines and storage.stored_file_exists(ev_row.storage_relative_path):
                raw_bytes = storage.load_stored_bytes(ev_row.storage_relative_path)
                if ev_row.file_type in {"csv", "json", "ndjson", "log", "txt", "eml", "mbox", "xml"}:
                    raw_lines = raw_bytes.decode("utf-8", errors="replace").splitlines()

            ingested_files.append(
                IngestedFile(
                    info=_ev_row_to_schema(ev_row),
                    raw_lines=raw_lines,
                    records=records_by_ev.get(ev_row.id, []),
                    skipped_email_header_lines=set(ev_row.skipped_header_lines_json or []),
                )
            )

        mentions_by_ent: dict[uuid.UUID, list[EntityMentionRow]] = {}
        for m in mention_rows:
            mentions_by_ent.setdefault(m.entity_row_id, []).append(m)

        entities: list[ExtractedEntity] = []
        occurrences: list[ExtractedOccurrence] = []
        for e in ent_rows:
            ent_mentions = mentions_by_ent.get(e.id, [])
            refs = [
                SourceReference(
                    file_name=m.file_name,
                    line_number=m.line_number,
                    line_end=m.line_end,
                    snippet=m.snippet,
                    location_type=m.location_type,
                    location_label=m.location_label,
                )
                for m in ent_mentions
            ]
            if not refs and e.metadata_json and isinstance(e.metadata_json.get("source_refs"), list):
                refs = [SourceReference.model_validate(sr) for sr in e.metadata_json["source_refs"]]

            entities.append(
                ExtractedEntity(
                    entity_id=e.entity_id,
                    entity_type=e.entity_type,
                    raw_values=list(e.raw_values_json or []),
                    canonical_value=e.canonical_value,
                    display_label=e.display_label,
                    occurrences=e.occurrences,
                    confidence=e.confidence,
                    source_files=list(e.source_files_json or []),
                    source_refs=refs,
                )
            )
            for m in ent_mentions:
                occurrences.append(
                    ExtractedOccurrence(
                        entity_type=e.entity_type,
                        raw_value=m.raw_value,
                        canonical_value=e.canonical_value,
                        source_ref=SourceReference(
                            file_name=m.file_name,
                            line_number=m.line_number,
                            line_end=m.line_end,
                            snippet=m.snippet,
                            location_type=m.location_type,
                            location_label=m.location_label,
                        ),
                    )
                )

        edges = [
            GraphEdge(
                id=r.edge_id,
                source=r.source_entity_id,
                target=r.target_entity_id,
                relationship_type=r.relationship_type,
                reason=r.reason,
                confidence=r.confidence,
                source_refs=[SourceReference.model_validate(sr) for sr in (r.source_refs_json or [])],
            )
            for r in rel_rows
        ]
        nodes = (
            [GraphNode.model_validate(n) for n in (latest_run.graph_nodes_json or [])]
            if latest_run
            else []
        )
        graph = GraphResponse(
            case_id=inv.case_id,
            nodes=nodes,
            edges=edges,
            node_count=len(nodes),
            edge_count=len(edges),
        )

        tl_events = [
            TimelineEvent(
                event_id=ev.event_id,
                source_file=ev.source_file,
                line_number=ev.line_number,
                line_end=ev.line_end,
                event_type=ev.event_type,
                actor=ev.actor,
                summary=ev.summary,
                raw_timestamp=ev.raw_timestamp,
                utc_timestamp=ev.utc_timestamp,
                corrected_utc_timestamp=ev.corrected_utc_timestamp,
                display_timestamp_ist=ev.display_timestamp_ist,
                clock_offset_seconds=ev.clock_offset_seconds,
                clock_corrected=ev.clock_corrected,
                evidence_category=ev.evidence_category,
                severity_grade=ev.severity_grade,
                tags=list(ev.tags_json or []),
                preset_flags=list(ev.preset_flags_json or []),
                entities=list(ev.entities_json or []),
                details=dict(ev.details_json or {}),
            )
            for ev in event_rows
        ]
        timeline = TimelineResponse(
            case_id=inv.case_id,
            display_timezone="Asia/Kolkata",
            total_events=len(tl_events),
            clock_offsets_applied=dict(inv.clock_offsets_json or {}),
            events=tl_events,
        )

        findings_list: list[Finding] = []
        gaps_list: list[Finding] = []
        score_breakdown: list[RiskScoreBreakdownItem] = []
        for f in finding_rows:
            meta = dict(f.metadata_json or {})
            if not score_breakdown and isinstance(meta.get("score_breakdown"), list):
                score_breakdown = [
                    RiskScoreBreakdownItem.model_validate(sb)
                    for sb in (meta.get("score_breakdown") or [])
                ]
            obj = Finding(
                finding_id=f.finding_id,
                rule_id=f.rule_id,
                title=f.title,
                category=str(meta.get("category") or "detection"),
                severity=f.severity,
                risk_contribution=float(f.risk_score),
                confidence=float(meta.get("confidence", 0.75)),
                is_gap=bool(meta.get("is_gap", f.is_evidence_gap)),
                description=f.explanation,
                rationale=str(meta.get("rationale") or f.explanation),
                entities_involved=list(f.supporting_entities_json or []),
                source_refs=[SourceReference.model_validate(sr) for sr in (f.source_refs_json or [])],
                timestamp_ist=meta.get("timestamp_ist"),
            )
            if f.is_evidence_gap:
                gaps_list.append(obj)
            else:
                findings_list.append(obj)

        suspects = (
            [SuspectProfile.model_validate(s) for s in (latest_run.suspects_json or [])]
            if latest_run
            else []
        )
        findings_resp = FindingsResponse(
            case_id=inv.case_id,
            overall_risk_score=float(inv.overall_risk_score),
            risk_level=inv.risk_level,
            score_breakdown=score_breakdown,
            suspect_profiles=suspects,
            findings=findings_list,
            evidence_gaps=gaps_list,
        )

        evaluation = (
            EvaluationMetrics.model_validate(latest_run.evaluation_json)
            if latest_run and latest_run.evaluation_json
            else EvaluationMetrics(case_id=inv.case_id, scenario_id=inv.scenario_id, ground_truth_available=False)
        )

        overview = _build_overview_from_row(db, inv, ev_rows)
        report_path = (
            storage.get_storage_path_for_internal_use(latest_report.storage_relative_path)
            if latest_report and storage.stored_file_exists(latest_report.storage_relative_path)
            else None
        )
        report_metadata = (
            ReportMetadata(
                case_id=inv.case_id,
                report_file_name=latest_report.report_file_name,
                report_path=latest_report.storage_relative_path,
                generated_at_ist=latest_report.generated_at_ist,
                total_cited_items=latest_report.total_cited_items,
                verified_cited_items=latest_report.verified_cited_items,
                traceability_pct=latest_report.traceability_pct,
            )
            if latest_report
            else None
        )

        return {
            "overview": overview,
            "ingested_files": ingested_files,
            "occurrences": occurrences,
            "entities": entities,
            "graph": graph,
            "timeline": timeline,
            "findings": findings_resp,
            "evaluation": evaluation,
            "mappings": mappings,
            "category_overrides": category_overrides,
            "ground_truth": inv.ground_truth_json,
            "report_path": report_path,
            "report_metadata": report_metadata,
        }


def _ev_row_to_schema(ev_row: EvidenceFileRow) -> EvidenceFileInfo:
    return EvidenceFileInfo(
        file_id=ev_row.file_id,
        file_name=ev_row.file_name,
        file_type=ev_row.file_type,
        size_bytes=ev_row.size_bytes,
        sha256=ev_row.sha256,
        line_count=ev_row.line_count,
        record_count=ev_row.record_count,
        parse_status=ev_row.parse_status,
        parse_warnings=list(ev_row.parse_warnings_json or []),
        clock_offset_seconds=ev_row.clock_offset_seconds,
        processing_time_ms=ev_row.processing_time_ms,
        evidence_category=ev_row.evidence_category,
        domain_category=ev_row.domain_category,
        severity_grade=ev_row.severity_grade,
        parser_name=ev_row.parser_name,
        support_level=ev_row.support_level,
        mapping_required=ev_row.mapping_required,
        applied_mapping=dict(ev_row.applied_mapping_json or {}),
        entity_count=ev_row.entity_count,
        raw_metadata=dict(ev_row.raw_metadata_json or {}),
    )


def _build_overview_from_row(
    db: Session,
    inv: InvestigationRow,
    ev_rows: list[EvidenceFileRow] | None = None,
) -> CaseOverview:
    rows = ev_rows
    if rows is None:
        rows = db.scalars(
            select(EvidenceFileRow)
            .where(EvidenceFileRow.investigation_id == inv.id)
            .order_by(EvidenceFileRow.file_name.asc())
        ).all()
    primary_suspect = (
        SuspectProfile.model_validate(inv.primary_suspect_json)
        if inv.primary_suspect_json
        else None
    )
    return CaseOverview(
        case_id=inv.case_id,
        scenario_id=inv.scenario_id,
        title=inv.title,
        description=inv.description,
        investigation_category=inv.investigation_category,
        status=inv.status,
        created_at_utc=inv.created_at_utc,
        created_at_ist=inv.created_at_ist,
        total_files=inv.total_files,
        total_records=inv.total_records,
        total_entities=inv.total_entities,
        total_relationships=inv.total_relationships,
        total_timeline_events=inv.total_timeline_events,
        total_findings=inv.total_findings,
        total_evidence_gaps=inv.total_evidence_gaps,
        overall_risk_score=float(inv.overall_risk_score),
        risk_level=inv.risk_level,
        primary_suspect=primary_suspect,
        evidence_files=[_ev_row_to_schema(r) for r in rows],
        clock_offsets_applied=dict(inv.clock_offsets_json or {}),
        disclaimer=inv.disclaimer or LEGAL_DISCLAIMER,
    )
