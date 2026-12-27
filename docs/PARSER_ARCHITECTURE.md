# Trace — Multi-Source Parser Architecture

## Overview
Trace extends a unified deterministic pipeline (`pipeline.py`) across both built-in demonstration scenarios and arbitrary multi-source uploaded cases:

1. **Integrity First (`integrity.py`)**: Raw bytes are hashed (`SHA-256`) and written read-only to `backend/uploads/{case_id}/` using `sanitize_filename()` and non-overwriting disambiguation before any parser runs. Uploads exceeding `MAX_UPLOAD_BYTES` (25 MB) are rejected cleanly.
2. **Modular Parser Dispatch (`ingestion.py` + `parsers_extended.py` + `mapping.py`)**:
   - **Text & Structured Feeds**: CSV (`pandas`), JSON/Nested JSON (`json_flattening_parser`), NDJSON line-by-line fallback, EML/MBOX (`email.parser`), Android SMS XML (`xml.etree.ElementTree`), WhatsApp Android/iOS exports, and `key=value`/HTTP logs.
   - **Office & Document Artifacts**: XLSX (`openpyxl` read-only `data_only=True`), PDF (`pypdf` per-page text + `/URI` hyperlink extraction), DOCX (`python-docx` paragraphs, tables, and hyperlink relationships).
   - **Network & Device Artifacts**: PCAP/PCAPNG (`scapy.utils.rdpcap` strictly offline with packet cap of 5,000 packets), Browser History SQLite (`sqlite3` read-only URI `?mode=ro` reading Chrome `urls`/`downloads` and Firefox `moz_places` while skipping `cookies`/`logins`), and Image Metadata (`Pillow` EXIF/dimensions, with runtime-checked optional OCR).
3. **Normalised Provenance (`SourceReference`)**: Every extracted entity, edge, and finding keeps exact provenance via `(file_name, line_number, line_end, location_type, location_label)` such as `Sheet!Row`, `Page N`, `Paragraph N`, `Frame #N`, or `urls:rowid=N`.
4. **Secret Masking (`redact_sensitive_secrets`)**: Password, bearer token, and secret cookie key-value pairs are masked in generated snippets/previews while synthetic forensic token identifiers (`TOK-*`) remain traceable.
5. **Shared Correlation & Detection (`correlation.py`, `detection.py`)**: Extracted occurrences feed one unified NetworkX graph, UTC/IST timeline builder, rule engine (including `RULE-CDR-01`, `RULE-FIN-02`, `RULE-NET-01`, `RULE-DEV-01`, `RULE-SOCMED-01`, `RULE-WA-01`, `RULE-SMS-01`, `RULE-EMAIL-01`), and ReportLab PDF exporter.
