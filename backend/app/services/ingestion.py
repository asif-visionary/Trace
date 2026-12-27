"""Multi-format evidence ingestion (CSV, JSON, LOG, TXT, EML) with 1-based line provenance."""

from __future__ import annotations

import email
import email.policy
import io
import json
import re
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pandas as pd

from app.core.config import settings
from app.core.constants import SUPPORT_LEVEL_FULLY, SUPPORT_LEVEL_PARTIAL, SUPPORT_LEVEL_UNSUPPORTED, SUPPORTED_EXTENSIONS
from app.schemas.investigation import (
    EvidenceFileInfo,
    FieldMappingConfig,
    InspectFilePreview,
    ParsedRecord,
)
from app.services.integrity import compute_sha256_bytes, compute_sha256_file
from app.services.mapping import (
    flatten_json_dict,
    redact_sensitive_secrets,
    requires_manual_mapping,
    suggest_field_mappings,
)
from app.services.parsers.whatsapp_parser import (
    looks_like_whatsapp_exported_text,
    parse_whatsapp_database_or_backup,
    parse_whatsapp_exported_text,
)
from app.services.parsers_extended import (
    parse_docx_file,
    parse_image_file,
    parse_pcap_file,
    parse_pdf_file,
    parse_sqlite_browser_file,
    parse_xlsx_file,
    support_level_for_extension,
)

_BINARY_EXTENSIONS: set[str] = {
    ".xlsx",
    ".pdf",
    ".docx",
    ".jpg",
    ".jpeg",
    ".png",
    ".sqlite",
    ".db",
    ".pcap",
    ".pcapng",
    ".crypt12",
    ".crypt14",
    ".crypt15",
}

_ISO_TS_RE = re.compile(
    r"(\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)"
)
_KV_RE = re.compile(r"\b([A-Za-z_][A-Za-z0-9_]*)=(\"[^\"]*\"|[^\s]+)")
_HTTP_METHOD_RE = re.compile(r'"(GET|POST|PUT|DELETE|PATCH)\s+([^\s"]+)\s+HTTP/[\d.]+"\s+(\d{3})')
_CHAT_LINE_RE = re.compile(r"^\[([^\]]+)\]\s+([^:]+?):\s*(.+)$")
_WHATSAPP_ANDROID_RE = re.compile(
    r"^(\d{1,4}[/-]\d{1,2}[/-]\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\s*[-–]\s*([^:]+?):\s*(.+)$"
)
_WHATSAPP_ANDROID_SYS_RE = re.compile(
    r"^(\d{1,4}[/-]\d{1,2}[/-]\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\s*[-–]\s*(.+)$"
)
_WHATSAPP_IOS_RE = re.compile(
    r"^\[(\d{1,2}[/-]\d{1,2}[/-]\d{2,4},\s*\d{1,2}:\d{2}(?::\d{2})?(?:\s*[APap][Mm])?)\]\s+([^:]+?):\s*(.+)$"
)


@dataclass
class IngestedFile:
    """In-memory representation of one ingested evidence file and its parsed records."""

    info: EvidenceFileInfo
    raw_lines: list[str]
    records: list[ParsedRecord] = field(default_factory=list)
    skipped_email_header_lines: set[int] = field(default_factory=set)


def _decode_bytes(raw_bytes: bytes) -> tuple[str, list[str]]:
    warnings: list[str] = []
    try:
        return raw_bytes.decode("utf-8"), warnings
    except UnicodeDecodeError:
        warnings.append("File was not valid UTF-8; decoded with replacement characters.")
        return raw_bytes.decode("utf-8", errors="replace"), warnings


def _find_json_array_object_spans(raw_text: str) -> list[tuple[int, int]]:
    """
    Scan raw JSON array text to locate exact 1-based (start_line, end_line)
    for each top-level object inside the array.
    """
    spans: list[tuple[int, int]] = []
    in_string = False
    escape = False
    array_depth = 0
    obj_depth = 0
    current_start_line: int | None = None
    line_num = 1

    for ch in raw_text:
        if ch == "\n":
            line_num += 1
            continue
        if escape:
            escape = False
            continue
        if ch == "\\" and in_string:
            escape = True
            continue
        if ch == '"':
            in_string = not in_string
            continue
        if in_string:
            continue

        if ch == "[" and obj_depth == 0:
            array_depth += 1
        elif ch == "]" and obj_depth == 0:
            array_depth = max(0, array_depth - 1)
        elif ch == "{" and array_depth >= 1:
            if obj_depth == 0:
                current_start_line = line_num
            obj_depth += 1
        elif ch == "}" and array_depth >= 1:
            obj_depth -= 1
            if obj_depth == 0 and current_start_line is not None:
                spans.append((current_start_line, line_num))
                current_start_line = None

    return spans


def _normalize_mapped_timestamp(
    raw_ts: str | None,
    ts_format: str | None = None,
    tz_name: str = "UTC",
) -> str | None:
    """If custom format/timezone is specified for a dataset, normalize raw timestamp to ISO UTC string."""
    if not raw_ts or not str(raw_ts).strip():
        return None
    text = str(raw_ts).strip()
    if not ts_format and tz_name in {"UTC", ""}:
        return text
    try:
        if ts_format:
            dt = datetime.strptime(text, ts_format)
        else:
            from dateutil import parser as _dp
            dt = _dp.parse(text)
        if dt.tzinfo is None:
            tz_obj = ZoneInfo(tz_name or "UTC")
            dt = dt.replace(tzinfo=tz_obj)
        return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    except Exception:
        return text


