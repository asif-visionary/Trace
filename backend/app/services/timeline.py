"""UTC timestamp normalisation, source-specific clock-drift correction, and timeline reconstruction."""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from dateutil import parser as dateutil_parser

from app.core.config import settings
from app.core.constants import AFTER_HOURS_UTC_END, AFTER_HOURS_UTC_START, SENSITIVE_EXTENSIONS, SUSPICIOUS_URL_KEYWORDS
from app.schemas.investigation import ExtractedOccurrence, ParsedRecord, TimelineEvent
from app.services.ingestion import IngestedFile

IST_ZONE = ZoneInfo(settings.DISPLAY_TIMEZONE)
_EPOCH_MS_RE = re.compile(r"^\d{13}$")
_EPOCH_S_RE = re.compile(r"^\d{10}$")
_SLASH_DATE_RE = re.compile(r"^\d{1,2}/\d{1,2}/\d{2,4}")


def parse_to_utc(raw_timestamp: str) -> datetime:
    """
    Parse a raw timestamp string into a timezone-aware UTC datetime.
    Supports ISO-8601, RFC-2822, WhatsApp DD/MM/YYYY, and 10/13-digit Unix epochs.
    Naive timestamps are assumed UTC unless an offset is embedded.
    """
    raw = raw_timestamp.strip()
    if _EPOCH_MS_RE.match(raw):
        return datetime.fromtimestamp(int(raw) / 1000.0, tz=timezone.utc)
    if _EPOCH_S_RE.match(raw):
        return datetime.fromtimestamp(int(raw), tz=timezone.utc)

    # Prefer dayfirst=True for slash dates typical of WhatsApp/IST exports (DD/MM/YYYY)
    dayfirst = bool(_SLASH_DATE_RE.match(raw))
    dt = dateutil_parser.parse(raw, dayfirst=dayfirst)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def format_utc_iso(dt: datetime) -> str:
    """Format a UTC datetime in canonical ISO-8601 Z notation."""
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def format_ist_display(dt: datetime) -> str:
    """Format a datetime for display in Asia/Kolkata (IST)."""
    return dt.astimezone(IST_ZONE).strftime("%Y-%m-%d %H:%M:%S IST")


def _summarize_record(source_file: str, event_type: str, raw_text: str, fields: dict) -> str:
    """Generate a concise, factual summary string directly from record fields."""
    et = event_type.upper()
    if "action" in fields and "file_name" in fields:
        size = fields.get("archive_size")
        size_part = f" ({size})" if size else ""
        return f"{fields['action']}: {fields['file_name']}{size_part}"
    if "transaction_id" in fields:
        return (
            f"{fields.get('channel', 'TXN')} {fields['transaction_id']}: "
            f"{fields.get('from_account', '?')} -> {fields.get('to_account', '?')} "
            f"(INR {fields.get('amount_inr', '?')})"
        )
    if "subject" in fields:
        sender = fields.get("from") or fields.get("sender") or ""
        prefix = f"Email ({sender}): " if sender else "Email delivery: "
        return f"{prefix}{fields['subject']}"
    if "http_method" in fields and "url" in fields:
        return f"HTTP {fields['http_method']} {fields['url']} (status {fields.get('status_code', '?')})"
    if et in {"WHATSAPP_MESSAGE", "WHATSAPP_SYSTEM"}:
        sender = fields.get("sender") or "Unknown"
        msg = str(fields.get("message") or fields.get("body") or "")
        return f"WhatsApp from {sender}: {msg[:110]}"
    if et in {"SMS_MESSAGE", "SMS_INBOUND", "SMS_BANK_ALERT"} or str(fields.get("channel", "")).lower() == "sms":
        sender = fields.get("sender") or fields.get("address") or "Unknown"
        msg = str(fields.get("message") or fields.get("body") or raw_text.strip())
        return f"SMS ({sender}): {msg[:110]}"
    if "message" in fields and "sender" in fields:
        msg = str(fields["message"])
        return f"Chat from {fields['sender']}: {msg[:110]}"
    if "reason" in fields and "status" in fields:
        return f"{event_type} ({fields['status']}): {fields['reason']}"
    if "event" in fields:
        return f"{fields['event']} (src={fields.get('src', '?')} dst={fields.get('dst', '?')})"
    if "event_id" in fields:
        return f"AD Event {fields['event_id']} on {fields.get('workstation', '?')} (user={fields.get('user', '?')})"
    return f"{source_file}: {raw_text.strip()[:120]}"


