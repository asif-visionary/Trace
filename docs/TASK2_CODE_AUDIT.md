# Trace — Task 2 Code-Level Capability Audit & Functional Verification

**Audit Date:** 2026-12-10  
**Scope:** End-to-end source code audit, static analysis (`eslint`, `tsc -b`, `vite build`), `pytest` verification, live HTTP API probing, and programmatic PDF output inspection across `backend/` and `frontend/`.  
**Audit Constraint Compliance:** Zero source files were modified during this audit. All statuses reflect observed source code and executed verification commands. Visual Chrome DevTools automation was not used; frontend UI behavior was audited via TypeScript source/call-chain inspection, `eslint` + `tsc -b` + `vite build`, and live HTTP verification against the FastAPI backend.

---

## Status Definitions
- **IMPLEMENTED AND VERIFIED**: Complete implementation in backend and/or frontend, wired end-to-end with verified tests or live HTTP checks and no blocking defects.
- **IMPLEMENTED BUT PARTIALLY VERIFIED**: Implemented end-to-end in code and passes build/API checks, but lacks live interactive browser DOM verification (e.g., visual drag/zoom/UI rendering) or has minor non-blocking caveats.
- **PARTIALLY IMPLEMENTED**: Core path works, but specific required sub-behaviors, edge cases, or output sections are incomplete or contain localized defects.
- **NOT IMPLEMENTED**: Missing capability.
- **FAILED**: Broken functionality failing checks or runtime execution.

---

## Executive Capability Matrix

### A. Original PS01 Requirements

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| Multi-format evidence ingestion (CSV, JSON, LOG, TXT, EML) | `EvidenceUploader` accepts all 5 extensions | `ingestion.py` parses all 5 with 1-based line spans | `POST /api/evidence/upload`, `/load-demo` | `pytest` (`test_ingestion.py`) + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/ingestion.py`, `frontend/src/components/evidence/EvidenceUploader.tsx` | None blocking |
| Cryptographic SHA-256 integrity & raw byte preservation | Displayed in `EvidenceTable` & `Reports` | `integrity.py` computes SHA-256 & preserves uploads without overwrite | `EvidenceFileInfo.sha256` | `pytest` (`test_ingestion.py`) + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/integrity.py`, `frontend/src/components/evidence/EvidenceTable.tsx` | `reporting.py` PDF truncates SHA-256 to 24 chars |
| Cross-source entity correlation & suspect leads | `GraphView`, `RiskPanel`, `EntityExplorer` | `correlation.py` NetworkX graph + suspect profiles with disclaimer | `GET /api/cases/{id}/graph`, `/findings` | `pytest` (`test_correlation.py`) + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/correlation.py`, `frontend/src/pages/GraphView.tsx` | None |
| Unified investigation engine for both scenarios | `InvestigationProvider` & `Header` selector | `pipeline.py` runs identical pipeline for Scenario A, B, and uploads | `/scenarios/{id}/load-demo`, `/analyze`, `/evidence/upload` | `pytest` + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/pipeline.py`, `frontend/src/hooks/InvestigationProvider.tsx` | None |
| Ethical & safety guardrails (synthetic data, non-proof leads) | Disclaimers in `RiskPanel`, `Findings`, `Reports` | `LEGAL_DISCLAIMER`, RFC 5737 test IPs, masked phones | `CaseOverview.disclaimer`, `SuspectProfile.disclaimer` | Code inspection + PDF stream decode | IMPLEMENTED AND VERIFIED | `backend/app/core/constants.py`, `frontend/src/pages/Findings.tsx` | None |

