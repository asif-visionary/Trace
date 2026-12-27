# Trace — Custom Dataset Ingestion & Field Mapping Guide

Trace allows investigators to create completely custom cases and upload datasets outside Scenario A and Scenario B without hardcoding filenames or column schemas.

## 1. End-to-End Custom Investigation Workflow
1. Open **Evidence Vault** (`/evidence`) or click **Create Custom Investigation** on **Overview** (`/`).
2. Enter an **Investigation Name**, **Description**, and select a **Primary Evidence Category**.
3. Drag and drop or select one or multiple files (`.csv`, `.json`, `.ndjson`, `.eml`, `.mbox`, `.xml`, `.xlsx`, `.pdf`, `.docx`, `.pcap`, `.pcapng`, `.sqlite`, `.db`, `.txt`, `.log`, `.jpg`, `.png`).
4. Click **Inspect Format & Columns** (`POST /api/evidence/inspect`):
   - Computes SHA-256 on raw uploaded bytes.
   - Detects format, parser, support level, and warnings.
   - For structured CSV, nested JSON, NDJSON, or XLSX files, previews the **first 10 records** (with nested JSON keys flattened, e.g., `network.source_ip`).
   - Flags `mapping_required = true` when columns do not match built-in schemas and pre-populates suggested mappings.
5. Configure per-file settings in the Field Mapping editor:
   - Map any column to one of Trace's **28 canonical fields** (`event_timestamp`, `sender`, `receiver`, `caller`, `callee`, `source_ip`, `destination_ip`, `source_port`, `destination_port`, `protocol`, `url`, `domain`, `email`, `phone`, `account_number`, `upi_id`, `transaction_id`, `transaction_amount`, `employee_id`, `device_id`, `mac_address`, `file_name`, `description`, `message`, `username`, `profile_url`, `reference_id`, `workstation`), or leave it as `(Raw / Ignore)`.
   - Unmapped columns are **never discarded** — they remain stored on `ParsedRecord.fields` as raw evidence attributes.
   - Optionally specify a custom `strptime` format (e.g. `%d/%m/%Y %H:%M:%S`) and source timezone (e.g. `Asia/Kolkata`, `UTC`, `America/New_York`).
6. Click **Confirm & Create Custom Investigation** (`POST /api/cases`). Original bytes remain untouched under `backend/uploads/{case_id}/`.

## 2. Updating Mappings After Upload
Investigators can refine column mappings or clock offsets after initial creation without re-uploading files:
- `POST /api/cases/{case_id}/field-mapping` — updates per-file `FieldMappingConfig` and triggers re-analysis.
- `POST /api/cases/{case_id}/reanalyze` — re-runs ingestion, correlation, timeline, and rule evaluation on preserved disk files.