def _apply_field_mapping_to_row(
    row_dict: dict[str, Any],
    mapping: FieldMappingConfig | None,
) -> dict[str, Any]:
    """Copy raw row attributes and inject mapped canonical field aliases without deleting originals."""
    enriched = dict(row_dict)
    if not mapping or not mapping.field_map:
        return enriched
    for raw_col, canonical in mapping.field_map.items():
        if not canonical or canonical == "__ignore__":
            continue
        if raw_col in row_dict and row_dict[raw_col] not in (None, ""):
            val = row_dict[raw_col]
            enriched[canonical] = val
            # Populate compatibility aliases for downstream parsers/timeline
            if canonical == "event_timestamp":
                enriched["_mapped_timestamp"] = _normalize_mapped_timestamp(
                    str(val), mapping.timestamp_format, mapping.timezone
                )
            elif canonical == "mac_address":
                enriched.setdefault("mac", val)
            elif canonical == "account_number":
                enriched.setdefault("account", val)
            elif canonical == "transaction_amount":
                enriched.setdefault("amount_inr", val)
            elif canonical == "file_name":
                enriched.setdefault("file_name", val)
    return enriched


def _infer_structured_event_type(file_name: str, row_dict: dict[str, Any], default_type: str) -> str:
    """Determine domain event_type from row columns/values without forcing built-in schemas."""
    lower_name = file_name.lower()
    lower_cols = {k.lower() for k in row_dict.keys()}
    explicit = row_dict.get("event_type") or row_dict.get("action") or row_dict.get("type")
    if explicit and str(row_dict.get("channel", "")).lower() not in {"whatsapp", "sms"}:
        return str(explicit).upper().replace("-", "_")
    if "whatsapp" in lower_name or str(row_dict.get("platform", "")).lower() == "whatsapp" or str(row_dict.get("channel", "")).lower() == "whatsapp":
        return "WHATSAPP_MESSAGE"
    if "sms" in lower_name or str(row_dict.get("platform", "")).lower() == "sms" or str(row_dict.get("channel", "")).lower() == "sms" or {"address", "body"}.issubset(lower_cols):
        return "SMS_MESSAGE"
    if "email" in lower_name or {"subject", "from"}.issubset(lower_cols) or {"subject", "sender"}.issubset(lower_cols):
        return "EMAIL_MESSAGE"
    if {"caller", "callee"}.intersection(lower_cols) or "cdr" in lower_name:
        return "CDR_CALL"
    if {"upi_id", "transaction_id", "account_number", "from_account", "to_account"}.intersection(lower_cols) or "upi" in lower_name:
        return "FINANCIAL_TRANSACTION"
    if {"username", "profile_url", "post_text"}.intersection(lower_cols) or "social" in lower_name:
        return "SOCIAL_POST"
    if {"source_ip", "destination_ip", "dns_query", "domain"}.intersection(lower_cols) and not "vpn" in lower_name:
        return "NETWORK_FLOW"
    return default_type


def _infer_domain_category(file_name: str, file_type: str, records: list[ParsedRecord], override: str | None = None) -> str:
    """Classify a file into one of the 8 Task 4 domain categories."""
    if override:
        return override
    lname = file_name.lower()
    ft = file_type.lower()
    ets = {r.event_type.upper() for r in records[:20]}
    if ft in {"eml", "mbox"} or "EMAIL_MESSAGE" in ets or "PHISHING_EMAIL_DELIVERY" in ets or "email" in lname:
        return "EMAIL"
    if ft == "xml" or "whatsapp" in lname or "sms" in lname or "cdr" in lname or any(e in ets for e in {"WHATSAPP_MESSAGE", "SMS_MESSAGE", "CDR_CALL", "CHAT_MESSAGE"}):
        return "COMMUNICATION"
    if any(k in lname for k in ("bank", "transaction", "upi", "ledger", "payment", "invoice")) and ft in {"csv", "json", "xlsx", "ndjson"}:
        return "FINANCIAL AND TRANSACTION"
    if "FINANCIAL_TRANSACTION" in ets or "FINANCIAL_XLSX_RECORD" in ets or "UPI_COLLECT" in ets:
        return "FINANCIAL AND TRANSACTION"
    if ft in {"pcap", "pcapng"} or any(k in lname for k in ("firewall", "web_access", "vpn", "dns", "proxy", "netflow", "network")):
        return "NETWORK"
    if any(e.startswith(("PCAP_", "WEB_", "NETWORK_FLOW", "VPN_")) for e in ets):
        return "NETWORK"
    if ft in {"sqlite", "db"} or any(k in lname for k in ("active_directory", "device", "browser", "usb", "endpoint")):
        return "DIGITAL DEVICE"
    if any(e.startswith(("BROWSER_", "AD_EVENT_", "IMAGE_")) for e in ets):
        return "DIGITAL DEVICE"
    if ft in {"pdf", "docx", "xlsx", "jpg", "jpeg", "png"}:
        return "DOCUMENT AND FILE"
    if any(k in lname for k in ("social", "twitter", "instagram", "facebook", "reddit", "profile", "post")) or "SOCIAL_POST" in ets:
        return "SOCIAL MEDIA AND ONLINE ACTIVITY"
    return "CUSTOM DATASET"


