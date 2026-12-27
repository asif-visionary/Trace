# Trace Data Storage and Evidence Lifecycle

Trace separates **immutable original evidence**, **parser-derived structured JSON**, **relational investigation state**, and **generated PDF dossiers**.

## Storage Directory Layout (`backend/storage/`)

```text
backend/storage/
├── evidence/{case_id}/{evidence_uuid}/original/{safe_filename}
├── derived/{case_id}/{evidence_uuid}/parsed.json
├── whatsapp/{case_id}/
├── reports/{case_id}/{case_id}_report.pdf
└── temp/wts_{case_id}_{run_tag}/   (deleted immediately in finally block)
```

## Storage & Integrity Guarantees
1. **Hash Before Parsing**: Raw bytes are SHA-256 hashed prior to invoking any parser.
2. **Write-Once Immutability**: Each file is placed inside an isolated UUID directory (`{evidence_uuid}/original/`). Conflicting bytes under the same name allocate a new UUID directory rather than overwriting preserved artifacts.
3. **Path Traversal Guard**: Filenames are sanitized via `sanitize_filename()` and every storage path is resolved with `.relative_to(STORAGE_DIR.resolve())`. Host absolute filesystem paths are never exposed in API responses (`report_path` and `storage_relative_path` remain relative).
4. **Unified Seed & Upload Pipeline**: Built-in Scenario A and Scenario B fixtures pass through the same `storage.preserve_original_evidence()` -> ingestion -> extraction -> correlation -> database persistence pipeline via idempotent `seed.py` (`python -m app.services.seed`).
5. **Failure Retention**: Files that fail parsing or return `Partially Processed` / `Failed` remain preserved in storage alongside database warning logs (`parse_warnings_json`) so nothing is silently discarded.

## PowerShell Backup & Restore

- **Backup**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/backup_trace.ps1 -BackupRoot .\backups
  ```
  Exports a custom-format PostgreSQL dump (`pg_dump --format=custom`), archives `backend/storage/evidence`, `backend/storage/derived`, and `backend/storage/reports`, and writes `SHA256SUMS.txt`.
- **Restore**:
  ```powershell
  powershell -ExecutionPolicy Bypass -File scripts/restore_trace.ps1 -BackupDir .\backups\trace_backup_YYYYMMDD_HHMMSS
  ```
  Verifies `SHA256SUMS.txt` digests prior to restoring database tables and filesystem storage.