def classify_event_metadata(
    record: ParsedRecord,
    corrected_dt: datetime | None,
    clock_corrected: bool,
) -> tuple[str, str, list[str], list[str]]:
    """
    Deterministically classify evidence_category, severity_grade, forensic tags,
    and preset_flags from record attributes without modifying source data.
    """
    fname = record.source_file.lower()
    et = record.event_type.upper()
    raw_lower = record.raw_text.lower()
    channel = str(record.fields.get("channel", "") or record.fields.get("platform", "")).lower()
    tags: list[str] = []
    presets: set[str] = set()

    # 1. Determine evidence_category
    if et.startswith("WHATSAPP") or channel == "whatsapp" or "whatsapp" in fname:
        category = "whatsapp"
    elif et.startswith("SMS") or et == "CDR_CALL" or channel == "sms" or "sms" in fname or "cdr" in fname:
        category = "sms"
    elif et in {"PHISHING_EMAIL_DELIVERY", "EMAIL_MESSAGE"} or fname.endswith((".eml", ".mbox")) or "subject" in record.fields:
        category = "email"
    elif "VPN" in et or "vpn" in fname:
        category = "auth_vpn"
    elif et.startswith("AD_EVENT") or "active_directory" in fname:
        category = "endpoint_ad"
    elif et.startswith("PCAP_") or et == "NETWORK_FLOW" or "firewall" in fname or "VPN_TUNNEL" in et or "INTERNAL_CLOUD_PROXY" in et:
        category = "network_firewall"
    elif et in {"FINANCIAL_TRANSACTION", "FINANCIAL_XLSX_RECORD", "UPI_COLLECT"} or "transaction_id" in record.fields or "upi_id" in record.fields or "bank" in fname:
        category = "financial"
    elif et.startswith("WEB_") or "web_access" in fname:
        category = "web_access"
    elif et.startswith("SOCIAL_") or "username" in record.fields or "profile_url" in record.fields or "social" in fname:
        category = "social_media"
    elif et in {"PDF_PAGE", "DOCX_PARAGRAPH", "DOCX_TABLE_ROW", "DOCX_HYPERLINK", "XLSX_ROW"} or fname.endswith((".pdf", ".docx", ".xlsx")):
        category = "document"
    elif fname.endswith(".json") or "cloud" in fname:
        category = "cloud_storage"
    elif et.startswith(("BROWSER_", "IMAGE_")) or "device" in fname:
        category = "device_triage"
    else:
        category = "system_log"

    # 2. Compute forensic indicator tags & severity_grade
    severity = "info"
    suspicious_hits = 0

    if any(kw in raw_lower for kw in SUSPICIOUS_URL_KEYWORDS):
        tags.append("phishing-url")
        suspicious_hits += 2
    if "http://" in raw_lower or "https://" in raw_lower:
        tags.append("contains-url")
    if any(k in raw_lower for k in ("tok-", "api_token", "token")):
        tags.append("token-mention")
        suspicious_hits += 2
    if any(k in raw_lower for k in ("otp", "pin", "kyc", "collect", "urgent", "suspended", "verify")):
        tags.append("social-engineering")
        suspicious_hits += 1
    if any(ext in raw_lower for ext in SENSITIVE_EXTENSIONS) or "bulk" in raw_lower or "archive" in raw_lower:
        tags.append("archive-exfil")
        suspicious_hits += 2
    if "unauthorized" in raw_lower or "external" in raw_lower or "mule" in raw_lower or "cashout" in raw_lower:
        tags.append("high-risk-indicator")
        suspicious_hits += 2
    if et == "WEB_POST" or "submit-pin" in raw_lower:
        tags.append("credential-post")
        suspicious_hits += 2
    if "failed" in et.lower() or str(record.fields.get("status", "")).upper() == "FAILED":
        tags.append("auth-failure")
        suspicious_hits += 1
    if "missing" in raw_lower or "gap" in et.lower():
        tags.append("corroboration-gap")
        suspicious_hits += 1

    if corrected_dt is not None:
        if corrected_dt.hour >= AFTER_HOURS_UTC_START or corrected_dt.hour < AFTER_HOURS_UTC_END:
            tags.append("after-hours")
            presets.add("after-hours")
            if category in {"auth_vpn", "endpoint_ad", "cloud_storage", "network_firewall"}:
                suspicious_hits += 1

    if clock_corrected:
        tags.append("clock-corrected")
        presets.add("clock-corrected")

    if suspicious_hits >= 3 or (category == "financial" and ("acc-9981" in raw_lower or "mule" in raw_lower or "cashout" in raw_lower)):
        severity = "critical"
    elif suspicious_hits == 2:
        severity = "high"
    elif suspicious_hits == 1 or "success" in et.lower():
        severity = "medium"
    elif category in {"whatsapp", "sms", "email"}:
        severity = "low"

    # 3. Map into preset flagged timelines
    if severity in {"critical", "high"}:
        presets.add("suspicious-all")
    if category == "whatsapp":
        presets.add("whatsapp-all")
        if severity in {"critical", "high", "medium"} or suspicious_hits > 0:
            presets.add("whatsapp-flagged")
    if category == "sms":
        presets.add("sms-all")
        if severity in {"critical", "high", "medium"} or suspicious_hits > 0:
            presets.add("sms-flagged")
    if category == "email":
        presets.add("email-all")
        if severity in {"critical", "high", "medium"} or suspicious_hits > 0:
            presets.add("email-flagged")
    if category in {"auth_vpn", "endpoint_ad", "network_firewall"}:
        presets.add("auth-and-network")
    if category in {"financial", "cloud_storage"}:
        presets.add("financial-and-exfil")

    return category, severity, sorted(set(tags)), sorted(presets)


