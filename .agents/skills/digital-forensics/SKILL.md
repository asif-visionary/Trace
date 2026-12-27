
---
name: digital-forensics
description: Use when building, debugging or testing evidence ingestion, entity extraction, digital forensic correlation, source traceability, timelines, clock drift correction and evidence reporting in Trace.
---

# Digital Forensics Skill

When handling an investigation:

1. Identify the scenario and its evidence sources.
2. Preserve original evidence bytes.
3. Calculate SHA-256 for every evidence file.
4. Parse records according to their file formats.
5. Record actual source file and line numbers.
6. Extract and normalise relevant entities.
7. Identify cross-source relationships.
8. Assign explainable confidence scores.
9. Normalise timestamps to UTC.
10. Apply configured source-specific clock offsets.
11. Reconstruct chronological event sequences.
12. Apply suspicious activity detection rules.
13. Identify missing corroborating evidence.
14. Link all findings to supporting evidence.
15. Calculate metrics using labelled ground truth.
16. Generate an investigation report.

Never treat a correlation as proof of identity or guilt.

Never generate fabricated line numbers, confidence values
or performance measurements.

Every finding must be independently reviewable.