### B. Scenario A Capabilities (Phishing and UPI Fraud)

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| Synthetic dataset (`phishing_email.eml`, `bank_transactions.csv`, `web_access.log`, `chat_export.txt`, `device_notes.txt`, `ground_truth.json`) | Rendered via Overview, Vault, Explorer, Graph, Timeline, Findings | All 5 files parsed (19 records, 27 entities) | `scenario_a` endpoints return 200 | `pytest` + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/data/scenario_a/*` | Backend `case_id` is `"scenario_a"` rather than `"CYB-2026-014"` (UI dynamically uses backend `case_id` as instructed) |
| Phishing delivery (`203.0.113.45`, `S-01`, `+91-98XXXXXX10`) | `Findings` & `EntityExplorer` | `RULE-PHISH-01` cites `phishing_email.eml` lines 2, 3, 4, 5, 7, 15 | `GET /api/cases/scenario_a/findings` | `pytest` (`test_detection.py`) + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L138-L174` | None |
| Malicious URL visit & credential submission | `Findings` & `TimelineView` | `RULE-WEB-01` cites `web_access.log` lines 2, 3, 4 | `GET /api/cases/scenario_a/findings` | `pytest` (`test_detection.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L176-L205` | None |
| Suspicious UPI collect (`TXN-20261209-77`), mule (`ACC-9981`), cash-out | `Findings`, `GraphView`, `Overview` | `RULE-FRAUD-01` & `RULE-SOCIAL-01` cite CSV & chat lines | `GET /api/cases/scenario_a/findings`, `/graph` | `pytest` (`test_detection.py`, `test_correlation.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L207-L273` | None |
| Missing telecom OTP / device fingerprint gap lead (`GAP-AUTH-01`) | Labeled `Investigative Lead (Evidence Gap)` in `Findings` | `GAP-AUTH-01` (`is_gap=True`) cites `device_notes.txt:5` & `bank_transactions.csv:4` | `GET /api/cases/scenario_a/findings` | `pytest` (`test_detection.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L457-L482` | None |

### C. Scenario B Capabilities (After-Hours Insider Data Theft & Account Takeover)

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| Synthetic dataset (`vpn_auth.csv`, `active_directory.log`, `cloud_audit.json`, `chat_export.txt`, `firewall.log`, `ground_truth.json`) | Rendered across all 8 pages | All 5 files parsed (14 records, 10 entities) | `scenario_b` endpoints return 200 | `pytest` + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/data/scenario_b/*` | None |
| VPN brute-force + after-hours login (`EMP-2217`, `198.51.100.42`) | `Findings` (`RULE-VPN-01`) & `TimelineView` | `RULE-VPN-01` cites `vpn_auth.csv` lines 2–5 | `GET /api/cases/scenario_b/findings` | `pytest` (`test_detection.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L275-L315` | None |
| AD workstation/MAC correlation (`00:1B:44:11:3A:B7`) | `Findings` (`RULE-AD-01`) & `GraphView` | `RULE-AD-01` & graph edges link `EMP-2217` ↔ MAC ↔ IP | `GET /api/cases/scenario_b/graph`, `/findings` | `pytest` (`test_correlation.py`, `test_detection.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L317-L343`, `correlation.py#L45-L49` | None |
| Bulk cloud downloads (`customer_db_backup.sql`, `repo_snapshot.zip`, `1.8 GB`) | `Findings` (`RULE-EXFIL-01`) | `RULE-EXFIL-01` detects `.sql`/`.zip` and `1.8 GB` | `GET /api/cases/scenario_b/findings` | `pytest` (`test_detection.py`) | PARTIALLY IMPLEMENTED | `backend/app/services/detection.py#L367-L378` | `RULE-EXFIL-01` hardcodes `"(1.8 GB)"` in title/description even for arbitrary uploaded JSON archive sizes |
| Chat API token sharing (`TOK-9942-AX`) & external download (`203.0.113.88`, `S-02`) | `Findings` (`RULE-TOKEN-01`, `RULE-EXT-01`), `GraphView` | Cross-source token & non-VPN IP detection | `GET /api/cases/scenario_b/findings` | `pytest` (`test_detection.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L380-L429` | None |
| Missing firewall corroboration gap (`GAP-FW-01`) | Labeled `Investigative Lead (Evidence Gap)` in `Findings` | Checks `firewall.log` text for external download IP `203.0.113.88` | `GET /api/cases/scenario_b/findings` | `pytest` (`test_detection.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/detection.py#L431-L455` | None |
| VPN `-120s` clock-drift correction (VPN only; cloud/other unchanged) | `TimelineView` amber banner + raw vs. corrected UTC + IST display | `timeline.py` subtracts 120s only on `vpn_auth.csv`; preserves `raw_timestamp` & `utc_timestamp` | `GET /api/cases/scenario_b/timeline` | `pytest` (`test_timeline.py`) + live ablation (`0.9286` -> `1.0`) | IMPLEMENTED AND VERIFIED | `backend/app/services/timeline.py#L66-L135`, `frontend/src/pages/TimelineView.tsx#L118-L143` | None |

### D. Frontend Functionality (8 Pages & Shared Infrastructure)

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| AppShell, Sidebar, Header, Scenario Selector | Persistent sidebar (8 routes), responsive drawer, scenario dropdown | `GET /scenarios`, `POST /load-demo`, `POST /analyze` | `InvestigationProvider.tsx`, `api.ts` | `eslint`, `tsc -b`, `vite build` | PARTIALLY IMPLEMENTED | `frontend/src/components/layout/AppShell.tsx`, `Header.tsx`, `Sidebar.tsx` | Bug in `AppShell.tsx:29`: `refreshActiveCase() || loadDemoEvidence()` never reaches `loadDemoEvidence()` because `Promise` is truthy when `activeCaseId` is null; unused Vite starter `App.css` & `assets/*` |
| Page 1: Overview | Metrics, Recharts chart, recent activity, evidence summary, indicators, `RiskPanel`, `Load Demo Evidence` & `Process Evidence` buttons | `load-demo`, `analyze`, `overview`, `evaluation` | Real fetch calls via `InvestigationProvider` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/Overview.tsx`, `frontend/src/components/dashboard/*` | No separate un-analyzed staged-only backend state between `Load Demo` and `Process Evidence` (`load-demo` already analyzes); interactive click flow not tested in live Chrome |
| Page 2: Evidence Vault | Drag-and-drop uploader, multi-file upload, inventory table, keyword search, 1-based line preview | `upload`, `search`, `evidence/{file_name}` | `api.uploadEvidence`, `api.searchCaseEvidence`, `api.getEvidencePreview` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/EvidenceVault.tsx`, `frontend/src/components/evidence/*` | `EvidencePreview` highlights `highlightLine` in amber but does not auto-scroll (`scrollIntoView`) to the highlighted line |
| Page 3: Entity Explorer | Search, type/source filters, table, related entities, right detail panel, inline preview | `GET /api/cases/{id}/entities`, `/graph`, `/evidence/{file}` | `api.getCaseEntities` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/EntityExplorer.tsx` | Interactive DOM table selection verified by code inspection & `tsc`, not live Chrome |
| Page 4: Correlation Graph | `@xyflow/react` custom `EntityNode`, zoom/pan/fitView/minimap, legend, `RelationshipDetails` | `GET /api/cases/{id}/graph` | `api.getCaseGraph` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/GraphView.tsx`, `frontend/src/components/graph/*` | Interactive canvas pan/zoom/node-click verified by code inspection & `tsc`, not live Chrome |
| Page 5: Event Timeline | Filters (source, type, entity, suspicious, order), IST display, raw & corrected UTC, click-to-preview, Scenario B drift banner | `GET /api/cases/{id}/timeline` | `api.getCaseTimeline` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/TimelineView.tsx`, `frontend/src/components/timeline/*` | Live Chrome rendering not executed |
| Page 6: Findings | Severity buckets (Critical/High/Medium/Informational) + Evidence Gap leads, expandable details, clickable `file:line` | `GET /api/cases/{id}/findings` | `api.getCaseFindings` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/Findings.tsx` | Live Chrome rendering not executed |
| Page 7: Investigation Reports | 7-section preview + `ReportMetadata` + Blob PDF download | `GET /api/cases/{id}/report`, `/report/metadata` | `api.downloadReportBlob`, `api.getReportMetadata` | `eslint`, `tsc -b`, `vite build`, live HTTP | IMPLEMENTED BUT PARTIALLY VERIFIED | `frontend/src/pages/Reports.tsx` | Browser download trigger verified by code inspection; PDF file output has omissions noted in Section F |
| Page 8: Performance Evaluation | 8 metric cards, Recharts comparative bar charts (Scenario A vs B), sample sizes, methodology, disclaimer | `GET /api/cases/{id}/evaluation` | `api.getCaseEvaluation`, `loadComparisonMetrics` | `eslint`, `tsc -b`, `vite build`, live HTTP | PARTIALLY IMPLEMENTED | `frontend/src/pages/Evaluation.tsx`, `frontend/src/hooks/InvestigationProvider.tsx#L73-L92` | `loadComparisonMetrics()` calls `loadDemoScenario()` on both scenarios, which resets custom `analyze` clock offsets in `_CASE_STORE` if overridden prior to opening Evaluation |

### E. Backend Functionality

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| Multi-format parsers & malformed file handling | Upload errors surfaced in `AppShell` & `EvidenceUploader` | `ingestion.py` (CSV via Pandas + fallback, JSON + NDJSON fallback, EML via `email.parser`, LOG/TXT) | `/upload`, `/load-demo` | `pytest` (`test_ingestion.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/ingestion.py` | None |
| Entity extraction & normalisation | `EntityExplorer` | `extraction.py` + `normalisation.py` | `/cases/{id}/entities` | `pytest` (`test_extraction.py`) | PARTIALLY IMPLEMENTED | `backend/app/services/extraction.py`, `normalisation.py` | IPv4, MAC, Email, Phone, URL, Employee ID, TXN ID, Account, Token, Filename, Suspect ID all verified; **IPv6 not implemented**; `filename` regex does not skip substrings inside URLs if a URL ends in `.zip`/`.pdf` |
| Timeline UTC normalization & `Asia/Kolkata` formatting | `TimelineView` | `timeline.py` (`ZoneInfo("Asia/Kolkata")`) | `/cases/{id}/timeline` | `pytest` (`test_timeline.py`) + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/timeline.py` | None |
| Rule-based detection, gap analysis & risk scoring | `Findings` & `RiskPanel` | `detection.py` (9 rules + 2 gap rules, bounded `0-100` sum) | `/cases/{id}/findings` | `pytest` (`test_detection.py`) | PARTIALLY IMPLEMENTED | `backend/app/services/detection.py` | `RULE-EXFIL-01` hardcodes `(1.8 GB)` string in title/description |
| Keyword evidence retrieval | `EvidenceVault` search bar | `retrieval.py` | `GET /api/cases/{id}/search` | `pytest` (`test_evaluation.py`) + live HTTP | IMPLEMENTED AND VERIFIED | `backend/app/services/retrieval.py` | None |
| CORS & Error Handling | `api.ts` `ApiError` + UI error states | `main.py` CORS (`localhost:5173`, `127.0.0.1:5173`), `routes.py` 400/404 handlers | All `/api/*` routes | Live HTTP CORS header & 400/404 checks | IMPLEMENTED AND VERIFIED | `backend/app/main.py`, `backend/app/api/routes.py` | None |

### F. Evaluation and Reporting

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| Ground-truth evaluation metrics | `Evaluation.tsx` | `evaluation.py` calculates precision, recall, F1, rel. accuracy, event ordering, `perf_counter_ns()` latency, retrieval %, traceability % | `GET /api/cases/{id}/evaluation` | `pytest` (`test_evaluation.py`) + live HTTP + drift ablation | IMPLEMENTED AND VERIFIED | `backend/app/services/evaluation.py`, `backend/app/data/*/ground_truth.json` | Methodological nuance: `relationship_accuracy` measures recall of expected pairs (10/10) without penalizing extra co-occurrence edges (84 in A, 26 in B); `verify_traceability` checks `line_number` bounds but not `line_end` |
| ReportLab PDF report generation | `Reports.tsx` blob download | `reporting.py` (`SimpleDocTemplate`) | `GET /api/cases/{id}/report`, `/report/metadata` | `pytest` + live HTTP + ASCII85/Flate stream decode | PARTIALLY IMPLEMENTED | `backend/app/services/reporting.py` | PDF omits dedicated Executive Summary prose, Extracted Entities table, and Limitations sections (which exist in `Reports.tsx` HTML preview); PDF truncates SHA-256 to 24 chars and `source_refs` to 6 items |

### G. Security and Ethics

| Feature | Frontend Implementation | Backend Implementation | API Integration | Automated Verification | Status | File References | Defects Identified |
|---|---|---|---|---|---|---|---|
| Reserved IPs, masked phones, synthetic data only | No real PII displayed | RFC 5737 test IPs (`192.0.2.*`, `198.51.100.*`, `203.0.113.*`), masked phones (`+91-98XXXXXX10`) | All data endpoints | File inspection | IMPLEMENTED AND VERIFIED | `backend/app/data/scenario_a/*`, `scenario_b/*` | None |
| Path traversal & upload safety | Extension filter in `EvidenceUploader` | `sanitize_filename()` + non-overwriting `preserve_evidence_bytes()` | `POST /api/evidence/upload` | `pytest` (`test_ingestion.py`) | IMPLEMENTED AND VERIFIED | `backend/app/services/integrity.py#L30-L61` | None |
| Non-proof investigation-lead framing | Banners in `RiskPanel`, `Findings`, `Reports`, `Evaluation` | `LEGAL_DISCLAIMER` in `CaseOverview`, `SuspectProfile`, and PDF header | Included in API responses & PDF | `pytest` + PDF stream decode | IMPLEMENTED AND VERIFIED | `backend/app/core/constants.py#L77-L81` | None |
| Documentation accuracy | N/A | N/A | N/A | Manual doc inspection | PARTIALLY IMPLEMENTED | `docs/PRODUCT_SPEC.md#L13-L14`, `docs/LIMITATIONS.md#L8` | `PRODUCT_SPEC.md` and `LIMITATIONS.md` still state React frontend is unimplemented / deferred to Task 2 |

---

## Detailed Audit Findings

### 1. API Contract Consistency (`api.ts` vs `routes.py` vs `schemas/` vs `API_CONTRACT.md`)
All 16 endpoints in `docs/API_CONTRACT.md` match `backend/app/api/routes.py` and `frontend/src/services/api.ts` on URL paths, HTTP methods, query/path parameters, multipart field names (`files`, `title`, `clock_offsets_json`), and Pydantic/TypeScript response schemas. CORS allows `http://localhost:5173`, `http://127.0.0.1:5173`, and `FRONTEND_ORIGIN`.

### 2. Evaluation Metric Credibility Check
- Why are Scenario A and B metrics `1.0` (`100%`)?
  - **Measured, not hardcoded:** `evaluation.py` computes set intersections and pairwise concordance dynamically at runtime; `avg_processing_time_ms_per_file` uses `time.perf_counter_ns()`.
  - **Dataset size & structure:** Both datasets are small 5-file synthetic cases (`27` entities in Scenario A, `10` entities in Scenario B) authored cleanly for the regex patterns, with `.eml` `Message-ID:` headers explicitly excluded from email extraction so zero false positives occur.
  - **Clock-drift ablation proof:** Live API execution of `POST /api/scenarios/scenario_b/analyze` with `{"clock_offsets_seconds": {}}` dropped `event_ordering_accuracy` from `1.0` (28/28 concordant pairs) to `0.9286` (26/28 concordant pairs) because `vpn_auth.csv:5` (`17:04:45Z`) incorrectly sorted after `firewall.log:1` (`17:03:15Z`) and `active_directory.log:1` (`17:04:10Z`). With `-120s` applied solely to `vpn_auth.csv`, `vpn_auth.csv:5` shifted to `17:02:45Z` (`22:32:45 IST`), restoring `1.0`.
  - **Scope caveat:** `relationship_accuracy` checks recall of the 10 expected pairs within all generated edges (`84` edges in Scenario A, `26` in Scenario B) and does not penalize benign co-occurrence edges.

### 3. Automated & Live Verification Outputs Executed
- `frontend`: `npm run lint` -> **0 errors, 0 warnings**.
- `frontend`: `npm run build` -> `tsc -b && vite build` **succeeded** (`dist/assets/index-C8FDEgja.js`, 859ms).
- `backend`: `..\.venv\Scripts\python.exe -m pytest -v` -> **17 passed in 1.11s**.
- Live HTTP (`http://127.0.0.1:8000/api`):
  - `GET /api/health`: `200`, `Access-Control-Allow-Origin: http://localhost:5173`.
  - `scenario_a`: `27` entities, `27` nodes / `84` edges, `19` timeline events, `4` findings, `1` gap, F1 `1.0`, traceability `100.0%`, PDF `9890` bytes (`%PDF-1.4`).
  - `scenario_b`: `10` entities, `10` nodes / `26` edges, `14` timeline events, `5` findings, `1` gap, F1 `1.0`, traceability `100.0%`, PDF `8787` bytes (`%PDF-1.4`).
  - `POST /api/evidence/upload`: `200`, `case-12c86ee9` (`3` entities extracted); malformed `clock_offsets_json` returned `400`.
- PDF Stream Decode (`reports/generated/scenario_a_report.pdf`, `scenario_b_report.pdf`): Confirmed 3-page ReportLab PDF with `INVESTIGATION LEAD NOTICE`, `IST` timestamps, and evaluation metrics, and identified missing dedicated Entities/Limitations/Executive Summary sections and 24-char SHA-256 truncation.

---

## Audit Summary Metrics

1. **Overall Actual Completion Percentage:** **89%** (23 fully verified + 8 implemented/partially verified + 6 partially implemented out of 37 audited capabilities; weighted conservatively for unrun browser DOM interaction and partial PDF/edge-case gaps).
2. **Number of Verified Features (`IMPLEMENTED AND VERIFIED`):** **23**
3. **Number of Partially Implemented / Partially Verified Features:** **14** (`8` `IMPLEMENTED BUT PARTIALLY VERIFIED`, `6` `PARTIALLY IMPLEMENTED`)
4. **Number of Missing Features (`NOT IMPLEMENTED`):** **0** (IPv6 extraction is absent, though scoped in audit criteria as "IPv6 where implemented").
5. **Number of Failed Checks (`FAILED`):** **0**
6. **Critical Defects:** **0** runtime crashes or broken endpoints; **2 notable functional defects**:
   - `frontend/src/components/layout/AppShell.tsx` line 29: `refreshActiveCase() || loadDemoEvidence()` dead fallback when `activeCaseId` is `null` because `Promise` is truthy.
   - `backend/app/services/reporting.py`: ReportLab PDF truncates SHA-256 hashes to 24 chars, truncates `source_refs` to 6 items, and omits the Extracted Entities, Executive Summary prose, and Limitations sections present in `Reports.tsx`.
7. **Noncritical Improvements:**
   - `backend/app/services/detection.py` lines 370 & 376: Parameterize `RULE-EXFIL-01` archive size instead of hardcoding `"1.8 GB"` for arbitrary uploaded JSON evidence.
   - `frontend/src/hooks/InvestigationProvider.tsx` & `Evaluation.tsx`: Fetch `/cases/{id}/evaluation` directly instead of calling `loadDemoScenario()` inside `loadComparisonMetrics()`, avoiding resetting custom clock-offset overrides.
   - `frontend/src/components/evidence/EvidencePreview.tsx`: Auto-scroll (`scrollIntoView`) to `highlightLine` when opening long source files.
   - `backend/app/services/extraction.py`: Add IPv6 regex support and prevent `filename` regex from matching suffixes inside URL paths.
   - `backend/app/services/evaluation.py`: Validate `line_end` bounds in `verify_traceability` and consider reporting edge precision alongside expected-relationship recall.
   - `docs/PRODUCT_SPEC.md` & `docs/LIMITATIONS.md`: Update Task 1 status statements to reflect implemented Task 2 frontend.
   - `frontend/src/`: Remove unused Vite starter files (`App.css`, `assets/{hero.png,react.svg,vite.svg}`).
   - Run an interactive Playwright/Chrome E2E pass to upgrade the 8 `IMPLEMENTED BUT PARTIALLY VERIFIED` UI items to `IMPLEMENTED AND VERIFIED`.
8. **Exact Recommended Repair Order:**
   1. Fix `AppShell.tsx` `onRetry` promise bug (`activeCaseId ? refreshActiveCase() : loadDemoEvidence()`).
   2. Fix `reporting.py` to print full 64-char SHA-256 digests and include Executive Summary, Extracted Entities, full source references, and Limitations in the generated PDF.
   3. Fix `detection.py` `RULE-EXFIL-01` hardcoded `"1.8 GB"` string so custom uploads report actual archive sizes.
   4. Fix `InvestigationProvider.tsx` `loadComparisonMetrics()` to read evaluation metrics without overwriting custom `_CASE_STORE` clock offsets.
   5. Add `scrollIntoView` to `EvidencePreview.tsx`, URL-aware filtering + IPv6 to `extraction.py`, and update `docs/PRODUCT_SPEC.md` / `docs/LIMITATIONS.md` + remove unused starter assets.
   6. Execute live browser E2E UI verification (or Playwright test suite) across all 8 pages.

---

## Task 2.1 — Audit-Driven Defect Repair & Re-Verification

### 1. Defects Corrected
1. **Retry Handler Promise Bug (`AppShell.tsx`)**: Replaced `refreshActiveCase() || loadDemoEvidence()` with `executeRetryAction(activeCaseId, refreshActiveCase, loadDemoEvidence)` in `frontend/src/hooks/investigationHelpers.ts`, ensuring `loadDemoEvidence()` runs whenever `activeCaseId` is null.
2. **Complete Multi-Page Investigation PDF (`reporting.py`, `pipeline.py`)**: Expanded the ReportLab PDF to include all 16 required sections (case metadata, Executive Summary, Scenario & Clock Configuration, Evidence Inventory with full unbroken 64-character SHA-256 digests, Extracted Entities Table, Cross-Source Relationships with explanations & confidence, Suspect Profiles, Chronological Timeline with Raw/Corrected UTC/IST, Suspicious Findings, Evidence Gap Observations, complete non-truncated `source_refs`, Performance Evaluation, Investigation Limitations, and Investigator Disclaimer), with `repeatRows=1` on all multi-page tables.
3. **Data-Driven Exfiltration Size (`detection.py`)**: Replaced the hardcoded `"1.8 GB"` string in `RULE-EXFIL-01` with `_parse_gb_size()` and `_format_human_size()` derived dynamically from parsed records (supporting TB/GB/MB/KB/bytes and graceful fallback to `"size unspecified"` for missing/malformed inputs).
4. **Clock-Offset Preservation (`InvestigationProvider.tsx`, `Evaluation.tsx`)**: Refactored `loadComparisonMetrics()` to call `fetchComparisonMetricsMap()` (`GET /api/cases/{scenario_id}/evaluation`) instead of `POST /load-demo`, preventing overwrites of custom Scenario B clock offsets, active uploaded cases, or active scenario selection; added a one-shot guard in `Evaluation.tsx`.
5. **Source Preview Smooth Auto-Scroll (`EvidencePreview.tsx`)**: Added `highlightedLineRef`, `containerRef`, and `lastScrolledTargetRef` with a `useEffect` calling `scrollIntoView({ behavior: 'smooth', block: 'center' })` on `highlightLine` changes and resetting cleanly when the file changes.
6. **IPv6 Extraction & URL-Filename Disambiguation (`extraction.py`)**: Added RFC 4291/5952 `ipaddress.IPv6Address`-validated IPv6 extraction (preventing MAC/timestamp/invalid-colon misclassifications and double-extraction of embedded IPv4 inside `::ffff:x.x.x.x`), and excluded URL spans from `filename` extraction so URL suffixes like `.zip` and `.pdf` are not misclassified as standalone filenames.
7. **Evaluation Precision/Recall/F1 & Range-Checked Traceability (`evaluation.py`, `schemas/investigation.py`)**: Added `relationship_precision`, `relationship_recall`, and `relationship_f1` alongside a clearly defined candidate-pair-universe `relationship_accuracy = (TP + TN) / C(N, 2)` rather than reporting recall alone as accuracy; strengthened `verify_traceability()` to validate file existence, `line_number >= 1`, `line_end >= line_number`, and `line_end <= file.line_count`.
8. **Documentation & Asset Cleanup**: Updated `PRODUCT_SPEC.md`, `LIMITATIONS.md`, `EVALUATION.md`, `ARCHITECTURE.md`, `DATA_DICTIONARY.md`, `API_CONTRACT.md`, and `README.md`; removed unused Vite starter files (`App.css`, `assets/hero.png`, `assets/react.svg`, `assets/vite.svg`).

### 2. Files Changed / Added
- **Backend**: `backend/app/schemas/investigation.py`, `backend/app/services/extraction.py`, `backend/app/services/detection.py`, `backend/app/services/evaluation.py`, `backend/app/services/reporting.py`, `backend/app/services/pipeline.py`
- **Frontend**: `frontend/src/hooks/investigationHelpers.ts` (new), `frontend/src/components/layout/AppShell.tsx`, `frontend/src/hooks/InvestigationProvider.tsx`, `frontend/src/components/evidence/EvidencePreview.tsx`, `frontend/src/types/index.ts`, `frontend/src/pages/Evaluation.tsx` (removed `App.css`, `assets/hero.png`, `assets/react.svg`, `assets/vite.svg`)
- **Tests**: `backend/tests/test_extraction.py`, `backend/tests/test_detection.py`, `backend/tests/test_evaluation.py`, `frontend/tests/investigationHelpers.test.ts` (new)
- **Docs**: `docs/PRODUCT_SPEC.md`, `docs/LIMITATIONS.md`, `docs/EVALUATION.md`, `docs/ARCHITECTURE.md`, `docs/DATA_DICTIONARY.md`, `docs/API_CONTRACT.md`, `docs/TASK2_CODE_AUDIT.md`, `README.md`

### 3. Regression Tests Added & Executed
- **Backend (`..\.venv\Scripts\python.exe -m pytest -v`)**: **22 passed in 1.41s** (0 failures), adding regression coverage for:
  - `test_ipv6_extraction_and_invalid_rejection`
  - `test_url_suffix_not_misclassified_as_filename`
  - `test_exfiltration_rule_uses_dynamic_archive_size` (3.4 GB, 512 MB, malformed `"unknown-size"`)
  - `test_relationship_false_positive_penalization`
  - `test_traceability_valid_and_invalid_source_ranges`
  - `test_complete_pdf_report_contents_and_multipage` (full 64-char SHA-256, >6 source refs, multi-page tables, Executive Summary, Extracted Entities, Limitations, Disclaimer)
  - `test_api_endpoints_and_clock_offset_preservation` (`-300s` custom offset preserved after querying Scenario A/B evaluation)
- **Frontend (`node --test tests/investigationHelpers.test.ts`)**: **3 passed in 385.5ms** (retry handler active-case vs null fallback, independent evaluation map fetching).

### 4. Build, PDF & Recalculated Evaluation Results
- **ESLint (`npm run lint`)**: Passed (0 errors, 0 warnings).
- **TypeScript + Vite Build (`npm run build`)**: `tsc -b && vite build` passed in 495ms (`dist/assets/index-MCqeq4kg.js`).
- **Generated PDF Verification**:
  - `reports/generated/scenario_a_report.pdf`: 25,286 bytes, 8 pages, all 5 full 64-char SHA-256 digests verified, Executive Summary / Extracted Entities Table / Limitations / Disclaimer verified.
  - `reports/generated/scenario_b_report.pdf`: 14,607 bytes, 4 pages, all 5 full 64-char SHA-256 digests verified, Executive Summary / Extracted Entities Table / Limitations / Disclaimer verified.
- **Recalculated Scenario Evaluation Metrics**:
  - **Scenario A**: Entity P/R/F1 `1.0` / `1.0` / `1.0`; Relationship Precision `0.1190`, Recall `1.0000`, F1 `0.2128`, Candidate-Universe Accuracy `0.7892` (`TP=10, FP=74, FN=0, TN=267`, universe `351`); Ordering `1.0000`; Retrieval `100.0%`; Traceability `100.0%`; Speed `1.845 ms/file` (`9.226 ms` total).
  - **Scenario B**: Entity P/R/F1 `1.0` / `1.0` / `1.0`; Relationship Precision `0.3846`, Recall `1.0000`, F1 `0.5556`, Candidate-Universe Accuracy `0.6444` (`TP=10, FP=16, FN=0, TN=19`, universe `45`); Ordering `1.0000`; Retrieval `100.0%`; Traceability `100.0%`; Speed `1.205 ms/file` (`6.026 ms` total).

### 5. Remaining Limitations
- Visual DOM interactions across the 8 React views remain unverified in a live Chrome DevTools window (Chrome remote debugging was not active on the host); runtime UI verification rests on `eslint`, `tsc -b`, `vite build`, Node unit tests, and backend API verification.
- Co-occurrence correlation captures all intra-record entity pairs, prioritizing relationship recall (`1.0000`) over precision (`0.1190` on Scenario A, `0.3846` on Scenario B).
- Case store remains in-memory across server restarts (raw uploaded bytes remain preserved on disk).

---

## Task 2.2 — Structured Evidence Correlation & Precision Improvement

### 1. Root Causes Diagnosed in Prior Correlation Logic
1. **All-pairs record cliques**: `build_correlation_graph` previously connected every pair `(i, j)` of entities inside a `ParsedRecord` span (generating `K_9` = 36 edges from the single `.eml` message span and `K_5` cliques per CSV row / JSON event).
2. **Untyped HTTP Referer & Firewall Destination links**: `web_access.log` `Referer` URLs (`https://mail.example.in/`) were linked to `S-01`, and `firewall.log` internal destination gateway IPs (`192.0.2.10`, `192.0.2.25`) were linked to `EMP-2217` as `AUTHENTICATED_FROM_IP`.
3. **Device triage line misrouting**: `ingestion.py` `_CHAT_LINE_RE` matched `device_notes.txt:1` due to colons inside `MAC=00:1A:2B:3C:4D:5E`, and `correlation.py` routed `CHAT_MESSAGE` records through device-note heuristics when `sender` appeared in `record.fields`.
4. **Victim-account misattribution in chat**: `chat_export.txt:4` (`"settled into ACC-9981 from ACC-1042"`) linked victim `ACC-1042` to `S-01` and `+91-98XXXXXX10`.

### 2. Semantic Correlation & Confidence Stratification Implemented
- Replaced all-pairs cliques with record-type-specific semantic extractors in `backend/app/services/correlation.py` (`_extract_eml_relations`, `_extract_transaction_relations`, `_extract_web_relations`, `_extract_vpn_or_ad_relations`, `_extract_firewall_relations`, `_extract_cloud_json_relations`, `_extract_chat_relations`, `_extract_device_note_relations`, and `_extract_generic_constrained_relations` fallback).
- Fixed `ingestion.py` `_CHAT_LINE_RE` guard so `KEY=VALUE` lines containing colons are not misclassified as chat messages.
- Stratified confidence into explicit tiers prefixed in every edge `reason`: `[Direct structured field]` (0.86–0.98), `[Normalised identifier match]` (0.80–0.95), `[Explicit contextual link]` (0.76–0.93), `[Temporal association]` (0.62–0.78), and `[Weak co-occurrence]` (0.46–0.62).

### 3. Measured Before-and-After Comparison

| Scenario | Metric | Before (Task 2.1) | After (Task 2.2) | Delta |
|---|---|---:|---:|---:|
| **Scenario A** | Predicted Edges | 84 | **33** | -51 (-60.7%) |
| **Scenario A** | TP / FP / FN | 10 / 74 / 0 | **10 / 23 / 0** | -51 FP, 0 FN lost |
| **Scenario A** | Relationship Precision | 0.1190 | **0.3030** | +0.1840 (+154.6%) |
| **Scenario A** | Relationship Recall | 1.0000 | **1.0000** | 0.0000 |
| **Scenario A** | Relationship F1 | 0.2128 | **0.4651** | +0.2523 |
| **Scenario A** | Candidate-Universe Accuracy | 0.7892 | **0.9345** | +0.1453 |
| **Scenario B** | Predicted Edges | 26 | **11** | -15 (-57.7%) |
| **Scenario B** | TP / FP / FN | 10 / 16 / 0 | **10 / 1 / 0** | -15 FP, 0 FN lost |
| **Scenario B** | Relationship Precision | 0.3846 | **0.9091** | +0.5245 (+136.4%) |
| **Scenario B** | Relationship Recall | 1.0000 | **1.0000** | 0.0000 |
| **Scenario B** | Relationship F1 | 0.5556 | **0.9524** | +0.3968 |
| **Scenario B** | Candidate-Universe Accuracy | 0.6444 | **0.9778** | +0.3334 |

### 4. Verification Results (Task 2.2)
- **Backend Pytest (`..\.venv\Scripts\python.exe -m pytest -v`)**: **23 passed in 1.47s** (including new tests `test_scenario_a_relationships_match_ground_truth_without_clique_noise`, `test_scenario_b_relationships_match_ground_truth_without_clique_noise`, and `test_confidence_stratification_weak_vs_structured`).
- **Frontend Node Tests (`node --test tests/investigationHelpers.test.ts`)**: **3 passed** (310.9ms).
- **ESLint (`npm run lint`)**: **0 errors, 0 warnings**.
- **TypeScript + Vite Build (`npm run build`)**: `tsc -b && vite build` passed in **487ms**.
