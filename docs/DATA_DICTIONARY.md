# Trace Data Dictionary

## 1. Core Domain Models (`backend/app/schemas/investigation.py`)

| Model | Key Fields | Description |
|---|---|---|
| `SourceReference` | `file_name`, `line_number`, `line_end`, `snippet`, `location_type`, `location_label` | Exact 1-based line or multi-format provenance (`csv_row`, `xlsx_cell`, `pdf_page`, `docx_paragraph`, `json_record`, `pcap_frame`, `sqlite_row`, `email_part`, `image_exif`). |
| `EvidenceFileInfo` | `file_id`, `file_name`, `file_type`, `domain_category`, `parser_name`, `support_level`, `mapping_required`, `applied_mapping`, `sha256`, `record_count`, `entity_count`, `parse_status`, `parse_warnings` | File capability metadata, SHA-256 digest, mapping status, and parse telemetry. |
| `ExtractedEntity` | `entity_id`, `entity_type`, `raw_values`, `canonical_value`, `display_label`, `occurrences`, `confidence`, `source_files`, `source_refs` | Normalised and deduplicated entity with source citations. |
| `GraphNode` | `id`, `label`, `entity_type`, `risk_score`, `is_suspect`, `occurrence_count`, `source_files`, `metadata` | Node in the NetworkX correlation graph. |
| `GraphEdge` | `id`, `source`, `target`, `relationship_type`, `reason`, `confidence`, `source_refs` | Correlated relationship backed by actual shared records. |
| `TimelineEvent` | `event_id`, `source_file`, `line_number`, `event_type`, `evidence_category`, `severity_grade`, `tags`, `preset_flags`, `raw_timestamp`, `utc_timestamp`, `corrected_utc_timestamp`, `display_timestamp_ist` | Chronological event preserving raw, UTC, drift-corrected UTC, IST times, severity grading, and preset flags. |
| `Finding` | `finding_id`, `rule_id`, `title`, `category`, `severity`, `risk_contribution`, `confidence`, `is_gap`, `description`, `rationale`, `entities_involved`, `source_refs`, `timestamp_ist` | Rule-based suspicious finding or evidence gap. |
| `SuspectProfile` | `suspect_id`, `label`, `entity_type`, `risk_score`, `risk_level`, `linked_entities`, `rationale`, `disclaimer`, `source_refs` | Investigation lead derived from graph connectivity and findings. |
| `EvaluationMetrics` | `entity_precision`, `entity_recall`, `entity_f1`, `relationship_precision`, `relationship_recall`, `relationship_f1`, `relationship_accuracy`, `event_ordering_accuracy`, `avg_processing_time_ms_per_file`, `total_processing_time_ms`, `evidence_retrieval_pct`, `report_traceability_pct`, `sample_sizes`, `methodology` | Ground-truth and operational evaluation metrics. |

## 2. Extracted Entity Types
- `ip` (IPv4 and `ipaddress`-validated IPv6 addresses)
- `email` (Lowercased email addresses; excludes `Message-ID` headers & UPI handles)
- `upi_id` (`handle@bank` UPI payment addresses)
- `phone` (Masked synthetic and standard phone numbers)
- `url` & `profile_url` (HTTP/HTTPS URLs and mapped social profile links)
- `domain` (DNS queries & mapped host domains)
- `mac` (Colon-separated uppercase MAC addresses)
- `transaction_id` (`TXN-...`), `account` (`ACC-...` or mapped accounts)
- `employee_id` (`EMP-...`), `device_id` (`USB-...` or mapped device identifiers)
- `username` (Normalized `@handle` social identifiers)
- `api_token` (`TOK-...`), `filename`, and `suspect_id` (`S-01`, `S-02`, etc.)

## 3. Synthetic Datasets
- **Scenario A (`backend/app/data/scenario_a/`)**: `phishing_email.eml`, `bank_transactions.csv`, `web_access.log`, `chat_export.txt`, `device_notes.txt`, `ground_truth.json`.
- **Scenario B (`backend/app/data/scenario_b/`)**: `vpn_auth.csv`, `active_directory.log`, `cloud_audit.json`, `chat_export.txt`, `firewall.log`, `ground_truth.json`.
