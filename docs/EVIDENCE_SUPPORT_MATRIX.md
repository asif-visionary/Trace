# Trace — Evidence Support & Capability Matrix

This document reflects the live backend registry (`GET /api/evidence/capabilities` in `backend/app/services/capabilities.py`). No format is marked **FULLY SUPPORTED** unless its parser, provenance tracking, entity extraction, and automated tests are implemented in this repository.

## Support Level Definitions
- **FULLY SUPPORTED**: Native deterministic parser extracts structured records/text, exact source locations, entities, and timeline/correlation links without extra software.
- **PARTIALLY SUPPORTED**: Meaningful metadata, partial records, or generic regex line extraction succeeds; full semantic recovery has documented boundaries (e.g., encrypted payloads, unconfigured OCR, proprietary tables).
- **NOT SUPPORTED**: Unsupported proprietary or raw binary container; rejected explicitly with safe export guidance.

---

## Capability Matrix by Category

| Category | Evidence Type | Extensions | Parser Used | Support Level | Extractable Information | Known Limitations / Dependencies |
|---|---|---|---|---|---|---|
| **EMAIL** | Single RFC-822 Email | `.eml` | `email.parser` | **FULLY SUPPORTED** | Sender, To, CC, BCC, Reply-To, Subject, Message-ID, Received IPs, timestamps, URLs, attachment metadata & safe text snippets | S/MIME/PGP encrypted payloads are not decrypted. |
| **EMAIL** | Multi-message Mailbox Archive | `.mbox` | `email.parser` + mbox boundary scanner | **FULLY SUPPORTED** | Envelope split with 1-based line spans, headers, IPs, URLs, attachment metadata | Binary attachments never executed. |
| **EMAIL** | Microsoft Outlook Containers | `.pst`, `.ost` | None | **NOT SUPPORTED** | None natively | Export via external `libpst`/`readpst` to `.eml`/`.mbox`/`.csv`. |
| **COMMUNICATION** | CDR, SMS, WhatsApp & Chat | `.csv`, `.json`, `.ndjson`, `.txt`, `.log`, `.xml` | `cdr_sms_whatsapp_parser` | **FULLY SUPPORTED** | Caller/callee numbers, duration, WhatsApp Android/iOS, Android SMS XML (`<sms>`), sender/receiver pairs | Unfamiliar CSV CDR columns use the Field Mapping wizard. |
| **FINANCIAL AND TRANSACTION** | Bank Ledger, UPI & Payment Workbooks | `.csv`, `.json`, `.xlsx` | `pandas` + `openpyxl_financial_parser` | **FULLY SUPPORTED** | Accounts, UPI IDs, TXN/reference IDs, amounts, sender/receiver, XLSX `Sheet!Row` provenance | `.xlsm` VBA macros are ignored and never executed. |
| **NETWORK** | Firewall, Proxy, DNS & VPN Logs | `.log`, `.txt`, `.csv`, `.json`, `.ndjson` | `structured_network_log_parser` | **FULLY SUPPORTED** | Src/Dst IPv4/IPv6, ports, protocol, HTTP methods, DNS domains, per-source drift offsets | Unstructured text falls back to regex matching. |
| **NETWORK** | Offline Packet Captures | `.pcap`, `.pcapng` | `scapy_offline_rdpcap` | **PARTIALLY SUPPORTED** | Frame numbers, timestamps, IPv4/IPv6, TCP/UDP ports, cleartext DNS queries (`DNSQR`) | Offline metadata only (5,000 packet cap); TLS payloads not decrypted; no live capture. |
| **DIGITAL DEVICE** | AD, USB & Device Triage Logs | `.log`, `.txt`, `.csv`, `.json` | `device_triage_parser` | **FULLY SUPPORTED** | Employee IDs, MACs, device/USB IDs, IPs, AD event IDs | Credential secrets are masked/excluded. |
| **DIGITAL DEVICE** | Chrome / Firefox Browser History | `.sqlite`, `.db` | `sqlite3_readonly_browser_parser` | **PARTIALLY SUPPORTED** | Read-only `urls`, `downloads`, `moz_places` with `table:rowid` provenance | Strictly read-only (`?mode=ro`). Excludes `cookies`, `logins`, and autofill tables. |
| **DIGITAL DEVICE** | Raw Forensic Disk Images | `.e01`, `.dd`, `.raw`, `.img` | None | **NOT SUPPORTED** | None | Raw sector/MFT carving is out of MVP scope; use The Sleuth Kit first. |
| **DOCUMENT AND FILE** | Text-Based PDF Documents | `.pdf` | `pypdf_document_parser` | **FULLY SUPPORTED** | Per-page text, embedded `/URI` links, author/creation metadata, 1-based page refs | Image-only scanned PDFs return a `partial` notice when OCR is absent. |
| **DOCUMENT AND FILE** | Word & Excel Documents | `.docx`, `.xlsx` | `python-docx` + `openpyxl` | **FULLY SUPPORTED** | Paragraphs, tables, relationship hyperlinks, sheet names & rows | Resave legacy `.doc`/`.xls` to `.docx`/`.xlsx`. |
| **DOCUMENT AND FILE** | Images & Screenshots | `.jpg`, `.jpeg`, `.png` | `Pillow EXIF` | **PARTIALLY SUPPORTED** | Image format, pixel dimensions, non-sensitive EXIF tags | OCR text extraction disabled unless Tesseract + `pytesseract` are installed. |
| **SOCIAL MEDIA AND ONLINE ACTIVITY** | Authorized Public Profile/Post Exports | `.csv`, `.json`, `.ndjson`, `.txt` | `social_export_parser` | **FULLY SUPPORTED** | Handles, profile URLs, posts, comments, shared URLs, phones & payment handles | No live scraping, private account access, or API credentials. |
| **CUSTOM DATASET** | Custom Structured CSV / JSON / NDJSON | `.csv`, `.json`, `.ndjson` | `custom_schema_inspector_and_mapper` | **FULLY SUPPORTED** (with mapping UI) | Nested JSON flattening, 10-row sample, 28 canonical field mappers, timezone/timestamp config | Unknown headers trigger `mapping_required` confirmation. |
| **CUSTOM DATASET** | Generic Plain Text / Log Files | `.txt`, `.log` | `generic_line_entity_parser` | **PARTIALLY SUPPORTED** | Regex entities & ISO timestamps with exact 1-based line numbers | Semantic fields require structured columns or `key=value` formatting. |
