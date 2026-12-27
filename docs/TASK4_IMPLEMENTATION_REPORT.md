# Trace Task 4 Implementation Report

## Summary of Changes

1. **Phase 1 — 4-Stage Evidence Vault Wizard (`frontend/src/components/evidence/EvidenceWizard.tsx`)**:
   - Replaced inconsistent conditional stage labels (`1., 2., 5.`) with a continuous `1/4` -> `2/4` -> `3/4` -> `4/4` intake stepper:
     - `1/4 — Investigation Details`: Investigation Name, Type, Description, and Primary Evidence Category (`MIXED EVIDENCE`, `WHATSAPP`, `EMAIL`, `COMMUNICATION`, etc.).
     - `2/4 — Add Evidence`: Drag-and-drop multi-file intake displaying size, format, capability status, and per-file category selector.
     - `3/4 — Review and Configure`: Registered parser summary, warnings, CSV/JSON/XLSX field mapping with 10-row preview, optional WhatsApp decryption key prompt for `.crypt12/.crypt14/.crypt15`, tabular `Source file | Offset | Unit | Timezone` clock editor, and optional Advanced JSON drawer.
     - `4/4 — Confirm and Analyze`: Verification summary and single `"Process Evidence"` button.
2. **Phase 2 — Global UI Copy Audit (`docs/UI_COPY_GUIDE.md`)**:
   - Removed stale `"Analyzed case state is stored in memory"` copy from `reporting.py` and `README.md`/`LIMITATIONS.md`; confirmed zero leftover `"TraceLoom"`, `"AI-powered"`, or `"murder"` strings across `frontend/src` and `backend/app`.
3. **Phases 3, 4, 5, 6, 9, 10 — Relational Database, Permanent Evidence Storage & Idempotent Seed**:
   - Replaced `_CASE_STORE` in `backend/app/services/pipeline.py` with SQLAlchemy 2.x (`backend/app/core/database.py`), 11 relational models (`backend/app/models/investigation_models.py`), repository (`backend/app/repositories/investigation_repo.py`), Alembic migration (`backend/migrations/versions/0001_initial_schema.py`), immutable storage (`backend/app/services/storage.py`), and idempotent scenario seeding (`backend/app/services/seed.py`).
   - Added PostgreSQL provisioning script `scripts/setup_postgres.sql`, `.env.example`, and backup/restore scripts `scripts/backup_trace.ps1` and `scripts/restore_trace.ps1`.
4. **Phase 7 — WhatsApp Chat Exporter Integration (`whatsapp-chat-exporter==0.13.1`)**:
   - Added isolated subprocess adapter `backend/app/services/parsers/whatsapp_parser.py` (`shell=False`, temp workdir cleanup, non-persisted keys) and MIT attribution in `THIRD_PARTY_NOTICES.md`.
5. **Phase 8 — Frontend Persistence & Cross-Page Navigation**:
   - Wired `/api/cases`, `/api/cases/{case_id}`, `PUT /api/cases/{case_id}`, `/api/cases/{case_id}/evidence`, `/api/cases/{case_id}/evidence/{evidence_id}/mapping`, `/api/cases/{case_id}/analyze`, `/api/cases/{case_id}/reports` into `api.ts`, `InvestigationProvider.tsx`, `Header.tsx` (Saved Case selector), `EvidenceVault.tsx`, `EvidenceTable.tsx`, `EntityExplorer.tsx`, and `Reports.tsx`.

## Observed Verification Results
- **Backend pytest (`..\.venv\Scripts\python.exe -m pytest -v`)**: `34 passed` in `10.62s`.
- **Alembic offline PostgreSQL DDL & SQLite online migration**: `alembic upgrade head --sql` and `alembic upgrade head` exited `0`.
- **Frontend (`npm run lint`, `npm run build`, `node --test tests/investigationHelpers.test.ts`)**: `eslint` `0` errors, `tsc -b && vite build` succeeded, `3 passed` Node tests.
- **PostgreSQL 18 Live Host Provisioning Status**: Local PostgreSQL 18 service (`postgresql-x64-18` on `127.0.0.1:5432`) uses `scram-sha-256` and returned `psql: error: connection to server at "127.0.0.1", port 5432 failed: fe_sendauth: no password supplied`. Because `.env` / PostgreSQL superuser credentials are not provisioned on disk, live database tests ran against persistent file-backed SQLite (`backend/storage/trace_local.db`) while PostgreSQL compatibility was verified via Alembic `--sql` DDL generation and `JSONB` schema dialect variants.