def build_timeline(
    ingested_files: list[IngestedFile],
    occurrences: list[ExtractedOccurrence],
) -> tuple[list[TimelineEvent], dict[str, int]]:
    """
    Construct a chronologically ordered timeline from parsed records.
    Applies source-specific clock_offset_seconds ONLY to configured sources
    while preserving raw_timestamp and original utc_timestamp.
    """
    # Map (file_name, line_number) -> list of canonical entity values
    line_entities: dict[tuple[str, int], list[str]] = {}
    for occ in occurrences:
        key = (occ.source_ref.file_name, occ.source_ref.line_number)
        bucket = line_entities.setdefault(key, [])
        if occ.canonical_value not in bucket:
            bucket.append(occ.canonical_value)

    events: list[TimelineEvent] = []
    offsets_applied: dict[str, int] = {}

    for ingested in ingested_files:
        file_name = ingested.info.file_name
        offset_seconds = ingested.info.clock_offset_seconds
        offsets_applied[file_name] = offset_seconds

        for record in ingested.records:
            if not record.timestamp_raw:
                continue
            try:
                utc_dt = parse_to_utc(record.timestamp_raw)
            except (ValueError, TypeError):
                continue

            corrected_dt = utc_dt + timedelta(seconds=offset_seconds)
            clock_corrected = offset_seconds != 0
            category, severity_grade, tags, preset_flags = classify_event_metadata(
                record, corrected_dt, clock_corrected
            )

            # Collect entities across the record's exact line span
            entities_in_span: list[str] = []
            for ln in range(record.line_number, record.line_end + 1):
                for ent in line_entities.get((file_name, ln), []):
                    if ent not in entities_in_span:
                        entities_in_span.append(ent)

            events.append(
                TimelineEvent(
                    event_id=f"EVT-{len(events) + 1:04d}",
                    source_file=file_name,
                    line_number=record.line_number,
                    line_end=record.line_end,
                    event_type=record.event_type,
                    actor=record.actor,
                    summary=_summarize_record(file_name, record.event_type, record.raw_text, record.fields),
                    raw_timestamp=record.timestamp_raw,
                    utc_timestamp=format_utc_iso(utc_dt),
                    corrected_utc_timestamp=format_utc_iso(corrected_dt),
                    display_timestamp_ist=format_ist_display(corrected_dt),
                    clock_offset_seconds=offset_seconds,
                    clock_corrected=clock_corrected,
                    evidence_category=category,
                    severity_grade=severity_grade,
                    tags=tags,
                    preset_flags=preset_flags,
                    entities=entities_in_span,
                    details={k: v for k, v in record.fields.items() if k != "body"},
                )
            )

    events.sort(
        key=lambda e: (
            e.corrected_utc_timestamp,
            e.source_file,
            e.line_number,
        )
    )
    return events, offsets_applied
