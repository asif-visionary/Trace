"""Initial Trace relational schema (11 investigation & audit tables).

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-10
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial_schema"
down_revision = None
branch_labels = None
depends_on = None

JSONBType = sa.JSON().with_variant(postgresql.JSONB(), "postgresql")


def upgrade() -> None:
    op.create_table(
        "investigations",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("case_id", sa.String(length=64), nullable=False),
        sa.Column("scenario_id", sa.String(length=64), nullable=True),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("investigation_category", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=64), nullable=False),
        sa.Column("created_at_utc", sa.String(length=64), nullable=False),
        sa.Column("updated_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at_ist", sa.String(length=64), nullable=False),
        sa.Column("total_files", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_records", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_entities", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_relationships", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_timeline_events", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_findings", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("total_evidence_gaps", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("overall_risk_score", sa.Float(), nullable=False, server_default="0.0"),
        sa.Column("risk_level", sa.String(length=32), nullable=False),
        sa.Column("primary_suspect_json", JSONBType, nullable=True),
        sa.Column("clock_offsets_json", JSONBType, nullable=False),
        sa.Column("ground_truth_json", JSONBType, nullable=True),
        sa.Column("disclaimer", sa.Text(), nullable=False),
        sa.UniqueConstraint("case_id", name="uq_investigations_case_id"),
    )
    op.create_index("ix_investigations_case_id", "investigations", ["case_id"])
    op.create_index("ix_investigations_scenario_id", "investigations", ["scenario_id"])

    op.create_table(
        "evidence_files",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("file_id", sa.String(length=64), nullable=False),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("original_filename", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=32), nullable=False),
        sa.Column("mime_type", sa.String(length=128), nullable=False),
        sa.Column("size_bytes", sa.BigInteger(), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("evidence_category", sa.String(length=64), nullable=False),
        sa.Column("domain_category", sa.String(length=64), nullable=False),
        sa.Column("severity_grade", sa.String(length=32), nullable=False),
        sa.Column("parser_name", sa.String(length=128), nullable=False),
        sa.Column("support_level", sa.String(length=64), nullable=False),
        sa.Column("processing_status", sa.String(length=64), nullable=False),
        sa.Column("parse_status", sa.String(length=32), nullable=False),
        sa.Column("storage_relative_path", sa.String(length=512), nullable=False),
        sa.Column("derived_relative_path", sa.String(length=512), nullable=True),
        sa.Column("line_count", sa.Integer(), nullable=False),
        sa.Column("record_count", sa.Integer(), nullable=False),
        sa.Column("entity_count", sa.Integer(), nullable=False),
        sa.Column("clock_offset_seconds", sa.Integer(), nullable=False),
        sa.Column("processing_time_ms", sa.Float(), nullable=False),
        sa.Column("mapping_required", sa.Boolean(), nullable=False),
        sa.Column("applied_mapping_json", JSONBType, nullable=False),
        sa.Column("field_mapping_config_json", JSONBType, nullable=True),
        sa.Column("parse_warnings_json", JSONBType, nullable=False),
        sa.Column("raw_metadata_json", JSONBType, nullable=False),
        sa.Column("raw_lines_json", JSONBType, nullable=False),
        sa.Column("skipped_header_lines_json", JSONBType, nullable=False),
        sa.Column("uploaded_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("investigation_id", "file_name", name="uq_evidence_inv_filename"),
    )
    op.create_index("ix_evidence_files_investigation_id", "evidence_files", ["investigation_id"])
    op.create_index("ix_evidence_files_sha256", "evidence_files", ["sha256"])
    op.create_index("ix_evidence_case_sha", "evidence_files", ["investigation_id", "sha256"])

    op.create_table(
        "parsed_records",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_file_id", sa.Uuid(as_uuid=True), sa.ForeignKey("evidence_files.id", ondelete="CASCADE"), nullable=False),
        sa.Column("record_id", sa.String(length=64), nullable=False),
        sa.Column("source_file", sa.String(length=255), nullable=False),
        sa.Column("file_type", sa.String(length=32), nullable=False),
        sa.Column("evidence_category", sa.String(length=64), nullable=False),
        sa.Column("parser_name", sa.String(length=128), nullable=False),
        sa.Column("processing_status", sa.String(length=64), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        sa.Column("record_type", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("raw_timestamp", sa.String(length=128), nullable=False),
        sa.Column("utc_timestamp", sa.String(length=64), nullable=True),
        sa.Column("corrected_utc_timestamp", sa.String(length=64), nullable=True),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("clock_offset_seconds", sa.Integer(), nullable=False),
        sa.Column("actor", sa.String(length=255), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("severity_grade", sa.String(length=32), nullable=False),
        sa.Column("attributes_json", JSONBType, nullable=False),
        sa.Column("warnings_json", JSONBType, nullable=False),
        sa.Column("source_reference_json", JSONBType, nullable=False),
    )
    op.create_index("ix_parsed_records_investigation_id", "parsed_records", ["investigation_id"])
    op.create_index("ix_parsed_records_evidence_file_id", "parsed_records", ["evidence_file_id"])

    op.create_table(
        "entities",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_id", sa.String(length=128), nullable=False),
        sa.Column("entity_type", sa.String(length=64), nullable=False),
        sa.Column("canonical_value", sa.String(length=512), nullable=False),
        sa.Column("display_label", sa.String(length=512), nullable=False),
        sa.Column("occurrences", sa.Integer(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("raw_values_json", JSONBType, nullable=False),
        sa.Column("source_files_json", JSONBType, nullable=False),
        sa.Column("metadata_json", JSONBType, nullable=False),
        sa.UniqueConstraint("investigation_id", "entity_id", name="uq_entities_inv_eid"),
    )
    op.create_index("ix_entities_investigation_id", "entities", ["investigation_id"])
    op.create_index("ix_entities_inv_type", "entities", ["investigation_id", "entity_type"])

    op.create_table(
        "entity_mentions",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("entity_row_id", sa.Uuid(as_uuid=True), sa.ForeignKey("entities.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_file_id", sa.Uuid(as_uuid=True), sa.ForeignKey("evidence_files.id", ondelete="SET NULL"), nullable=True),
        sa.Column("file_name", sa.String(length=255), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        sa.Column("location_type", sa.String(length=64), nullable=False),
        sa.Column("location_label", sa.String(length=255), nullable=True),
        sa.Column("raw_value", sa.String(length=512), nullable=False),
        sa.Column("snippet", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
    )
    op.create_index("ix_entity_mentions_investigation_id", "entity_mentions", ["investigation_id"])
    op.create_index("ix_entity_mentions_entity_row_id", "entity_mentions", ["entity_row_id"])

    op.create_table(
        "relationships",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("edge_id", sa.String(length=128), nullable=False),
        sa.Column("source_entity_id", sa.String(length=128), nullable=False),
        sa.Column("target_entity_id", sa.String(length=128), nullable=False),
        sa.Column("relationship_type", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.Text(), nullable=False),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("source_refs_json", JSONBType, nullable=False),
    )
    op.create_index("ix_relationships_investigation_id", "relationships", ["investigation_id"])

    op.create_table(
        "events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("evidence_file_id", sa.Uuid(as_uuid=True), sa.ForeignKey("evidence_files.id", ondelete="SET NULL"), nullable=True),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("source_file", sa.String(length=255), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("line_end", sa.Integer(), nullable=False),
        sa.Column("event_type", sa.String(length=128), nullable=False),
        sa.Column("actor", sa.String(length=255), nullable=True),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("raw_timestamp", sa.String(length=128), nullable=False),
        sa.Column("utc_timestamp", sa.String(length=64), nullable=False),
        sa.Column("corrected_utc_timestamp", sa.String(length=64), nullable=False),
        sa.Column("display_timestamp_ist", sa.String(length=64), nullable=False),
        sa.Column("clock_offset_seconds", sa.Integer(), nullable=False),
        sa.Column("clock_corrected", sa.Boolean(), nullable=False),
        sa.Column("evidence_category", sa.String(length=64), nullable=False),
        sa.Column("severity_grade", sa.String(length=32), nullable=False),
        sa.Column("tags_json", JSONBType, nullable=False),
        sa.Column("preset_flags_json", JSONBType, nullable=False),
        sa.Column("entities_json", JSONBType, nullable=False),
        sa.Column("details_json", JSONBType, nullable=False),
    )
    op.create_index("ix_events_investigation_id", "events", ["investigation_id"])
    op.create_index("ix_events_corrected_utc", "events", ["corrected_utc_timestamp"])

    op.create_table(
        "findings",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("finding_id", sa.String(length=64), nullable=False),
        sa.Column("rule_id", sa.String(length=64), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("severity", sa.String(length=32), nullable=False),
        sa.Column("risk_score", sa.Float(), nullable=False),
        sa.Column("is_evidence_gap", sa.Boolean(), nullable=False),
        sa.Column("explanation", sa.Text(), nullable=False),
        sa.Column("supporting_entities_json", JSONBType, nullable=False),
        sa.Column("source_refs_json", JSONBType, nullable=False),
        sa.Column("metadata_json", JSONBType, nullable=False),
    )
    op.create_index("ix_findings_investigation_id", "findings", ["investigation_id"])

    op.create_table(
        "analysis_runs",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_number", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("started_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at_utc", sa.DateTime(timezone=True), nullable=True),
        sa.Column("clock_offsets_json", JSONBType, nullable=False),
        sa.Column("graph_nodes_json", JSONBType, nullable=False),
        sa.Column("suspects_json", JSONBType, nullable=False),
        sa.Column("evaluation_json", JSONBType, nullable=False),
        sa.Column("communications_json", JSONBType, nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
    )
    op.create_index("ix_analysis_runs_investigation_id", "analysis_runs", ["investigation_id"])

    op.create_table(
        "reports",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("analysis_run_id", sa.Uuid(as_uuid=True), sa.ForeignKey("analysis_runs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("report_file_name", sa.String(length=255), nullable=False),
        sa.Column("storage_relative_path", sa.String(length=512), nullable=False),
        sa.Column("sha256", sa.String(length=64), nullable=False),
        sa.Column("generated_at_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("generated_at_ist", sa.String(length=64), nullable=False),
        sa.Column("total_cited_items", sa.Integer(), nullable=False),
        sa.Column("verified_cited_items", sa.Integer(), nullable=False),
        sa.Column("traceability_pct", sa.Float(), nullable=False),
    )
    op.create_index("ix_reports_investigation_id", "reports", ["investigation_id"])

    op.create_table(
        "audit_events",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True, nullable=False),
        sa.Column("investigation_id", sa.Uuid(as_uuid=True), sa.ForeignKey("investigations.id", ondelete="CASCADE"), nullable=True),
        sa.Column("action", sa.String(length=64), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("details_json", JSONBType, nullable=False),
        sa.Column("created_at_utc", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_audit_events_investigation_id", "audit_events", ["investigation_id"])
    op.create_index("ix_audit_events_action", "audit_events", ["action"])


def downgrade() -> None:
    op.drop_table("audit_events")
    op.drop_table("reports")
    op.drop_table("analysis_runs")
    op.drop_table("findings")
    op.drop_table("events")
    op.drop_table("relationships")
    op.drop_table("entity_mentions")
    op.drop_table("entities")
    op.drop_table("parsed_records")
    op.drop_table("evidence_files")
    op.drop_table("investigations")