def _parse_csv(
    file_name: str,
    raw_text: str,
    raw_lines: list[str],
    mapping: FieldMappingConfig | None = None,
) -> tuple[list[ParsedRecord], str, list[str], bool]:
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    if not raw_text.strip():
        return records, "partial", ["CSV file is empty."], False

    try:
        df = pd.read_csv(io.StringIO(raw_text), dtype=str, keep_default_na=False)
    except Exception as exc:
        warnings.append(f"CSV parse fallback triggered: {exc}")
        for idx, line in enumerate(raw_lines, start=1):
            if idx == 1 or not line.strip():
                continue
            ts_match = _ISO_TS_RE.search(line)
            safe_line = redact_sensitive_secrets(line)
            records.append(
                ParsedRecord(
                    record_id=f"{file_name}:{idx}",
                    source_file=file_name,
                    line_number=idx,
                    line_end=idx,
                    raw_text=safe_line,
                    timestamp_raw=ts_match.group(1) if ts_match else None,
                    event_type="CSV_ROW_FALLBACK",
                    fields={"raw_line": safe_line, "location_type": "csv_row", "location_label": f"Row {idx}"},
                )
            )
        return records, "partial", warnings, False

    headers = [str(c) for c in df.columns]
    needs_mapping = requires_manual_mapping(headers) and not (mapping and mapping.field_map)

    ts_cols = [c for c in df.columns if c.lower() in {"timestamp", "time", "date", "created_at", "event_time", "sent_at", "call_time"}]
    actor_cols = [
        c for c in df.columns
        if c.lower() in {"employee_id", "actor", "user", "from_account", "suspect_id", "sender", "from", "from_email", "address", "caller", "username"}
    ]

    for idx, row in df.iterrows():
        line_number = int(idx) + 2  # Line 1 is header
        raw_line = raw_lines[line_number - 1] if line_number - 1 < len(raw_lines) else ",".join(str(v) for v in row.values)
        safe_raw = redact_sensitive_secrets(raw_line)
        base_dict: dict[str, Any] = {str(k): redact_sensitive_secrets(str(v)) for k, v in row.to_dict().items()}
        row_dict = _apply_field_mapping_to_row(base_dict, mapping)
        row_dict["location_type"] = "csv_row"
        row_dict["location_label"] = f"Row {line_number}"

        ts_raw = row_dict.get("_mapped_timestamp") or next((row_dict[c] for c in ts_cols if row_dict.get(c)), None)
        if not ts_raw and mapping and mapping.timezone:
            ts_raw = _normalize_mapped_timestamp(str(row_dict.get("event_timestamp", "")), mapping.timestamp_format, mapping.timezone)
        if not ts_raw:
            ts_match = _ISO_TS_RE.search(raw_line)
            ts_raw = ts_match.group(1) if ts_match else None

        event_type = _infer_structured_event_type(file_name, row_dict, "CSV_RECORD")
        actor = row_dict.get("sender") or row_dict.get("caller") or row_dict.get("username") or row_dict.get("employee_id") or next((row_dict[c] for c in actor_cols if row_dict.get(c)), None)

        records.append(
            ParsedRecord(
                record_id=f"{file_name}:{line_number}",
                source_file=file_name,
                line_number=line_number,
                line_end=line_number,
                raw_text=safe_raw,
                timestamp_raw=str(ts_raw) if ts_raw else None,
                event_type=str(event_type).upper().replace("-", "_"),
                actor=str(actor) if actor else None,
                fields=row_dict,
            )
        )

    return records, "ok", warnings, needs_mapping


def _parse_json(
    file_name: str,
    raw_text: str,
    raw_lines: list[str],
    mapping: FieldMappingConfig | None = None,
) -> tuple[list[ParsedRecord], str, list[str], bool]:
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    if not raw_text.strip():
        return records, "partial", ["JSON/NDJSON file is empty."], False

    is_ndjson = file_name.lower().endswith(".ndjson")
    parsed: Any = None
    if not is_ndjson:
        try:
            parsed = json.loads(raw_text)
        except json.JSONDecodeError as exc:
            warnings.append(f"Standard JSON parse failed ({exc}); using NDJSON line-by-line parser.")
            is_ndjson = True

    if is_ndjson:
        all_keys: list[str] = []
        for idx, line in enumerate(raw_lines, start=1):
            stripped = line.strip()
            if not stripped:
                continue
            try:
                obj = json.loads(stripped)
                if isinstance(obj, dict):
                    flat = flatten_json_dict(obj)
                    for k in flat:
                        if k not in all_keys:
                            all_keys.append(k)
                    enriched = _apply_field_mapping_to_row(flat, mapping)
                    enriched["location_type"] = "json_record"
                    enriched["location_label"] = f"NDJSON Line {idx}"
                    ts_raw = (
                        enriched.get("_mapped_timestamp")
                        or enriched.get("event_timestamp")
                        or obj.get("timestamp")
                        or obj.get("time")
                        or obj.get("created_at")
                    )
                    et = _infer_structured_event_type(file_name, enriched, "NDJSON_RECORD")
                    actor = enriched.get("sender") or enriched.get("actor") or enriched.get("employee_id") or enriched.get("user") or enriched.get("username")
                    records.append(
                        ParsedRecord(
                            record_id=f"{file_name}:{idx}",
                            source_file=file_name,
                            line_number=idx,
                            line_end=idx,
                            raw_text=redact_sensitive_secrets(line),
                            timestamp_raw=str(ts_raw) if ts_raw else None,
                            event_type=et,
                            actor=str(actor) if actor else None,
                            fields=enriched,
                        )
                    )
            except json.JSONDecodeError:
                warnings.append(f"Skipped malformed JSON line {idx}.")
        needs_map = requires_manual_mapping(all_keys) and not (mapping and mapping.field_map)
        status = "partial" if (warnings and records) else ("ok" if records else "error")
        return records, status, warnings, needs_map

    if isinstance(parsed, dict):
        # Handle nested wrapper objects like {"records": [...]} or {"events": [...]} cleanly
        nested_list_key = next(
            (k for k, v in parsed.items() if isinstance(v, list) and v and all(isinstance(x, dict) for x in v)),
            None,
        )
        if nested_list_key:
            items = parsed[nested_list_key]
            spans = _find_json_array_object_spans(raw_text)
            if len(spans) != len(items):
                spans = [(1, max(1, len(raw_lines))) for _ in items]
        else:
            items = [parsed]
            spans = [(1, max(1, len(raw_lines)))]
    elif isinstance(parsed, list):
        items = [item for item in parsed if isinstance(item, dict)]
        spans = _find_json_array_object_spans(raw_text)
        if len(spans) != len(items):
            spans = [(1, max(1, len(raw_lines))) for _ in items]
    else:
        return [], "partial", ["JSON root is neither an object nor an array of objects."], False

    all_keys = []
    for item, (line_start, line_end) in zip(items, spans):
        flat = flatten_json_dict(item)
        for k in flat:
            if k not in all_keys:
                all_keys.append(k)
        # Preserve raw top-level scalar/dict keys alongside flattened keys for backwards-compatibility
        merged = {**flat, **item}
        enriched = _apply_field_mapping_to_row(merged, mapping)
        enriched["location_type"] = "json_record"
        enriched["location_label"] = f"JSON lines {line_start}-{line_end}"

        ts_raw = (
            enriched.get("_mapped_timestamp")
            or enriched.get("event_timestamp")
            or item.get("timestamp")
            or item.get("time")
            or item.get("created_at")
            or item.get("date")
        )
        event_type = _infer_structured_event_type(file_name, enriched, "JSON_EVENT")
        actor = (
            enriched.get("sender")
            or enriched.get("actor")
            or enriched.get("employee_id")
            or enriched.get("user")
            or enriched.get("username")
            or enriched.get("from")
        )
        snippet = redact_sensitive_secrets("\n".join(raw_lines[line_start - 1 : line_end]))
        records.append(
            ParsedRecord(
                record_id=f"{file_name}:{line_start}",
                source_file=file_name,
                line_number=line_start,
                line_end=line_end,
                raw_text=snippet,
                timestamp_raw=str(ts_raw) if ts_raw else None,
                event_type=event_type,
                actor=str(actor) if actor else None,
                fields=enriched,
            )
        )

    needs_map = requires_manual_mapping(all_keys) and not (mapping and mapping.field_map)
    return records, "ok", warnings, needs_map


