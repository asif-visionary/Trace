# Trace Architecture

## 1. High-Level Structure
Trace separates the React/TypeScript workstation (`frontend/src/`), FastAPI HTTP transport (`backend/app/api/`), Pydantic contracts (`backend/app/schemas/`), configuration (`backend/app/core/`), and deterministic forensic processing (`backend/app/services/`).

```
backend/
├── app/
│   ├── main.py                  # FastAPI app factory & CORS middleware
│   ├── core/
│   │   ├── config.py            # pathlib paths, env loading, CORS origins
│   │   └── constants.py         # scenario catalog, rule constants, disclaimer
│   ├── schemas/
│   │   └── investigation.py     # Pydantic v2 models for all API & pipeline types
│   ├── api/
│   │   └── routes.py            # Thin HTTP route handlers under /api
│   ├── services/
│   │   ├── integrity.py         # SHA-256 hashing & immutable upload preservation
│   │   ├── capabilities.py      # Central runtime evidence support matrix
│   │   ├── mapping.py           # JSON flattening, column suggestion & secret redaction
│   │   ├── parsers_extended.py  # XLSX, PDF, DOCX, Pillow EXIF, SQLite RO & Scapy PCAP
│   │   ├── ingestion.py         # CSV/JSON/NDJSON/LOG/TXT/EML/MBOX/XML & wizard inspect
│   │   ├── extraction.py        # Regex + ipaddress + structured field extraction
│   │   ├── normalisation.py     # Canonicalization, deduplication & confidence scoring
│   │   ├── timeline.py          # UTC normalization, clock-drift offset & IST formatting
│   │   ├── correlation.py       # NetworkX entity graph & suspect profile clustering
│   │   ├── detection.py         # Deterministic suspicious rules, gap detection & risk score
│   │   ├── retrieval.py         # Keyword & entity-backed line retrieval
│   │   ├── evaluation.py        # Ground-truth metrics & range-checked traceability
│   │   ├── reporting.py         # Multi-page ReportLab source-linked PDF generation
│   │   └── pipeline.py          # End-to-end orchestration & in-memory case store
│   └── data/
│       ├── scenario_a/          # Phishing & UPI Fraud synthetic evidence + ground_truth.json
│       └── scenario_b/          # Insider Data Theft synthetic evidence + ground_truth.json
└── tests/                       # Pytest unit and integration tests

frontend/
├── src/
│   ├── App.tsx                  # React Router configuration wrapped in InvestigationProvider
│   ├── services/api.ts          # Native fetch client matching API_CONTRACT.md
│   ├── types/index.ts           # TypeScript interfaces matching Pydantic schemas
│   ├── hooks/                   # InvestigationProvider, useInvestigation & pure helpers
│   ├── components/              # Layout, dashboard, EvidenceWizard, CapabilityMatrixPanel, graph, timeline
│   └── pages/                   # Overview, EvidenceVault, Communications, EntityExplorer, GraphView, TimelineView, Findings, Reports, Evaluation
└── tests/                       # Node unit tests for frontend helpers
```

## 2. Investigation Engine Pipeline
Both built-in scenarios and ad-hoc uploaded evidence pass through the exact same deterministic pipeline (`pipeline.run_investigation_on_directory`):
1. **Integrity & Ingestion (`integrity.py`, `ingestion.py`)**: Reads raw bytes, computes full 64-char SHA-256, decodes UTF-8 safely, parses records with exact 1-based `(line_number, line_end)` spans, and handles malformed files gracefully (`parse_status = ok | partial | error`).
2. **Entity Extraction & Normalisation (`extraction.py`, `normalisation.py`)**: Scans every raw line to extract IPv4/IPv6 (`ipaddress`-validated), `email` (skipping `Message-ID:` headers), `phone`, `url`, `mac`, `transaction_id`, `employee_id`, `account`, `api_token`, `suspect_id`, and `filename` (excluding URL path suffixes), then canonicalizes and deduplicates occurrences.
3. **Timeline Reconstruction (`timeline.py`)**: Parses raw timestamps into UTC (`datetime`), applies configured per-file `clock_offset_seconds` (e.g. `-120` on `vpn_auth.csv` in Scenario B), preserves `raw_timestamp` and original `utc_timestamp`, formats `display_timestamp_ist` in `Asia/Kolkata`, and sorts chronologically.
4. **Cross-Source Correlation (`correlation.py`)**: Builds an undirected `NetworkX` graph linking entities that co-occur in parsed records or lines. Every edge stores `relationship_type`, human-readable `reason`, `confidence`, and deduplicated `SourceReference` items.
5. **Detection & Gap Analysis (`detection.py`)**: Executes deterministic pattern rules (`RULE-PHISH-01`, `RULE-WEB-01`, `RULE-SOCIAL-01`, `RULE-FRAUD-01`, `RULE-VPN-01`, `RULE-AD-01`, `RULE-EXFIL-01`, `RULE-TOKEN-01`, `RULE-EXT-01`) with dynamic archive size formatting, plus gap checks (`GAP-FW-01`, `GAP-AUTH-01`), computing an explainable `0-100` risk score.
6. **Suspect Profiling, Evaluation & Reporting (`correlation.py`, `evaluation.py`, `reporting.py`)**: Ranks suspect leads, evaluates against `ground_truth.json` (computing entity & relationship precision/recall/F1, candidate-universe accuracy, event ordering, retrieval %, and range-checked traceability), and exports a multi-page ReportLab PDF with full SHA-256 hashes and complete source citations to `reports/generated/{case_id}_report.pdf`.
