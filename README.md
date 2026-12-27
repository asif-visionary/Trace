# Trace — Digital Evidence Intelligence

An Intelligent Cybercrime Investigation and Digital Evidence Correlation System developed for **PS01**.

Trace ingests heterogeneous digital evidence artifacts, preserves cryptographic integrity, extracts and normalizes forensic identifiers with exact 1-based line provenance, reconstructs source-specific clock-drift-corrected timelines, builds explainable cross-source entity correlation graphs, detects suspicious patterns and evidence gaps via deterministic rules, evaluates accuracy against labelled ground truth, and exports multi-page source-linked PDF investigation reports.

---

## Problem Statement (PS01)
Cybercrime investigations require correlating fragmented evidence across emails, web access logs, bank ledgers, chat transcripts, VPN authentication logs, Active Directory records, firewalls, and cloud audit exports. Investigators often lose time reconciling mismatched formats, unsynchronized source clocks, and unverified manual notes. Trace automates deterministic evidence correlation while keeping every entity, edge, timeline entry, finding, and report claim traceable to exact 1-based source file line numbers.

---

## Supported Synthetic Investigation Scenarios

### Scenario A: Phishing and UPI Fraud (`scenario_a`)
- **Dataset (`backend/app/data/scenario_a/`)**: `phishing_email.eml`, `bank_transactions.csv`, `web_access.log`, `chat_export.txt`, `device_notes.txt`, `ground_truth.json`.
- **Key Synthetic Identifiers**: IP `203.0.113.45`, Transaction `TXN-20261209-77`, Suspect `S-01`, Masked Phone `+91-98XXXXXX10`, Mule Account `ACC-9981`.
- **Coverage**: Phishing email delivery, malicious KYC URL visit, credential POST submission, social-engineering chat coordination, unauthorized UPI collect & rapid mule cash-out, device triage notes, and missing telecom OTP / bank device-fingerprint corroboration (`GAP-AUTH-01`).

### Scenario B: After-Hours Insider Data Theft & Account Takeover (`scenario_b`)
- **Dataset (`backend/app/data/scenario_b/`)**: `vpn_auth.csv`, `active_directory.log`, `cloud_audit.json`, `chat_export.txt`, `firewall.log`, `ground_truth.json`.
- **Key Synthetic Identifiers**: Employee `EMP-2217`, VPN IP `198.51.100.42`, Workstation MAC `00:1B:44:11:3A:B7`, External IP `203.0.113.88`, Suspect `S-02`, Cloud Files `customer_db_backup.sql` & `repo_snapshot.zip` (`1.8 GB`), API Token `TOK-9942-AX`.
- **Clock-Drift Correction**: `vpn_auth.csv` carries a `+120s` clock skew; Trace subtracts exactly `120 seconds` from `vpn_auth.csv` timestamps while preserving raw timestamps and leaving cloud, Active Directory, firewall, and chat timestamps untouched.
- **Evidence Gap Detection**: Flags missing perimeter firewall corroboration (`GAP-FW-01`) for the unauthorized external cloud download from `203.0.113.88`.

---