def _parse_eml(
    file_name: str, raw_text: str, raw_lines: list[str]
) -> tuple[list[ParsedRecord], str, list[str], set[int]]:
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    skipped_lines: set[int] = set()

    if not raw_text.strip():
        return records, "partial", ["EML file is empty."], skipped_lines

    msg = email.parser.Parser(policy=email.policy.default).parsestr(raw_text)
    date_line = 1
    from_line = 1
    for idx, line in enumerate(raw_lines, start=1):
        lower = line.lower()
        if lower.startswith("date:") and date_line == 1:
            date_line = idx
        elif lower.startswith("from:") and from_line == 1:
            from_line = idx
        elif lower.startswith("message-id:"):
            skipped_lines.add(idx)

    date_val = str(msg.get("Date") or "").strip() or None
    from_val = str(msg.get("From") or "").strip() or None
    to_val = str(msg.get("To") or "").strip() or None
    cc_val = str(msg.get("Cc") or "").strip() or None
    bcc_val = str(msg.get("Bcc") or "").strip() or None
    msg_id_val = str(msg.get("Message-ID") or "").strip() or None
    subject_val = str(msg.get("Subject") or "").strip()
    reply_to_val = str(msg.get("Reply-To") or "").strip() or None

    body_text = ""
    attachments: list[dict[str, Any]] = []
    if msg.is_multipart():
        for part in msg.walk():
            cdisp = str(part.get_content_disposition() or "").lower()
            att_name = part.get_filename()
            if att_name or cdisp == "attachment":
                raw_att = part.get_payload(decode=True) or b""
                att_info: dict[str, Any] = {
                    "file_name": att_name or "unnamed_attachment",
                    "content_type": part.get_content_type(),
                    "size_bytes": len(raw_att),
                }
                if att_name and Path(att_name).suffix.lower() in {".txt", ".csv", ".log"} and raw_att:
                    att_info["text_preview"] = raw_att.decode("utf-8", errors="replace")[:500]
                attachments.append(att_info)
            elif part.get_content_type() == "text/plain":
                payload = part.get_content()
                if isinstance(payload, str):
                    body_text += payload + "\n"
    else:
        try:
            body_text = str(msg.get_content())
        except Exception:
            body_text = raw_text

    records.append(
        ParsedRecord(
            record_id=f"{file_name}:{date_line}",
            source_file=file_name,
            line_number=date_line,
            line_end=max(date_line, len(raw_lines)),
            raw_text=raw_text,
            timestamp_raw=date_val,
            event_type="PHISHING_EMAIL_DELIVERY" if subject_val else "EMAIL_MESSAGE",
            actor=from_val,
            fields={
                "from": from_val,
                "to": to_val,
                "cc": cc_val,
                "bcc": bcc_val,
                "message_id": msg_id_val,
                "reply_to": reply_to_val,
                "subject": subject_val,
                "received": msg.get_all("Received", []),
                "attachments": attachments,
                "body": body_text.strip(),
                "from_line": from_line,
                "location_type": "email_part",
                "location_label": msg_id_val or f"Line {date_line}",
            },
        )
    )
    return records, "ok", warnings, skipped_lines


