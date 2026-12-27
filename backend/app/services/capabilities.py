"""Central backend Evidence Capability Matrix and runtime parser diagnostics."""

from __future__ import annotations

import importlib.util
import shutil

from app.core.config import settings
from app.core.constants import (
    CANONICAL_FIELDS,
    SUPPORT_LEVEL_FULLY,
    SUPPORT_LEVEL_PARTIAL,
    SUPPORT_LEVEL_UNSUPPORTED,
    SUPPORTED_EXTENSIONS,
    TASK4_CATEGORIES,
)
from app.services.parsers.whatsapp_parser import (
    find_wtsexporter_executable,
    has_android_backup_crypto_deps,
)
from app.schemas.investigation import EvidenceCapabilitiesResponse, EvidenceCapabilityItem


def is_ocr_available() -> bool:
    """Return True only when both Tesseract binary and pytesseract package are genuinely available."""
    return shutil.which("tesseract") is not None and importlib.util.find_spec("pytesseract") is not None


def _has_pkg(pkg_name: str) -> bool:
    return importlib.util.find_spec(pkg_name) is not None


def get_evidence_capabilities() -> EvidenceCapabilitiesResponse:
    """Build the authoritative central evidence capability matrix from live backend runtime checks."""
    ocr_ready = is_ocr_available()
    has_openpyxl = _has_pkg("openpyxl")
    has_pypdf = _has_pkg("pypdf")
    has_docx = _has_pkg("docx")
    has_pillow = _has_pkg("PIL")
    has_scapy = _has_pkg("scapy")

    items: list[EvidenceCapabilityItem] = [
        # 1. EMAIL
        EvidenceCapabilityItem(
            capability_id="email-eml",
            evidence_category="EMAIL",
            evidence_type="Single RFC-822 Email (.eml)",
            supported_extensions=[".eml"],
            parser_used="email.parser (Python stdlib)",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Sender, Recipient, CC, BCC, Reply-To, Subject, Message-ID",
                "Received relay headers & originating IPs",
                "Timestamps normalized to UTC / IST",
                "Embedded URLs & safe text-attachment metadata (no execution)",
            ],
            known_limitations=["Encrypted S/MIME or PGP bodies are not decrypted."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="email-mbox",
            evidence_category="EMAIL",
            evidence_type="Mailbox Archive (.mbox)",
            supported_extensions=[".mbox"],
            parser_used="email.parser + mbox boundary scanner",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Multi-message envelope splitting with 1-based line provenance",
                "From, To, CC, BCC, Reply-To, Subject, Received headers",
                "Originating IPs, embedded URLs, attachment filenames & sizes",
            ],
            known_limitations=["Binary/macro attachments are inventoried as metadata only and never executed."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="email-pst-ost",
            evidence_category="EMAIL",
            evidence_type="Microsoft Outlook Mailbox (.pst / .ost)",
            supported_extensions=[".pst", ".ost"],
            parser_used="None (Proprietary binary container)",
            support_level=SUPPORT_LEVEL_UNSUPPORTED,
            extractable_information=[],
            known_limitations=[
                "Proprietary Outlook binary containers are not parsed natively in this MVP.",
                "Export messages to .eml, .mbox, or structured .csv before uploading.",
            ],
            manual_mapping_required=False,
            additional_software_required="libpst / readpst external converter to .mbox or .eml",
        ),
        # 2. COMMUNICATION
        EvidenceCapabilityItem(
            capability_id="comm-cdr-sms-chat",
            evidence_category="COMMUNICATION",
            evidence_type="Call Detail Records (CDR), SMS & Messaging Exports",
            supported_extensions=[".csv", ".json", ".ndjson", ".txt", ".log", ".xml"],
            parser_used="cdr_sms_whatsapp_parser",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Caller/callee numbers, call duration, timestamps & direction",
                "Android & iOS WhatsApp chat exports (.txt/.csv/.json)",
                "Android SMS Backup & Restore (.xml) & CSV/JSON SMS logs",
                "Common suspicious contact & multi-caller convergence",
            ],
            known_limitations=["Unfamiliar CSV CDR column layouts require confirmation in the Field Mapping wizard."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="comm-whatsapp-exporter",
            evidence_category="COMMUNICATION",
            evidence_type="WhatsApp Chat Exporter (Exported .txt & Unencrypted Android/iOS DBs)",
            supported_extensions=[".txt", ".db", ".sqlite"],
            parser_used=(
                "whatsapp-chat-exporter==0.13.1 (wtsexporter)"
                if find_wtsexporter_executable()
                else "Unavailable (wtsexporter missing)"
            ),
            support_level=(
                SUPPORT_LEVEL_FULLY if find_wtsexporter_executable() else SUPPORT_LEVEL_UNSUPPORTED
            ),
            extractable_information=[
                "Chat identifiers, chat names, participants, senders & recipients",
                "Messages, timestamps, call records, attachment references & embedded URLs/phones",
                "Source locators by physical line number or message sequence ID",
            ],
            known_limitations=[
                "Encrypted iOS backups and key-protected databases require prior authorized decryption.",
                "Isolated subprocess execution only (never shell=True); media binaries are not executed.",
            ],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="comm-whatsapp-crypt",
            evidence_category="COMMUNICATION",
            evidence_type="Encrypted WhatsApp Android Backups (.crypt12 / .crypt14 / .crypt15)",
            supported_extensions=[".crypt12", ".crypt14", ".crypt15"],
            parser_used="whatsapp-chat-exporter==0.13.1 (android_backup optional)",
            support_level=SUPPORT_LEVEL_PARTIAL,
            extractable_information=[
                "Decrypted Android msgstore messages when user supplies an authorized key",
            ],
            known_limitations=[
                "Requires optional pycryptodome + javaobj-py3 (android_backup group) AND explicit user-provided key at upload.",
                "Keys are never stored in PostgreSQL, written to logs, or retained on disk."
                + (
                    ""
                    if has_android_backup_crypto_deps()
                    else " (Note: optional android_backup packages are not currently installed.)"
                ),
            ],
            manual_mapping_required=False,
            additional_software_required=None if has_android_backup_crypto_deps() else "pycryptodome & javaobj-py3",
        ),
        # 3. FINANCIAL AND TRANSACTION
        EvidenceCapabilityItem(
            capability_id="fin-transactions",
            evidence_category="FINANCIAL AND TRANSACTION",
            evidence_type="Bank Ledger, UPI Transfers & XLSX Payment Workbooks",
            supported_extensions=[".csv", ".json", ".xlsx"],
            parser_used="pandas + openpyxl_financial_parser" if has_openpyxl else "pandas_csv_json",
            support_level=SUPPORT_LEVEL_FULLY if has_openpyxl else SUPPORT_LEVEL_PARTIAL,
            extractable_information=[
                "Bank account numbers, UPI IDs, Transaction IDs & gateway/reference numbers",
                "Transfer amounts, currency, sender/beneficiary accounts & timestamps",
                "Multi-transaction fan-in to shared accounts/UPI IDs & invoice linkage",
            ],
            known_limitations=["Macro-enabled .xlsm VBA scripts are ignored and never executed."],
            manual_mapping_required=False,
        ),
        # 4. NETWORK
        EvidenceCapabilityItem(
            capability_id="net-logs",
            evidence_category="NETWORK",
            evidence_type="Firewall, Web Proxy, DNS & VPN Authentication Logs",
            supported_extensions=[".log", ".txt", ".csv", ".json", ".ndjson"],
            parser_used="structured_network_log_parser",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Source/destination IPv4 & IPv6, ports, protocol & HTTP methods/URLs",
                "DNS queries, domain names, firewall actions & timestamps",
                "Per-source clock-drift offset correction (preserving raw timestamps)",
            ],
            known_limitations=["Unstructured custom log formats fall back to line-by-line regex extraction."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="net-pcap",
            evidence_category="NETWORK",
            evidence_type="Offline Packet Capture Metadata (.pcap / .pcapng)",
            supported_extensions=[".pcap", ".pcapng"],
            parser_used="scapy_offline_rdpcap" if has_scapy else "Unavailable (scapy missing)",
            support_level=SUPPORT_LEVEL_PARTIAL if has_scapy else SUPPORT_LEVEL_UNSUPPORTED,
            extractable_information=[
                "Frame numbers (1-based), packet timestamps, transport protocol",
                "Source IP, Destination IP, Source/Destination ports",
                "Cleartext DNS query names (DNSQR) & connection metadata",
            ],
            known_limitations=[
                "Strictly offline header metadata only (capped at 5,000 packets); encrypted TLS payloads are not decrypted.",
                "Live network sniffing is intentionally disabled.",
            ],
            manual_mapping_required=False,
            additional_software_required=None if has_scapy else "scapy Python package",
        ),
        # 5. DIGITAL DEVICE
        EvidenceCapabilityItem(
            capability_id="dev-logs",
            evidence_category="DIGITAL DEVICE",
            evidence_type="Workstation AD, USB, Application & Device Triage Logs",
            supported_extensions=[".log", ".txt", ".csv", ".json"],
            parser_used="device_triage_parser",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Device IDs, workstation names, MAC addresses, employee/user IDs",
                "USB connection notices, Active Directory logons & file access timestamps",
            ],
            known_limitations=["Credentials, password hashes, and auth secrets are never extracted or exposed."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="dev-sqlite-browser",
            evidence_category="DIGITAL DEVICE",
            evidence_type="Chrome / Firefox Browser History Databases (.sqlite / .db)",
            supported_extensions=[".sqlite", ".db"],
            parser_used="sqlite3_readonly_browser_parser",
            support_level=SUPPORT_LEVEL_PARTIAL,
            extractable_information=[
                "Chrome `urls` / `visits` / `downloads` & Firefox `moz_places` / `moz_historyvisits`",
                "Visited URLs, domains, page titles, downloaded file names & UTC timestamps",
                "Table name & SQLite rowid source provenance",
            ],
            known_limitations=[
                "Opened strictly in read-only mode. Passwords, cookies (`cookies`/`moz_cookies`), and autofill secrets are excluded.",
                "Arbitrary custom SQLite schemas require exporting specific tables as CSV.",
            ],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="dev-disk-image",
            evidence_category="DIGITAL DEVICE",
            evidence_type="Raw Forensic Disk Images (.e01 / .dd / .raw)",
            supported_extensions=[".e01", ".dd", ".raw", ".img"],
            parser_used="None (Out of MVP scope)",
            support_level=SUPPORT_LEVEL_UNSUPPORTED,
            extractable_information=[],
            known_limitations=["Full disk imaging, NTFS MFT carving, and deleted-sector recovery are outside this MVP."],
            manual_mapping_required=False,
            additional_software_required="The Sleuth Kit / FTK Imager to extract logs/SQLite files first",
        ),
        # 6. DOCUMENT AND FILE
        EvidenceCapabilityItem(
            capability_id="doc-pdf",
            evidence_category="DOCUMENT AND FILE",
            evidence_type="Text-Based PDF Documents & Invoices (.pdf)",
            supported_extensions=[".pdf"],
            parser_used="pypdf_document_parser" if has_pypdf else "Unavailable (pypdf missing)",
            support_level=SUPPORT_LEVEL_FULLY if has_pypdf else SUPPORT_LEVEL_UNSUPPORTED,
            extractable_information=[
                "Per-page extracted text with 1-based page provenance",
                "Embedded annotation hyperlinks (/URI), PDF Creator/Author metadata",
                "Invoice account numbers, UPI IDs, transaction IDs & URLs",
            ],
            known_limitations=["Image-only scanned PDFs return a partial warning unless OCR is installed."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="doc-docx-xlsx",
            evidence_category="DOCUMENT AND FILE",
            evidence_type="Word Documents (.docx) & Excel Workbooks (.xlsx)",
            supported_extensions=[".docx", ".xlsx"],
            parser_used="python-docx + openpyxl" if (has_docx and has_openpyxl) else "Unavailable",
            support_level=SUPPORT_LEVEL_FULLY if (has_docx and has_openpyxl) else SUPPORT_LEVEL_UNSUPPORTED,
            extractable_information=[
                "DOCX paragraphs, tables, embedded hyperlinks & author/created/modified metadata",
                "XLSX sheet names, column headers, cell values & Sheet!Row provenance",
            ],
            known_limitations=["Legacy binary `.doc` / `.xls` formats should be resaved as `.docx` / `.xlsx`."],
            manual_mapping_required=False,
        ),
        EvidenceCapabilityItem(
            capability_id="doc-image-exif",
            evidence_category="DOCUMENT AND FILE",
            evidence_type="Image Files & Screenshots (.jpg / .jpeg / .png)",
            supported_extensions=[".jpg", ".jpeg", ".png"],
            parser_used="Pillow EXIF metadata" + (" + pytesseract OCR" if ocr_ready else ""),
            support_level=SUPPORT_LEVEL_FULLY if ocr_ready else SUPPORT_LEVEL_PARTIAL,
            extractable_information=[
                "Image format, pixel dimensions, color mode & non-sensitive EXIF camera/timestamp tags",
                "Text extraction (OCR) ONLY when Tesseract OCR is installed" if ocr_ready else "Metadata only (no OCR engine detected)",
            ],
            known_limitations=[
                "Installed OCR engine active." if ocr_ready else "OCR engine (Tesseract) is not installed; pixel text extraction is disabled and never fabricated."
            ],
            manual_mapping_required=False,
            additional_software_required=None if ocr_ready else "Tesseract OCR binary + pytesseract",
        ),
        # 7. SOCIAL MEDIA AND ONLINE ACTIVITY
        EvidenceCapabilityItem(
            capability_id="social-public-export",
            evidence_category="SOCIAL MEDIA AND ONLINE ACTIVITY",
            evidence_type="Authorized Public Social Media & Profile Exports",
            supported_extensions=[".csv", ".json", ".ndjson", ".txt"],
            parser_used="social_export_parser + field_mapper",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Public usernames/handles, profile URLs, posts, comments & timestamps",
                "Shared URLs, mentioned phone numbers, account/UPI payment identifiers",
                "Cross-profile phone, account & URL linkage",
            ],
            known_limitations=["No live scraping, authentication bypass, or external social API calls performed."],
            manual_mapping_required=False,
        ),
        # 8. CUSTOM DATASET
        EvidenceCapabilityItem(
            capability_id="custom-structured-csv-json",
            evidence_category="CUSTOM DATASET",
            evidence_type="Custom Structured Datasets (CSV, JSON, Nested JSON, NDJSON)",
            supported_extensions=[".csv", ".json", ".ndjson"],
            parser_used="custom_schema_inspector_and_mapper",
            support_level=SUPPORT_LEVEL_FULLY,
            extractable_information=[
                "Automatic header inspection, JSON key flattening & 10-row sample preview",
                "Suggested & user-confirmed canonical field mapping (28 canonical fields)",
                "Configurable timestamp format, timezone & unmapped raw attribute retention",
            ],
            known_limitations=["Unfamiliar columns require investigator confirmation for semantic correlation; raw text entities remain extractable."],
            manual_mapping_required=True,
        ),
        EvidenceCapabilityItem(
            capability_id="custom-unstructured-text",
            evidence_category="CUSTOM DATASET",
            evidence_type="Custom Plain Text & Application Logs (.txt / .log)",
            supported_extensions=[".txt", ".log"],
            parser_used="generic_line_entity_parser",
            support_level=SUPPORT_LEVEL_PARTIAL,
            extractable_information=[
                "Line-by-line entity extraction (IPv4/IPv6, MAC, URLs, phones, accounts, tokens, emails)",
                "ISO-8601 / common timestamp extraction with configurable timezone",
            ],
            known_limitations=["Custom non-key=value prose relies on regex entity matching rather than structured fields."],
            manual_mapping_required=False,
        ),
    ]

    return EvidenceCapabilitiesResponse(
        categories=list(TASK4_CATEGORIES),
        support_levels=[SUPPORT_LEVEL_FULLY, SUPPORT_LEVEL_PARTIAL, SUPPORT_LEVEL_UNSUPPORTED],
        supported_extensions=sorted(SUPPORTED_EXTENSIONS),
        canonical_fields=list(CANONICAL_FIELDS),
        ocr_engine_available=ocr_ready,
        max_upload_bytes=settings.MAX_UPLOAD_BYTES,
        capabilities=items,
    )
