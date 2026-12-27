# Trace API Contract

Base URL (local development): `http://127.0.0.1:8000`
CORS enabled for `http://localhost:5173`, `http://127.0.0.1:5173`, and `FRONTEND_ORIGIN`.
No authentication or RBAC is configured in this MVP.

## Endpoints

### 1. `GET /api/health`
Returns service status, application version, configured display timezone (`Asia/Kolkata`), `database_connected`, `database_dialect`, and `database_mode` (`postgresql` or `sqlite_fallback`) without exposing credentials.

### 2. `GET /api/scenarios`
Returns `list[ScenarioSummary]` listing `scenario_a` and `scenario_b`, default clock offsets, evidence filenames, and `has_ground_truth`.

### 3. `GET /api/scenarios/{scenario_id}`
Returns `ScenarioDetail` including per-file byte sizes, SHA-256 hashes, and line counts. Returns `404` for unknown `scenario_id`.

### 4. `POST /api/scenarios/{scenario_id}/load-demo`
Idempotently seeds/loads and analyzes the specified synthetic scenario using its default `clock_offsets_seconds` through unified storage (`backend/storage/`) and DB tables under `case_id = scenario_id` without overwriting custom investigations. Returns `CaseOverview`.

### 5. `POST /api/scenarios/{scenario_id}/analyze`
Optional JSON body:
```json
{
  "clock_offsets_seconds": {
    "vpn_auth.csv": -120
  }
}
```
Runs or re-runs analysis with optional clock-offset overrides and returns `CaseOverview`.

### 6. `GET /api/cases` & `POST /api/cases`
- `GET /api/cases`: Returns `list[CaseOverview]` of all persisted investigations (custom and seeded scenarios) sorted most recently updated first.
- `POST /api/cases`: Creates a custom investigation (`title`, `description`, `investigation_category`, optional `clock_offsets_json`, `field_mappings_json`, `file_categories_json`, optional transient `whatsapp_key`, and optional `files`). Returns `CaseOverview`.

### 7. `GET /api/cases/{case_id}` & `PUT /api/cases/{case_id}`
- `GET /api/cases/{case_id}`: Returns `CaseOverview` for any persisted investigation.
- `PUT /api/cases/{case_id}`: Updates mutable metadata (`title`, `description`, `investigation_category`, `status`) and records an `AuditEventRow`.

### 8. `POST /api/cases/{case_id}/evidence` & `POST /api/evidence/upload`
`multipart/form-data` upload accepting `files`, optional `case_id`, `title`, `description`, `investigation_category`, `clock_offsets_json`, `field_mappings_json`, `file_categories_json`, and transient `whatsapp_key` (never persisted to disk or DB).
Preserves original bytes under `backend/storage/evidence/{case_id}/{evidence_uuid}/original/`, executes the investigation pipeline, persists across all 11 tables, and returns `CaseOverview`. Rejects completely unsupported uploads with HTTP `400`.

### 9. `POST /api/cases/{case_id}/evidence/{evidence_id}/mapping` & `POST /api/cases/{case_id}/field-mapping`
Applies column-to-canonical field mappings, custom `strptime` formats, and timezones to preserved artifacts and optionally re-analyzes (`reanalyze: true`). Returns updated `CaseOverview`.

### 10. `POST /api/cases/{case_id}/analyze` & `POST /api/cases/{case_id}/reanalyze`
Accepts optional `{ "clock_offsets_seconds": {...}, "mappings": [...] }` and re-runs the full pipeline on preserved evidence files without duplicating DB rows. Returns updated `CaseOverview`.

### 11. `GET /api/cases/{case_id}/reports` & `GET /api/cases/{case_id}/report` & `GET /api/cases/{case_id}/report/metadata`
- `GET /api/cases/{case_id}/reports`: Lists persisted `ReportMetadata` history (`report_path` strictly storage-relative).
- `GET /api/cases/{case_id}/report`: Generates and persists a source-linked ReportLab PDF under `backend/storage/reports/{case_id}/` and returns `application/pdf`.
- `GET /api/cases/{case_id}/report/metadata`: Returns latest `ReportMetadata`.

### 7. `GET /api/cases/{case_id}/overview`
Returns `CaseOverview` (counts, risk score, primary suspect lead, evidence SHA-256 inventory, clock offsets applied, and disclaimer).

### 8. `GET /api/cases/{case_id}/entities?entity_type={optional}`
Returns `list[ExtractedEntity]` containing canonicalized entities, occurrence counts, confidence scores, and 1-based `SourceReference` lists.

### 9. `GET /api/cases/{case_id}/graph`
Returns `GraphResponse` (`nodes`, `edges`, `node_count`, `edge_count`). Every edge includes `relationship_type`, `reason`, `confidence`, and `source_refs`.

### 10. `GET /api/cases/{case_id}/timeline`
Returns `TimelineResponse` sorted chronologically by `corrected_utc_timestamp`. Each event retains `raw_timestamp`, `utc_timestamp`, `corrected_utc_timestamp`, `display_timestamp_ist`, `clock_offset_seconds`, and `clock_corrected`.

### 11. `GET /api/cases/{case_id}/findings`
Returns `FindingsResponse` containing `overall_risk_score`, `risk_level`, `score_breakdown`, `suspect_profiles`, `findings`, and `evidence_gaps`.

### 12. `GET /api/cases/{case_id}/evaluation`
Returns `EvaluationMetrics` computed against `ground_truth.json` (when present) and measured wall-clock execution timings, including `entity_precision`/`recall`/`f1`, `relationship_precision`/`recall`/`f1`, candidate-universe `relationship_accuracy`, `event_ordering_accuracy`, `avg_processing_time_ms_per_file`, `evidence_retrieval_pct`, and `report_traceability_pct`.

### 13. `GET /api/cases/{case_id}/search?q={query}&limit=50`
Returns `RetrievalResponse` with ranked keyword/entity matches and exact `(file_name, line_number)` citations.

### 14. `GET /api/cases/{case_id}/report`
Generates (or refreshes) `reports/generated/{case_id}_report.pdf` and returns the binary PDF (`application/pdf`).

### 15. `GET /api/cases/{case_id}/report/metadata`
Generates the PDF report and returns `ReportMetadata` (`report_file_name`, `report_path`, `generated_at_ist`, `total_cited_items`, `verified_cited_items`, `traceability_pct`).

### 16. `GET /api/cases/{case_id}/evidence/{file_name}`
Returns `EvidencePreviewResponse` containing file SHA-256, line count, applied clock offset, and 1-based raw lines (`lines: [{line_number, text}]`) for source file preview.
