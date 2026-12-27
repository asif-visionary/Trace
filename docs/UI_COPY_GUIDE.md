# Trace UI Copy & Terminology Guide

All pages, components, status badges, tooltips, and reports in Trace follow consistent forensic terminology so investigators do not encounter conflicting stage labels or overclaimed automated inferences.

## Core Terminology
- **Investigation**: An overall digital forensics case (either a seeded scenario such as `CYB-2026-014` or `CYB-2026-029`, or an investigator-created custom investigation).
- **Evidence**: Original uploaded or seeded digital artifacts retained in immutable storage with pre-parse SHA-256 verification.
- **Evidence file**: An individual ingested file artifact listed in the Evidence Vault inventory.
- **Entity**: A canonicalized extracted indicator or object (IPv4/IPv6, MAC, email, phone, URL, domain, employee ID, account, UPI ID, transaction ID, token identifier, filename, username, profile URL).
- **Relationship**: An explainable cross-source or record-level link between two entities backed by explicit provenance citations and a confidence score.
- **Event**: A timestamped activity containing preserved raw timestamps alongside UTC and source-specific clock-corrected timestamps displayed in `Asia/Kolkata`.
- **Finding**: A deterministic, rule-based investigative observation backed by evidence citations. Treated strictly as an investigative lead, never proof of guilt.
- **Evidence gap**: Missing expected corroboration (for example, firewall traffic absent during cloud exfiltration) marked for investigator review.

## Evidence Intake Workflow Labels
The Evidence Vault wizard uses a strictly numbered four-stage flow (`1/4` through `4/4`):
1. `1/4 — Investigation Details`: Investigation Name, Investigation Type, Primary Evidence Category (default `MIXED EVIDENCE`), and Description.
2. `2/4 — Add Evidence`: Drag-and-drop file selection, detected format, file size, per-file evidence category, and capability badge.
3. `3/4 — Review and Configure`: Registered parser summary, warnings, CSV/JSON/XLSX field mapping with 10-row sample preview, and tabular `Source file | Offset | Unit | Timezone` clock-offset editor (optional Advanced JSON toggle).
4. `4/4 — Confirm and Analyze`: Verification summary and single primary action **`Process Evidence`**.

## Support Levels
- **FULLY SUPPORTED**: End-to-end parsing, timestamp normalization, entity extraction, and line/locator provenance verified.
- **PARTIALLY SUPPORTED**: Structured metadata extraction with documented boundaries (for example, offline PCAP packet headers without decryption, image EXIF metadata without OCR if Tesseract is absent, or encrypted WhatsApp backups requiring user-provided keys).
- **NOT SUPPORTED**: Format rejected cleanly with an explanation (for example, raw disk images or executables).

## Writing Rules
- Use active, clear technical English without marketing superlatives.
- Never describe deterministic rule outputs as "AI-powered" or definitive proof of wrongdoing.
- Preserve `"Trace"` across all UI pages, reports, and headers.
