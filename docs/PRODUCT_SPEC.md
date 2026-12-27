# Trace Product Specification

## 1. Overview
Trace is an Intelligent Cybercrime Investigation and Digital Evidence Correlation System built for **PS01**. It provides a React + TypeScript investigation workstation backed by a Python + FastAPI forensic engine. It ingests heterogeneous digital evidence artifacts, preserves cryptographic integrity, extracts and normalizes forensic identifiers with exact 1-based line provenance, reconstructs clock-drift-corrected timelines, builds cross-source entity correlation graphs, detects suspicious patterns and evidence gaps via deterministic rules, evaluates accuracy against labelled ground truth, and exports complete source-linked PDF investigation reports.

## 2. Implemented Scope
- **Backend Investigation Engine (`backend/app/`)**:
  - Python + FastAPI REST API with CORS support for local Vite development.
  - Two complete synthetic investigation scenarios (`scenario_a` and `scenario_b`) with labelled `ground_truth.json`.
  - Multi-format evidence ingestion (`CSV`, `JSON`, `LOG`, `TXT`, `EML`) and immutable upload preservation.
  - Quantitative ground-truth evaluation (including entity and relationship precision/recall/F1 and candidate-universe accuracy) and multi-page ReportLab PDF export.
  - Automated `pytest` verification suite (22 tests).
- **Frontend Investigation Workstation (`frontend/src/`)**:
  - React 19 + TypeScript + Vite + Tailwind CSS (`@tailwindcss/vite`) application with React Router navigation.
  - 8 functional pages: Overview, Evidence Vault, Entity Explorer, Correlation Graph (`@xyflow/react`), Event Timeline, Findings, Investigation Reports, and Performance Evaluation (`Recharts`).
- **Explicit Non-Goals (MVP)**:
  - Authentication, RBAC, external databases, live network scanning, malware execution, and paid external AI APIs.

## 3. Supported Investigation Scenarios
1. **Scenario A — Phishing and UPI Fraud (`scenario_a`)**:
   - Phishing email delivery (`phishing_email.eml`), malicious URL access and credential POST (`web_access.log`), social-engineering chat contact (`chat_export.txt`), suspicious UPI collect and mule cash-out (`bank_transactions.csv`), and victim device forensic notes (`device_notes.txt`).
2. **Scenario B — After-Hours Insider Data Theft & Account Takeover (`scenario_b`)**:
   - Failed/successful after-hours VPN logins (`vpn_auth.csv` with +120s clock skew), firewall VPN tunnel activity (`firewall.log`), Active Directory logon and privilege assignment (`active_directory.log`), bulk cloud archive downloads and unauthorized external download (`cloud_audit.json`), chat API token sharing (`chat_export.txt`), and missing perimeter firewall corroboration for external IP `203.0.113.88`.

## 4. Core Functional Requirements
- **Evidence Preservation & Hashing**: Compute full 64-character SHA-256 hashes for all ingested files and preserve uploaded bytes without overwriting existing files.
- **1-Based Line Traceability**: Every extracted entity, graph edge, finding, and PDF claim must reference an actual `file_name` and valid 1-based `(line_number, line_end)` span within file line bounds.
- **Time Handling**: Normalize all timestamps internally to UTC, apply source-specific clock offsets only to configured sources, retain raw timestamps verbatim, and format display timestamps in `Asia/Kolkata`.
- **Explainable Investigation Leads**: Deterministic rule triggers, risk score breakdown, and explicit non-proof legal disclaimers.
