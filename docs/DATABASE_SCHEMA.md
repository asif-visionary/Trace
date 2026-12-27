# Trace Relational Database Schema

Trace uses **SQLAlchemy 2.x** and **Alembic** (`backend/migrations/versions/0001_initial_schema.py`), running out of the box with **localhost persistent SQLite storage** (`backend/storage/trace_local.db`) and supporting optional **PostgreSQL 18** (`trace_db` database, least-privilege `trace_app` role via `DATABASE_URL` in `.env`).

## Initializing Localhost Storage (Default)

```powershell
cd backend
..\.venv\Scripts\python.exe -m alembic upgrade head
..\.venv\Scripts\python.exe -m app.services.seed
```

## Optional PostgreSQL 18 Provisioning

1. Update `CHANGE_ME_STRONG_PASSWORD` in `scripts/setup_postgres.sql` and run as PostgreSQL superuser:
   ```powershell
   & "C:\Program Files\PostgreSQL\18\bin\psql.exe" -h 127.0.0.1 -U postgres -f scripts/setup_postgres.sql
   ```
2. Set `DATABASE_URL=postgresql+psycopg://trace_app:YOUR_PASSWORD@127.0.0.1:5432/trace_db` in `.env` and run `alembic upgrade head`.

## Tables (11 Relational Entities)

1. `investigations` (`id` UUID PK, `case_id` unique, `scenario_id`, `title`, `description`, `investigation_category`, `status`, summary counts, `overall_risk_score` float, `risk_level`, `primary_suspect_json` JSONB, `clock_offsets_json` JSONB, `ground_truth_json` JSONB, timestamps)
2. `evidence_files` (`id` UUID PK, FK `investigation_id`, unique `(investigation_id, file_name)`, `sha256` indexed, `storage_relative_path`, `derived_relative_path`, `parser_name`, `support_level`, `processing_status`, `applied_mapping_json`, `field_mapping_config_json`, `parse_warnings_json`)
3. `parsed_records` (FK `investigation_id`, FK `evidence_file_id`, `line_number`, `line_end`, `event_type`, `raw_timestamp`, `attributes_json` JSONB, `source_reference_json` JSONB)
4. `entities` (FK `investigation_id`, unique `(investigation_id, entity_id)`, `entity_type`, `canonical_value`, `occurrences`, `confidence`, `raw_values_json`, `source_files_json`, `metadata_json`)
5. `entity_mentions` (FK `investigation_id`, FK `entity_row_id`, FK `evidence_file_id`, `file_name`, `line_number`, `line_end`, `location_type`, `location_label`, `snippet`)
6. `relationships` (FK `investigation_id`, `source_entity_id`, `target_entity_id`, `relationship_type`, `reason`, `confidence`, `source_refs_json` JSONB)
7. `events` (FK `investigation_id`, FK `evidence_file_id`, `raw_timestamp`, `utc_timestamp`, `corrected_utc_timestamp` indexed, `display_timestamp_ist`, `clock_offset_seconds`, `clock_corrected`, `evidence_category`, `severity_grade`, `tags_json`, `preset_flags_json`)
8. `findings` (FK `investigation_id`, `finding_id`, `rule_id`, `title`, `severity`, `risk_score`, `is_evidence_gap`, `explanation`, `supporting_entities_json`, `source_refs_json`)
9. `analysis_runs` (FK `investigation_id`, `run_number`, `clock_offsets_json`, `graph_nodes_json`, `suspects_json`, `evaluation_json`)
10. `reports` (FK `investigation_id`, FK `analysis_run_id`, `report_file_name`, `storage_relative_path`, `sha256`, `total_cited_items`, `verified_cited_items`, `traceability_pct`)
11. `audit_events` (FK `investigation_id` nullable, `action` indexed, `actor`, `status`, `details_json` JSONB, `created_at_utc`)