## Key Features
- **Multi-Source Ingestion & Custom Dataset Mapping**: Parses `.csv`, `.json`, `.ndjson`, `.log`, `.txt`, `.eml`, `.mbox`, `.xml`, `.xlsx`, `.pdf`, `.docx`, offline `.pcap`/`.pcapng` (metadata & DNS), read-only Chrome/Firefox `.sqlite`/`.db` browser history, and `.jpg`/`.png` EXIF metadata with full 64-character SHA-256 digests, live `/api/evidence/capabilities` registry, and a 7-step Custom Investigation & Field Mapping wizard.
- **Communications Hub & Correlation Focus Mode**: Unifies WhatsApp, SMS, Email, and Chat channels with preset flagged timelines; clicking any node in the `@xyflow/react` Correlation Graph isolates connected neighbors while blurring surrounding unrelated nodes.
- **Deterministic Entity Extraction & Normalisation**: Extracts IPv4 and `ipaddress`-validated IPv6 addresses, MAC addresses, emails (excluding `Message-ID` headers), masked/standard phone numbers, URLs, employee IDs, transaction IDs, account IDs, API tokens, suspect handles, and filenames (excluding URL path suffixes).
- **Structured Cross-Source Correlation**: Builds a `NetworkX` entity graph using record-type-specific semantic rules and 5-tier confidence stratification (`Direct structured field`, `Normalised identifier match`, `Explicit contextual link`, `Temporal association`, `Weak co-occurrence`), visualized interactively with `@xyflow/react`.
- **UTC & `Asia/Kolkata` Timeline**: Normalizes all timestamps internally to UTC, applies source-specific clock offsets, preserves raw timestamps verbatim, and displays event times in `Asia/Kolkata` (IST).
- **Explainable Rule Detection & Evidence Gaps**: Runs 9 suspicious-pattern rules and 2 corroboration-gap checks with weighted `0–100` risk scoring and non-proof investigation-lead framing.
- **Keyword Retrieval & Line-Numbered Preview**: Searches raw evidence lines and highlights exact 1-based lines in the Evidence Vault previewer.
- **Source-Linked PDF Reports**: Exports a multi-page ReportLab dossier containing executive summary, full 64-character SHA-256 digests, extracted entities, relationships, raw/corrected timeline, findings, evidence gaps, evaluation metrics, limitations, and investigator disclaimer.

---

## Architecture

```
Trace/
├── backend/
│   ├── app/
│   │   ├── main.py                  # FastAPI entrypoint & CORS middleware
│   │   ├── core/                    # pathlib config & scenario/rule constants
│   │   ├── schemas/                 # Pydantic v2 API & domain contracts
│   │   ├── api/routes.py            # /api/* REST endpoints
│   │   ├── services/                # integrity, ingestion, extraction, normalisation,
│   │   │                            # timeline, correlation, detection, retrieval,
│   │   │                            # evaluation, reporting, pipeline
│   │   └── data/                    # scenario_a/ & scenario_b/ synthetic datasets
│   ├── requirements.txt
│   └── tests/                       # 23 pytest unit & integration tests
├── frontend/
│   ├── src/
│   │   ├── App.tsx                  # React Router (8 workstation views)
│   │   ├── services/api.ts          # Native fetch API client
│   │   ├── hooks/                   # InvestigationProvider & pure helper logic
│   │   ├── types/index.ts           # TypeScript contracts mirroring Pydantic models
│   │   ├── components/              # Layout, Dashboard, Evidence, Graph, Timeline, Common
│   │   └── pages/                   # Overview, EvidenceVault, EntityExplorer, GraphView,
│   │                                # TimelineView, Findings, Reports, Evaluation
│   └── tests/                       # Node unit tests for frontend helpers
├── docs/                            # Technical specs, API contract, audit & evaluation docs
└── reports/generated/               # Generated PDF investigation dossiers
```

---

## Technologies & Open-Source Libraries
- **Backend**: Python 3.13, FastAPI, Uvicorn, Pydantic v2, Pandas, NetworkX, python-dateutil, python-dotenv, python-multipart, openpyxl, pypdf, python-docx, Pillow, Scapy, ReportLab, Pytest, HTTPX.
- **Frontend**: React 19, TypeScript, Vite 8, Tailwind CSS v4 (`@tailwindcss/vite`), React Router DOM v7, Lucide React, Recharts v3, `@xyflow/react` v13, ESLint 10.

---

## Windows Installation

1. **Clone the repository** and enter the project root:
   ```powershell
   cd C:\Users\Rehan\Desktop\Trace
   ```
2. **Set up the Python virtual environment and backend dependencies**:
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
   ```
3. **Install frontend dependencies**:
   ```powershell
   cd frontend
   npm install
   cd ..
   ```
4. **Initialize Localhost Persistence & Seed Datasets**:
   ```powershell
   cd backend
   ..\.venv\Scripts\python.exe -m alembic upgrade head
   ..\.venv\Scripts\python.exe -m app.services.seed
   cd ..
   ```
   *(Trace runs natively on localhost persistent SQLite storage at `backend/storage/trace_local.db` without external database dependencies. Optional PostgreSQL provisioning is available via `scripts/setup_postgres.sql` + `DATABASE_URL` in `.env`.)*

---

## Startup Commands

Run backend and frontend in separate terminals:

- **Backend API (`http://127.0.0.1:8000`)**:
  ```powershell
  cd C:\Users\Rehan\Desktop\Trace\backend
  ..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  ```