def _parse_mbox(
    file_name: str, raw_text: str, raw_lines: list[str]
) -> tuple[list[ParsedRecord], str, list[str], set[int]]:
    """Parse multi-message .mbox email archives while tracking exact 1-based line spans."""
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    skipped_lines: set[int] = set()

    if not raw_text.strip():
        return records, "partial", ["MBOX file is empty."], skipped_lines

    boundaries: list[int] = [
        idx for idx, ln in enumerate(raw_lines, start=1) if ln.startswith("From ")
    ]
    if not boundaries:
        # Fallback: treat entire archive as single RFC-822 message
        return _parse_eml(file_name, raw_text, raw_lines)

    for b_idx, start_ln in enumerate(boundaries):
        end_ln = (boundaries[b_idx + 1] - 1) if b_idx + 1 < len(boundaries) else len(raw_lines)
        chunk_lines = raw_lines[start_ln - 1 : end_ln]
        # Exclude envelope "From " line when passing to MIME parser
        mime_text = "\n".join(chunk_lines[1:])
        msg = email.parser.Parser(policy=email.policy.default).parsestr(mime_text)

        date_line = start_ln
        from_line = start_ln
        for rel_idx, line in enumerate(chunk_lines, start=start_ln):
            lower = line.lower()
            if lower.startswith("date:") and date_line == start_ln:
                date_line = rel_idx
            elif lower.startswith("from:") and from_line == start_ln:
                from_line = rel_idx
            elif lower.startswith("message-id:"):
                skipped_lines.add(rel_idx)

        date_val = str(msg.get("Date") or "").strip() or None
        if not date_val:
            # Fallback to timestamp on mbox envelope line if Date header absent
            env_ts = _ISO_TS_RE.search(chunk_lines[0])
            if env_ts:
                date_val = env_ts.group(1)

        from_val = str(msg.get("From") or "").strip() or None
        to_val = str(msg.get("To") or "").strip() or None
        subject_val = str(msg.get("Subject") or "").strip()
        reply_to_val = str(msg.get("Reply-To") or "").strip() or None

        body_text = ""
        if msg.is_multipart():
            for part in msg.walk():
                if part.get_content_type() == "text/plain":
                    payload = part.get_content()
                    if isinstance(payload, str):
                        body_text += payload + "\n"
        else:
            try:
                body_text = str(msg.get_content())
            except Exception:
                body_text = mime_text

        records.append(
            ParsedRecord(
                record_id=f"{file_name}:{date_line}",
                source_file=file_name,
                line_number=date_line,
                line_end=max(date_line, end_ln),
                raw_text="\n".join(chunk_lines),
                timestamp_raw=date_val,
                event_type="EMAIL_MESSAGE",
                actor=from_val,
                fields={
                    "from": from_val,
                    "to": to_val,
                    "reply_to": reply_to_val,
                    "subject": subject_val,
                    "received": msg.get_all("Received", []),
                    "body": body_text.strip(),
                    "from_line": from_line,
                },
            )
        )

    return records, "ok", warnings, skipped_lines


def _parse_xml_sms(
    file_name: str, raw_text: str, raw_lines: list[str]
) -> tuple[list[ParsedRecord], str, list[str]]:
    """Parse Android SMS Backup & Restore XML exports with exact 1-based line citations."""
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    if not raw_text.strip():
        return records, "partial", ["XML file is empty."]

    # Pre-index lines containing <sms elements for 1-based line lookup
    sms_line_indices = [
        idx for idx, line in enumerate(raw_lines, start=1) if "<sms" in line.lower()
    ]

    try:
        root = ET.fromstring(raw_text)
    except ET.ParseError as exc:
        warnings.append(f"XML parse error ({exc}); scanning individual <sms> lines.")
        for line_num in sms_line_indices:
            line = raw_lines[line_num - 1]
            addr_m = re.search(r'address="([^"]*)"', line)
            date_m = re.search(r'date="([^"]*)"', line)
            body_m = re.search(r'body="([^"]*)"', line)
            type_m = re.search(r'type="([^"]*)"', line)
            if not (addr_m or body_m):
                continue
            sms_dir = "INBOUND" if (type_m and type_m.group(1) == "1") else "OUTBOUND" if (type_m and type_m.group(1) == "2") else "SMS"
            sender = addr_m.group(1) if addr_m else "unknown"
            records.append(
                ParsedRecord(
                    record_id=f"{file_name}:{line_num}",
                    source_file=file_name,
                    line_number=line_num,
                    line_end=line_num,
                    raw_text=line,
                    timestamp_raw=date_m.group(1) if date_m else None,
                    event_type="SMS_MESSAGE",
                    actor=sender,
                    fields={
                        "channel": "sms",
                        "direction": sms_dir,
                        "sender": sender,
                        "body": body_m.group(1) if body_m else "",
                        "message": body_m.group(1) if body_m else "",
                    },
                )
            )
        return records, ("partial" if records else "error"), warnings

    sms_elements = [el for el in root.iter() if el.tag.lower() == "sms"]
    for idx, el in enumerate(sms_elements):
        line_num = sms_line_indices[idx] if idx < len(sms_line_indices) else 1
        raw_line = raw_lines[line_num - 1] if line_num - 1 < len(raw_lines) else ET.tostring(el, encoding="unicode")
        attrs = dict(el.attrib)
        address = attrs.get("address") or attrs.get("sender") or "unknown"
        ts_raw = attrs.get("readable_date") or attrs.get("date")
        sms_type = attrs.get("type", "1")
        direction = "INBOUND" if sms_type == "1" else "OUTBOUND" if sms_type == "2" else str(sms_type)
        body = attrs.get("body", "")
        contact = attrs.get("contact_name")

        records.append(
            ParsedRecord(
                record_id=f"{file_name}:{line_num}",
                source_file=file_name,
                line_number=line_num,
                line_end=line_num,
                raw_text=raw_line,
                timestamp_raw=ts_raw,
                event_type="SMS_MESSAGE",
                actor=f"{address} ({contact})" if contact and contact != "(Unknown)" else address,
                fields={
                    "channel": "sms",
                    "direction": direction,
                    "sender": address,
                    "contact_name": contact,
                    "date_raw": attrs.get("date"),
                    "body": body,
                    "message": body,
                },
            )
        )

    return records, "ok", warnings


