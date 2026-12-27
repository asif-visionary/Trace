"""Relational schema definitions (PostgreSQL JSONB/UUID primary, SQLite compatible)."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

# Use native PostgreSQL JSONB while allowing SQLite in isolated test environments.
JSONBType = JSON().with_variant(JSONB(), "postgresql")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _uuid() -> uuid.UUID:
    return uuid.uuid4()


class InvestigationRow(Base):
    """Top-level digital forensic investigation record."""

    __tablename__ = "investigations"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    case_id: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    scenario_id: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    investigation_category: Mapped[str] = mapped_column(String(64), default="CUSTOM DATASET", nullable=False)
    status: Mapped[str] = mapped_column(String(64), default="Pending", nullable=False)

    created_at_utc: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)
    created_at_ist: Mapped[str] = mapped_column(String(64), nullable=False)

    total_files: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_records: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_entities: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_relationships: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_timeline_events: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_findings: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    total_evidence_gaps: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    overall_risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(32), default="low", nullable=False)

    primary_suspect_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    clock_offsets_json: Mapped[dict[str, int]] = mapped_column(JSONBType, default=dict, nullable=False)
    ground_truth_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)

    evidence_files: Mapped[list[EvidenceFileRow]] = relationship(
        back_populates="investigation", cascade="all, delete-orphan"
    )
    analysis_runs: Mapped[list[AnalysisRun]] = relationship(
        back_populates="investigation", cascade="all, delete-orphan"
    )
    reports: Mapped[list[ReportRow]] = relationship(
        back_populates="investigation", cascade="all, delete-orphan"
    )
    audit_events: Mapped[list[AuditEventRow]] = relationship(
        back_populates="investigation", cascade="all, delete-orphan"
    )


class EvidenceFileRow(Base):
    """Metadata and storage pointer for an immutable preserved evidence file."""

    __tablename__ = "evidence_files"
    __table_args__ = (
        UniqueConstraint("investigation_id", "file_name", name="uq_evidence_inv_filename"),
        Index("ix_evidence_case_sha", "investigation_id", "sha256"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    file_id: Mapped[str] = mapped_column(String(64), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(128), default="application/octet-stream", nullable=False)
    size_bytes: Mapped[int] = mapped_column(BigInteger, default=0, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), index=True, nullable=False)

    evidence_category: Mapped[str] = mapped_column(String(64), nullable=False)
    domain_category: Mapped[str] = mapped_column(String(64), default="CUSTOM DATASET", nullable=False)
    severity_grade: Mapped[str] = mapped_column(String(32), default="info", nullable=False)
    parser_name: Mapped[str] = mapped_column(String(128), default="generic", nullable=False)
    support_level: Mapped[str] = mapped_column(String(64), default="FULLY SUPPORTED", nullable=False)
    processing_status: Mapped[str] = mapped_column(String(64), default="Pending", nullable=False)
    parse_status: Mapped[str] = mapped_column(String(32), default="ok", nullable=False)

    storage_relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    derived_relative_path: Mapped[str | None] = mapped_column(String(512), nullable=True)

    line_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    entity_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clock_offset_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    processing_time_ms: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    mapping_required: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    applied_mapping_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    field_mapping_config_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    parse_warnings_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    raw_metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    raw_lines_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    skipped_header_lines_json: Mapped[list[int]] = mapped_column(JSONBType, default=list, nullable=False)

    uploaded_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    investigation: Mapped[InvestigationRow] = relationship(back_populates="evidence_files")
    parsed_records: Mapped[list[ParsedRecordRow]] = relationship(
        back_populates="evidence_file", cascade="all, delete-orphan"
    )


class ParsedRecordRow(Base):
    """Normalized parsed record derived from an evidence file."""

    __tablename__ = "parsed_records"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    evidence_file_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evidence_files.id", ondelete="CASCADE"), index=True, nullable=False
    )
    record_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)
    file_type: Mapped[str] = mapped_column(String(32), nullable=False)
    evidence_category: Mapped[str] = mapped_column(String(64), nullable=False)
    parser_name: Mapped[str] = mapped_column(String(128), default="generic", nullable=False)
    processing_status: Mapped[str] = mapped_column(String(64), default="Processed", nullable=False)

    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    record_type: Mapped[str] = mapped_column(String(64), default="generic", nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    raw_timestamp: Mapped[str] = mapped_column(String(128), default="", nullable=False)
    utc_timestamp: Mapped[str | None] = mapped_column(String(64), nullable=True)
    corrected_utc_timestamp: Mapped[str | None] = mapped_column(String(64), nullable=True)
    timezone: Mapped[str] = mapped_column(String(64), default="UTC", nullable=False)
    clock_offset_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    actor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    raw_text: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity_grade: Mapped[str] = mapped_column(String(32), default="info", nullable=False)

    attributes_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    warnings_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    source_reference_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)

    evidence_file: Mapped[EvidenceFileRow] = relationship(back_populates="parsed_records")


class EntityRow(Base):
    """Canonicalized extracted indicator entity belonging to an investigation."""

    __tablename__ = "entities"
    __table_args__ = (
        UniqueConstraint("investigation_id", "entity_id", name="uq_entities_inv_eid"),
        Index("ix_entities_inv_type", "investigation_id", "entity_type"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    entity_id: Mapped[str] = mapped_column(String(128), nullable=False)
    entity_type: Mapped[str] = mapped_column(String(64), nullable=False)
    canonical_value: Mapped[str] = mapped_column(String(512), nullable=False)
    display_label: Mapped[str] = mapped_column(String(512), nullable=False)
    occurrences: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    raw_values_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    source_files_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)

    mentions: Mapped[list[EntityMentionRow]] = relationship(
        back_populates="entity", cascade="all, delete-orphan"
    )


class EntityMentionRow(Base):
    """Individual provenance occurrence of an extracted entity."""

    __tablename__ = "entity_mentions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    entity_row_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("entities.id", ondelete="CASCADE"), index=True, nullable=False
    )
    evidence_file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evidence_files.id", ondelete="SET NULL"), nullable=True
    )
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    location_type: Mapped[str] = mapped_column(String(64), default="line_range", nullable=False)
    location_label: Mapped[str | None] = mapped_column(String(255), nullable=True)
    raw_value: Mapped[str] = mapped_column(String(512), nullable=False)
    snippet: Mapped[str] = mapped_column(Text, default="", nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)

    entity: Mapped[EntityRow] = relationship(back_populates="mentions")


class RelationshipRow(Base):
    """Explainable correlation edge connecting two entities."""

    __tablename__ = "relationships"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    edge_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_entity_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    target_entity_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    relationship_type: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    confidence: Mapped[float] = mapped_column(Float, default=0.5, nullable=False)
    source_refs_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)


class EventRow(Base):
    """Chronological timeline event with raw + UTC + clock-corrected timestamps."""

    __tablename__ = "events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    evidence_file_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("evidence_files.id", ondelete="SET NULL"), nullable=True
    )
    event_id: Mapped[str] = mapped_column(String(64), nullable=False)
    source_file: Mapped[str] = mapped_column(String(255), nullable=False)
    line_number: Mapped[int] = mapped_column(Integer, nullable=False)
    line_end: Mapped[int] = mapped_column(Integer, nullable=False)
    event_type: Mapped[str] = mapped_column(String(128), nullable=False)
    actor: Mapped[str | None] = mapped_column(String(255), nullable=True)
    summary: Mapped[str] = mapped_column(Text, default="", nullable=False)
    raw_timestamp: Mapped[str] = mapped_column(String(128), nullable=False)
    utc_timestamp: Mapped[str] = mapped_column(String(64), nullable=False)
    corrected_utc_timestamp: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    display_timestamp_ist: Mapped[str] = mapped_column(String(64), nullable=False)
    clock_offset_seconds: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    clock_corrected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    evidence_category: Mapped[str] = mapped_column(String(64), default="system_log", nullable=False)
    severity_grade: Mapped[str] = mapped_column(String(32), default="info", nullable=False)

    tags_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    preset_flags_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    entities_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)


class FindingRow(Base):
    """Rule-based suspicious observation or evidence gap lead."""

    __tablename__ = "findings"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    finding_id: Mapped[str] = mapped_column(String(64), nullable=False)
    rule_id: Mapped[str] = mapped_column(String(64), nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    severity: Mapped[str] = mapped_column(String(32), nullable=False)
    risk_score: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    is_evidence_gap: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    explanation: Mapped[str] = mapped_column(Text, nullable=False)

    supporting_entities_json: Mapped[list[str]] = mapped_column(JSONBType, default=list, nullable=False)
    source_refs_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    metadata_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)


class AnalysisRun(Base):
    """Execution snapshot capturing graph/evaluation/communications outputs for an analysis pass."""

    __tablename__ = "analysis_runs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    run_number: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    started_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    completed_at_utc: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=True)

    clock_offsets_json: Mapped[dict[str, int]] = mapped_column(JSONBType, default=dict, nullable=False)
    graph_nodes_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    suspects_json: Mapped[list[dict[str, Any]]] = mapped_column(JSONBType, default=list, nullable=False)
    evaluation_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    communications_json: Mapped[dict[str, Any] | None] = mapped_column(JSONBType, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    investigation: Mapped[InvestigationRow] = relationship(back_populates="analysis_runs")


class ReportRow(Base):
    """Persisted forensic PDF report record."""

    __tablename__ = "reports"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=False
    )
    analysis_run_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True
    )
    report_file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    storage_relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    generated_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    generated_at_ist: Mapped[str] = mapped_column(String(64), nullable=False)
    total_cited_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    verified_cited_items: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    traceability_pct: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    investigation: Mapped[InvestigationRow] = relationship(back_populates="reports")


class AuditEventRow(Base):
    """Append-only audit trail recording ingestion, parsing, analysis, and export events."""

    __tablename__ = "audit_events"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=_uuid)
    investigation_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("investigations.id", ondelete="CASCADE"), index=True, nullable=True
    )
    action: Mapped[str] = mapped_column(String(64), index=True, nullable=False)
    actor: Mapped[str] = mapped_column(String(128), default="investigator", nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="success", nullable=False)
    details_json: Mapped[dict[str, Any]] = mapped_column(JSONBType, default=dict, nullable=False)
    created_at_utc: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    investigation: Mapped[InvestigationRow | None] = relationship(back_populates="audit_events")