- **Frontend Workstation (`http://localhost:5173`)**:
  ```powershell
  cd C:\Users\Rehan\Desktop\Trace\frontend
  npm run dev
  ```

---

## Testing & Build Verification

- **Backend (`backend/`)**:
  ```powershell
  ..\.venv\Scripts\python.exe -m pytest -q
  ```
- **Frontend (`frontend/`)**:
  ```powershell
  node --test tests/investigationHelpers.test.ts
  npm run lint
  npm run build
  ```

---

## Evaluation Methodology
All metrics are calculated dynamically at runtime against `ground_truth.json` and measured with `time.perf_counter_ns()`:
- **Entity Precision / Recall / F1**: Canonical `(entity_type, value)` set comparison (`1.0000` on both synthetic datasets because formats are clean and `.eml` `Message-ID:` headers are excluded).
- **Relationship Precision / Recall / F1 & Candidate-Universe Accuracy**: Undirected pair comparison against `expected_relationships` (`TP`, `FP`, `FN`) plus binary classification accuracy `(TP + TN) / C(N, 2)` over all unordered entity pairs.
  - **Scenario A**: Relationship Precision `0.3030` (`TP=10, FP=23`), Recall `1.0000`, F1 `0.4651`, Candidate-Universe Accuracy `0.9345`.
  - **Scenario B**: Relationship Precision `0.9091` (`TP=10, FP=1`), Recall `1.0000`, F1 `0.9524`, Candidate-Universe Accuracy `0.9778`.
- **Event Ordering Accuracy**: Pairwise chronological concordance (`1.0000` on both scenarios; Scenario B drops to `0.9286` when `-120s` VPN drift correction is removed).
- **Evidence Retrieval & Report Traceability**: `100.00%` query line hits and `100.00%` range-validated `file:line` citations.

---

## Ethics & Limitations
- **Synthetic Evidence Only**: Built-in scenarios use synthetic logs, RFC 5737 test IPs (`192.0.2.0/24`, `198.51.100.0/24`, `203.0.113.0/24`), and masked phone numbers (`+91-98XXXXXX10`). No real personal/financial data, live network scanning, or malware execution is performed.
- **Investigative Leads, Not Proof**: Correlations, risk scores, and suspect profiles assist human investigators and never establish legal identity or guilt.
- **Scope Limitations**: Synthetic benchmark scores (`100%` entity extraction and ordering) reflect clean synthetic formats rather than arbitrary noisy production logs; encrypted WhatsApp Android backups (`.crypt12/.crypt14/.crypt15`) require user-supplied keys + `pycryptodome`/`javaobj-py3`; live PostgreSQL persistence uses `DATABASE_URL` in `.env` after provisioning via `scripts/setup_postgres.sql`.

See [docs/PRODUCT_SPEC.md](docs/PRODUCT_SPEC.md), [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/API_CONTRACT.md](docs/API_CONTRACT.md), [docs/DATABASE_SCHEMA.md](docs/DATABASE_SCHEMA.md), [docs/DATA_STORAGE_AND_LIFECYCLE.md](docs/DATA_STORAGE_AND_LIFECYCLE.md), [docs/WHATSAPP_INTEGRATION.md](docs/WHATSAPP_INTEGRATION.md), [docs/UI_COPY_GUIDE.md](docs/UI_COPY_GUIDE.md), [docs/EVIDENCE_SUPPORT_MATRIX.md](docs/EVIDENCE_SUPPORT_MATRIX.md), [docs/CUSTOM_DATASET_GUIDE.md](docs/CUSTOM_DATASET_GUIDE.md), [docs/PARSER_ARCHITECTURE.md](docs/PARSER_ARCHITECTURE.md), [docs/EVALUATION.md](docs/EVALUATION.md), and [docs/TASK4_IMPLEMENTATION_REPORT.md](docs/TASK4_IMPLEMENTATION_REPORT.md) for full technical details.