def _parse_log_or_txt(file_name: str, raw_lines: list[str]) -> tuple[list[ParsedRecord], str, list[str]]:
    warnings: list[str] = []
    records: list[ParsedRecord] = []
    is_whatsapp_file = "whatsapp" in file_name.lower()
    is_sms_file = "sms" in file_name.lower()

    for idx, line in enumerate(raw_lines, start=1):
        stripped = line.strip()
        if not stripped:
            continue

        ts_match = _ISO_TS_RE.search(stripped)
        ts_raw = ts_match.group(1) if ts_match else None

        kv_fields: dict[str, Any] = {}
        for k, v in _KV_RE.findall(stripped):
            kv_fields[k.lower()] = v.strip('"')

        http_match = _HTTP_METHOD_RE.search(stripped)
        wa_ios_match = _WHATSAPP_IOS_RE.match(stripped)
        wa_android_match = _WHATSAPP_ANDROID_RE.match(stripped)
        wa_sys_match = _WHATSAPP_ANDROID_SYS_RE.match(stripped) if not wa_android_match else None
        chat_match = _CHAT_LINE_RE.match(stripped)

        event_type = "LOG_ENTRY"
        actor: str | None = kv_fields.get("user") or kv_fields.get("actor")

        if http_match:
            method, url, status_code = http_match.groups()
            kv_fields["http_method"] = method
            kv_fields["url"] = url
            kv_fields["status_code"] = status_code
            event_type = f"WEB_{method}"
            parts = stripped.split()
            if len(parts) >= 3 and parts[2] != "-":
                actor = parts[2]
        elif wa_ios_match:
            ts_wa, sender, message = wa_ios_match.groups()
            ts_raw = ts_raw or ts_wa
            kv_fields["channel"] = "whatsapp"
            kv_fields["sender"] = sender.strip()
            kv_fields["message"] = message.strip()
            actor = sender.strip()
            event_type = "WHATSAPP_MESSAGE"
        elif wa_android_match:
            ts_wa, sender, message = wa_android_match.groups()
            ts_raw = ts_raw or ts_wa
            kv_fields["channel"] = "whatsapp"
            kv_fields["sender"] = sender.strip()
            kv_fields["message"] = message.strip()
            actor = sender.strip()
            event_type = "WHATSAPP_MESSAGE"
        elif wa_sys_match:
            ts_wa, sys_msg = wa_sys_match.groups()
            ts_raw = ts_raw or ts_wa
            kv_fields["channel"] = "whatsapp"
            kv_fields["sender"] = "WhatsApp System"
            kv_fields["message"] = sys_msg.strip()
            actor = "WhatsApp System"
            event_type = "WHATSAPP_SYSTEM"
        elif chat_match and "=" not in chat_match.group(2) and "http" not in chat_match.group(2).lower():
            ts_bracket, sender, message = chat_match.groups()
            if not ts_raw:
                ts_raw = ts_bracket
            kv_fields["sender"] = sender.strip()
            kv_fields["message"] = message.strip()
            actor = sender.strip()
            if is_whatsapp_file:
                kv_fields["channel"] = "whatsapp"
                event_type = "WHATSAPP_MESSAGE"
            elif is_sms_file:
                kv_fields["channel"] = "sms"
                event_type = "SMS_MESSAGE"
            else:
                event_type = "CHAT_MESSAGE"
        elif "event" in kv_fields:
            event_type = str(kv_fields["event"]).upper()
        elif "event_id" in kv_fields:
            event_type = f"AD_EVENT_{kv_fields['event_id']}"
        else:
            tokens = stripped.split()
            for tok in tokens:
                if tok.isupper() and "_" in tok and "=" not in tok:
                    event_type = tok
                    break
            # Handle multi-line WhatsApp message continuation lines gracefully
            if records and records[-1].event_type == "WHATSAPP_MESSAGE" and ts_raw is None and not kv_fields:
                prev = records[-1]
                prev.line_end = idx
                prev.raw_text = f"{prev.raw_text}\n{line}"
                prev.fields["message"] = f"{prev.fields.get('message', '')}\n{stripped}".strip()
                continue

        records.append(
            ParsedRecord(
                record_id=f"{file_name}:{idx}",
                source_file=file_name,
                line_number=idx,
                line_end=idx,
                raw_text=line,
                timestamp_raw=ts_raw,
                event_type=event_type,
                actor=actor,
                fields=kv_fields,
            )
        )

    return records, "ok", warnings


