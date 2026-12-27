# Trace Test Plan

## 1. Test Scope
Automated verification via `pytest` covering ingestion, integrity, entity extraction, normalisation, cross-source correlation, clock-drift timeline reconstruction, detection rules, evidence gaps, evaluation metrics, PDF report generation, and FastAPI endpoints for both Scenario A and Scenario B.

## 2. Test Suites (`backend/tests/`)
| Test File | Coverage |
|---|---|
| `test_ingestion.py` | Multi-format parsing (`.eml`, `.csv`, `.log`, `.txt`, `.json`) for Scenarios A & B; SHA-256 verification against `hashlib`; malformed JSON/empty CSV/unknown binary graceful handling; non-overwriting upload preservation. |
| `test_extraction.py` | Extraction of all required entity types across Scenarios A & B; verification that every occurrence maps to an actual 1-based line containing the raw match; MAC/email/URL canonicalization. |
| `test_correlation.py` | Verification that Scenario A & B NetworkX edges match `ground_truth.json` relationships, every edge contains `reason`, `confidence`, and `source_refs`, and suspect profiles (`S-01`, `S-02`, `EMP-2217`) are identified. |
| `test_timeline.py` | Exact `-120s` clock-drift shift applied only to `vpn_auth.csv` in Scenario B (`17:04:45Z` -> `17:02:45Z`), unmodified timestamps on all other sources, chronological UTC sort verifying VPN login precedes firewall tunnel and AD logon, and `Asia/Kolkata` formatting. |
| `test_detection.py` | Triggering of Scenario A rules (`RULE-PHISH-01`, `RULE-WEB-01`, `RULE-SOCIAL-01`, `RULE-FRAUD-01`, `GAP-AUTH-01`) and Scenario B rules (`RULE-VPN-01`, `RULE-AD-01`, `RULE-EXFIL-01`, `RULE-TOKEN-01`, `RULE-EXT-01`, `GAP-FW-01` for uncorroborated `203.0.113.88`), plus source reference bounds verification. |
| `test_evaluation.py` | Ground-truth precision/recall/F1, relationship accuracy, event ordering accuracy, measured `avg_processing_time_ms_per_file`, retrieval %, traceability %, ReportLab PDF magic-bytes check (`%PDF-`), and FastAPI `TestClient` end-to-end checks. |
| `test_communications.py` | Android & iOS WhatsApp `.txt`, Android SMS `.xml`, and multi-message `.mbox` parsing, `RULE-WA-01`/`RULE-SMS-01`/`RULE-EMAIL-01`, timeline preset flags, `/api/cases/{id}/communications`, and PDF inclusion. |
| `test_multisource_and_custom.py` | `GET /api/evidence/capabilities`, `POST /api/evidence/inspect` (10-row sample + suggested mapping), custom investigation creation (`POST /api/cases`, `/field-mapping`, `/reanalyze`), XLSX/PDF/DOCX/PNG EXIF/Chrome SQLite read-only/PCAP Scapy/NDJSON/CDR/Social Media ingestion, secret masking, and unsupported `.pst` rejection (`400`). |

## 3. Execution Command
```powershell
.\.venv\Scripts\pytest.exe backend/tests -v
```
(Configured via `backend/pytest.ini` or with `PYTHONPATH=backend` from repository root.)