def ingest_file(
    file_path: Path,
    clock_offset_seconds: int = 0,
    mapping: FieldMappingConfig | None = None,
    category_override: str | None = None,
    *,
    case_id: str = "ingest",
    whatsapp_key: str | None = None,
) -> IngestedFile:
    """Ingest a single evidence file, computing SHA-256 and parsing records with 1-based provenance."""
    start_ns = time.perf_counter_ns()
    file_name = file_path.name
    ext = file_path.suffix.lower()

    if not file_path.exists() or not file_path.is_file():
        raise FileNotFoundError(f"Evidence file not found: {file_path}")

    raw_bytes = file_path.read_bytes()
    sha256 = compute_sha256_file(file_path)
    skipped_email_lines: set[int] = set()
    support_level, parser_name = support_level_for_extension(ext)
    raw_metadata: dict[str, Any] = {}
    mapping_required = False

    if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0
        return IngestedFile(
            info=EvidenceFileInfo(
                file_id=sha256[:12],
                file_name=file_name,
                file_type=ext.lstrip(".") or "unknown",
                size_bytes=len(raw_bytes),
                sha256=sha256,
                line_count=0,
                record_count=0,
                parse_status="rejected",
                parse_warnings=[f"File exceeds size limit of {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB."],
                clock_offset_seconds=clock_offset_seconds,
                processing_time_ms=round(elapsed_ms, 3),
                domain_category=category_override or "CUSTOM DATASET",
                parser_name="rejected_oversize",
                support_level=SUPPORT_LEVEL_UNSUPPORTED,
            ),
            raw_lines=[],
        )

    if ext not in SUPPORTED_EXTENSIONS:
        elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0
        safe_hint = (
            "Export proprietary containers (.pst/.ost, disk images .e01/.dd/.raw, archives .zip/.rar) "
            "to .eml, .mbox, .csv, .json, .pdf, .sqlite, or .log before upload."
        )
        return IngestedFile(
            info=EvidenceFileInfo(
                file_id=sha256[:12],
                file_name=file_name,
                file_type=ext.lstrip(".") or "unknown",
                size_bytes=len(raw_bytes),
                sha256=sha256,
                line_count=0,
                record_count=0,
                parse_status="error",
                parse_warnings=[f"Unsupported file extension '{ext}'. {safe_hint}"],
                clock_offset_seconds=clock_offset_seconds,
                processing_time_ms=round(elapsed_ms, 3),
                domain_category=category_override or "CUSTOM DATASET",
                parser_name="unsupported",
                support_level=SUPPORT_LEVEL_UNSUPPORTED,
            ),
            raw_lines=[],
        )

    warnings: list[str] = []
    if ext in _BINARY_EXTENSIONS:
        if ext == ".xlsx":
            records, raw_lines, status, parse_warnings, raw_metadata = parse_xlsx_file(file_path)
        elif ext == ".pdf":
            records, raw_lines, status, parse_warnings, raw_metadata = parse_pdf_file(file_path)
        elif ext == ".docx":
            records, raw_lines, status, parse_warnings, raw_metadata = parse_docx_file(file_path)
        elif ext in {".jpg", ".jpeg", ".png"}:
            records, raw_lines, status, parse_warnings, raw_metadata = parse_image_file(file_path)
        elif ext in {".sqlite", ".db"}:
            prefer_whatsapp = (
                "msgstore" in file_name.lower()
                or "chatstorage" in file_name.lower()
                or "whatsapp" in file_name.lower()
                or (category_override or "").upper() == "WHATSAPP"
            )
            if prefer_whatsapp:
                wa_out = parse_whatsapp_database_or_backup(
                    case_id=case_id,
                    file_name=file_name,
                    raw_bytes=raw_bytes,
                    ext=ext,
                    timezone_name=mapping.timezone if mapping else "UTC",
                    decryption_key=whatsapp_key,
                )
                records = wa_out.records
                raw_lines = [r.raw_text for r in records] or [f"[{file_name}] WhatsApp database summary ({len(raw_bytes)} bytes)."]
                status = wa_out.status
                parse_warnings = wa_out.warnings
                raw_metadata = wa_out.metadata
                parser_name = wa_out.parser_name
                support_level = wa_out.support_level
            else:
                records, raw_lines, status, parse_warnings, raw_metadata = parse_sqlite_browser_file(file_path)
                if not records:
                    wa_out = parse_whatsapp_database_or_backup(
                        case_id=case_id,
                        file_name=file_name,
                        raw_bytes=raw_bytes,
                        ext=ext,
                        timezone_name=mapping.timezone if mapping else "UTC",
                        decryption_key=whatsapp_key,
                    )
                    if wa_out.records:
                        records = wa_out.records
                        raw_lines = [r.raw_text for r in records]
                        status = wa_out.status
                        parse_warnings = wa_out.warnings
                        raw_metadata = wa_out.metadata
                        parser_name = wa_out.parser_name
                        support_level = wa_out.support_level
        elif ext in {".crypt12", ".crypt14", ".crypt15"}:
            wa_out = parse_whatsapp_database_or_backup(
                case_id=case_id,
                file_name=file_name,
                raw_bytes=raw_bytes,
                ext=ext,
                timezone_name=mapping.timezone if mapping else "UTC",
                decryption_key=whatsapp_key,
            )
            records = wa_out.records
            raw_lines = [r.raw_text for r in records] or [f"[{file_name}] Encrypted WhatsApp backup ({ext})."]
            status = wa_out.status
            parse_warnings = wa_out.warnings
            raw_metadata = wa_out.metadata
            parser_name = wa_out.parser_name
            support_level = wa_out.support_level
        elif ext in {".pcap", ".pcapng"}:
            records, raw_lines, status, parse_warnings, raw_metadata = parse_pcap_file(file_path)
        else:
            records, raw_lines, status, parse_warnings = [], [], "error", [f"No binary parser registered for {ext}"]
        warnings.extend(parse_warnings)
    else:
        raw_text, decode_warnings = _decode_bytes(raw_bytes)
        warnings.extend(decode_warnings)
        raw_lines = raw_text.splitlines()
        if ext == ".csv":
            records, status, parse_warnings, mapping_required = _parse_csv(file_name, raw_text, raw_lines, mapping=mapping)
        elif ext in {".json", ".ndjson"}:
            records, status, parse_warnings, mapping_required = _parse_json(file_name, raw_text, raw_lines, mapping=mapping)
        elif ext == ".eml":
            records, status, parse_warnings, skipped_email_lines = _parse_eml(file_name, raw_text, raw_lines)
        elif ext == ".mbox":
            records, status, parse_warnings, skipped_email_lines = _parse_mbox(file_name, raw_text, raw_lines)
        elif ext == ".xml":
            records, status, parse_warnings = _parse_xml_sms(file_name, raw_text, raw_lines)
        elif ext == ".txt" and (
            looks_like_whatsapp_exported_text(raw_text)
            or (category_override or "").upper() == "WHATSAPP"
        ):
            wa_out = parse_whatsapp_exported_text(
                case_id=case_id,
                file_name=file_name,
                raw_text=raw_text,
                timezone_name=mapping.timezone if mapping else "UTC",
            )
            records = wa_out.records
            status = wa_out.status
            parse_warnings = wa_out.warnings
            raw_metadata = wa_out.metadata
            parser_name = wa_out.parser_name
            support_level = SUPPORT_LEVEL_FULLY if wa_out.records else wa_out.support_level
        else:
            records, status, parse_warnings = _parse_log_or_txt(file_name, raw_lines)
        warnings.extend(parse_warnings)

    if status == "ok" and len(records) == 0:
        status = "partial"
        warnings.append("File parsed without errors but yielded 0 structured records.")

    resolved_cat = _infer_domain_category(
        file_name,
        ext.lstrip("."),
        records,
        override=category_override or (mapping.evidence_category if mapping else None),
    )
    elapsed_ms = (time.perf_counter_ns() - start_ns) / 1_000_000.0

    return IngestedFile(
        info=EvidenceFileInfo(
            file_id=sha256[:12],
            file_name=file_name,
            file_type=ext.lstrip("."),
            size_bytes=len(raw_bytes),
            sha256=sha256,
            line_count=len(raw_lines),
            record_count=len(records),
            parse_status=status,
            parse_warnings=warnings,
            clock_offset_seconds=clock_offset_seconds,
            processing_time_ms=round(elapsed_ms, 3),
            domain_category=resolved_cat,
            parser_name=parser_name,
            support_level=support_level,
            mapping_required=mapping_required,
            applied_mapping=dict(mapping.field_map) if mapping else {},
            raw_metadata=raw_metadata,
        ),
        raw_lines=raw_lines,
        records=records,
        skipped_email_header_lines=skipped_email_lines,
    )


def ingest_directory(
    directory: Path,
    clock_offsets: dict[str, int] | None = None,
    ignore_files: set[str] | None = None,
    mappings: dict[str, FieldMappingConfig] | None = None,
    category_overrides: dict[str, str] | None = None,
    include_unsupported: bool = False,
    *,
    case_id: str = "ingest",
    whatsapp_key: str | None = None,
) -> list[IngestedFile]:
    """Ingest evidence files in a directory sorted deterministically by filename."""
    offsets = clock_offsets or {}
    ignored = ignore_files or {"ground_truth.json", "case_meta.json"}
    map_cfg = mappings or {}
    cat_cfg = category_overrides or {}
    ingested: list[IngestedFile] = []

    if not directory.exists():
        raise FileNotFoundError(f"Evidence directory not found: {directory}")

    for path in sorted(directory.iterdir(), key=lambda p: p.name.lower()):
        if not path.is_file():
            continue
        if path.name in ignored:
            continue
        if not include_unsupported and path.suffix.lower() not in SUPPORTED_EXTENSIONS:
            continue
        ingested.append(
            ingest_file(
                path,
                clock_offset_seconds=offsets.get(path.name, 0),
                mapping=map_cfg.get(path.name),
                category_override=cat_cfg.get(path.name),
                case_id=case_id,
                whatsapp_key=whatsapp_key,
            )
        )

    return ingested


def inspect_uploaded_bytes(
    file_name: str,
    raw_bytes: bytes,
    category_override: str | None = None,
) -> InspectFilePreview:
    """
    Inspect raw uploaded file bytes (headers, 10-row sample, metadata, SHA-256, capability,
    suggested field mappings) before confirming ingestion. Does not mutate any active case.
    """
    import tempfile

    ext = Path(file_name).suffix.lower()
    sha256 = compute_sha256_bytes(raw_bytes)
    support_level, parser_name = support_level_for_extension(ext)
    is_supported = ext in SUPPORTED_EXTENSIONS

    if len(raw_bytes) > settings.MAX_UPLOAD_BYTES:
        return InspectFilePreview(
            file_name=file_name,
            file_type=ext.lstrip(".") or "unknown",
            size_bytes=len(raw_bytes),
            sha256=sha256,
            detected_category=category_override or "CUSTOM DATASET",
            support_level=SUPPORT_LEVEL_UNSUPPORTED,
            parser_name="rejected_oversize",
            is_supported=False,
            warnings=[f"File exceeds {settings.MAX_UPLOAD_BYTES // (1024 * 1024)} MB maximum size limit."],
        )

    if not is_supported:
        return InspectFilePreview(
            file_name=file_name,
            file_type=ext.lstrip(".") or "unknown",
            size_bytes=len(raw_bytes),
            sha256=sha256,
            detected_category=category_override or "CUSTOM DATASET",
            support_level=SUPPORT_LEVEL_UNSUPPORTED,
            parser_name=parser_name,
            is_supported=False,
            warnings=[
                f"Extension '{ext or 'none'}' is unsupported. Export to .csv, .json, .ndjson, .eml, .mbox, .pdf, .docx, .xlsx, .sqlite, .pcap, or .log."
            ],
        )

    headers: list[str] = []
    sample_rows: list[dict[str, Any]] = []
    warnings: list[str] = []
    meta: dict[str, Any] = {}
    mapping_required = False
    detected_cat = category_override or "CUSTOM DATASET"

    with tempfile.TemporaryDirectory() as tmp_dir:
        tmp_path = Path(tmp_dir) / Path(file_name).name
        tmp_path.write_bytes(raw_bytes)
        ing = ingest_file(tmp_path, category_override=category_override)
        warnings = list(ing.info.parse_warnings)
        meta = dict(ing.info.raw_metadata)
        detected_cat = ing.info.domain_category
        mapping_required = ing.info.mapping_required

        if ext in {".csv", ".json", ".ndjson", ".xlsx"} and ing.records:
            seen_h: list[str] = []
            for rec in ing.records[:10]:
                flat = {
                    k: v
                    for k, v in rec.fields.items()
                    if not k.startswith("_") and k not in {"location_type", "location_label"} and not isinstance(v, (dict, list))
                }
                for k in flat:
                    if k not in seen_h:
                        seen_h.append(k)
                sample_rows.append(flat)
            headers = seen_h
        elif ing.records:
            for rec in ing.records[:10]:
                sample_rows.append(
                    {
                        "line_number": rec.line_number,
                        "event_type": rec.event_type,
                        "timestamp": rec.timestamp_raw or "",
                        "preview": rec.raw_text.strip().splitlines()[0][:140] if rec.raw_text.strip() else "",
                    }
                )
            headers = ["line_number", "event_type", "timestamp", "preview"]

    suggestions = suggest_field_mappings(headers, sample_rows) if ext in {".csv", ".json", ".ndjson", ".xlsx"} else {}

    return InspectFilePreview(
        file_name=file_name,
        file_type=ext.lstrip(".") or "unknown",
        size_bytes=len(raw_bytes),
        sha256=sha256,
        detected_category=detected_cat,
        support_level=support_level,
        parser_name=parser_name,
        is_supported=True,
        mapping_required=mapping_required,
        warnings=warnings,
        headers=headers,
        sample_rows=sample_rows,
        suggested_mappings=suggestions,
        metadata=meta,
    )
