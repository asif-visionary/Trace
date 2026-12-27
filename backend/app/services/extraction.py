"""Deterministic entity extraction with exact 1-based file and line provenance."""

from __future__ import annotations

import ipaddress
import re

from app.schemas.investigation import ExtractedOccurrence, ParsedRecord, SourceReference
from app.services.ingestion import IngestedFile
from app.services.mapping import redact_sensitive_secrets

# Ordered regex patterns for forensic entity extraction
_URL_RE = re.compile(r"https?://[^\s\"'<>]+")
_UPI_RE = re.compile(
    r"\b[A-Za-z0-9._-]{2,}@(?:oksbi|okaxis|okicici|okhdfcbank|ybl|paytm|ibl|axl|upi|sbi|hdfcbank|icici|kotak|fbl|apl)\b",
    re.IGNORECASE,
)
_IPV6_CANDIDATE_RE = re.compile(
    r"(?<![A-Za-z0-9:.])"
    r"(?:[0-9A-Fa-f]{0,4}:){2,7}[0-9A-Fa-f]{0,4}"
    r"(?:(?:\.\d{1,3}){3})?"
    r"(?:%(?:[A-Za-z0-9._-]+))?"
    r"(?![A-Za-z0-9:.])"
)

_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("url", _URL_RE),
    ("upi_id", _UPI_RE),
    ("email", re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")),
    ("mac", re.compile(r"\b(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}\b")),
    (
        "ip",
        re.compile(
            r"\b(?:(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\.){3}"
            r"(?:25[0-5]|2[0-4]\d|1\d\d|[1-9]?\d)\b"
        ),
    ),
    ("phone", re.compile(r"\+\d{1,3}[- ]?\d{2}[Xx*]{4,6}\d{2}\b|\+\d{1,3}[- ]?\d{10}\b")),
    ("transaction_id", re.compile(r"\bTXN-\d{8}-\d+\b|\bTXN-[A-Z0-9-]{4,}\b")),
    ("employee_id", re.compile(r"\bEMP-\d+\b")),
    ("account", re.compile(r"\bACC-\d+\b")),
    ("device_id", re.compile(r"\bUSB-[A-Z0-9-]{2,}\b")),
    ("api_token", re.compile(r"\bTOK-[A-Z0-9-]+\b")),
    ("suspect_id", re.compile(r"\bS-\d{2,}\b")),
    ("filename", re.compile(r"\b[A-Za-z0-9_.-]+\.(?:sql|zip|tar|gz|csv|pdf|apk|exe|docx|xlsx)\b")),
]


def _overlaps_any(start: int, end: int, spans: list[tuple[int, int]]) -> bool:
    return any(not (end <= s or start >= e) for s, e in spans)


def _extract_valid_ipv6_matches(line: str, mac_spans: list[tuple[int, int]]) -> list[tuple[int, int, str, str]]:
    """
    Find valid IPv6 addresses on a line using ipaddress.IPv6Address,
    avoiding MAC addresses, timestamps, and invalid colon strings.
    Returns list of (start, end, raw_value, canonical_value).
    """
    results: list[tuple[int, int, str, str]] = []
    for match in _IPV6_CANDIDATE_RE.finditer(line):
        start, end = match.span()
        raw = match.group(0)
        if _overlaps_any(start, end, mac_spans):
            continue
        # Strip optional zone id before ipaddress validation
        addr_part = raw.split("%", 1)[0]
        try:
            parsed = ipaddress.ip_address(addr_part)
        except ValueError:
            continue
        if not isinstance(parsed, ipaddress.IPv6Address):
            continue
        results.append((start, end, raw, parsed.compressed))
    return results


def canonicalize_entity(entity_type: str, raw_value: str) -> str:
    """Normalize a raw extracted entity value into canonical form."""
    val = raw_value.strip()
    if entity_type == "ip":
        addr_part = val.split("%", 1)[0]
        try:
            return ipaddress.ip_address(addr_part).compressed
        except ValueError:
            return val
    if entity_type in {"email", "upi_id", "domain"}:
        return val.lower().rstrip(".")
    if entity_type in {"url", "profile_url"}:
        return val.rstrip(".,;)\"'")
    if entity_type == "mac":
        return val.replace("-", ":").upper()
    if entity_type == "phone":
        return re.sub(r"\s+", "", val).upper() if "X" in val.upper() else re.sub(r"\s+", "", val)
    if entity_type in {"transaction_id", "employee_id", "account", "api_token", "suspect_id", "device_id"}:
        return val.upper()
    if entity_type == "username":
        return val.lower() if val.startswith("@") else f"@{val.lower()}"
    if entity_type == "filename":
        return val.split("/")[-1].split("\\")[-1]
    return val


def _extract_from_mapped_record_fields(
    file_name: str,
    record: ParsedRecord,
    seen_per_line: dict[int, set[tuple[str, str]]],
) -> list[ExtractedOccurrence]:
    """Extract entities explicitly provided via structured or user-mapped canonical fields."""
    out: list[ExtractedOccurrence] = []
    fields = record.fields
    loc_type = str(fields.get("location_type") or "line")
    loc_label = str(fields["location_label"]) if fields.get("location_label") else None
    snippet = redact_sensitive_secrets(record.raw_text.strip().splitlines()[0][:240]) if record.raw_text.strip() else ""

    # Field key -> entity_type
    direct_map: tuple[tuple[str, str], ...] = (
        ("source_ip", "ip"),
        ("destination_ip", "ip"),
        ("mac_address", "mac"),
        ("email", "email"),
        ("phone", "phone"),
        ("caller", "phone"),
        ("callee", "phone"),
        ("url", "url"),
        ("profile_url", "profile_url"),
        ("domain", "domain"),
        ("dns_query", "domain"),
        ("account_number", "account"),
        ("upi_id", "upi_id"),
        ("transaction_id", "transaction_id"),
        ("employee_id", "employee_id"),
        ("device_id", "device_id"),
        ("username", "username"),
    )

    line_bucket = seen_per_line.setdefault(record.line_number, set())
    for field_key, ent_type in direct_map:
        raw = fields.get(field_key)
        if raw in (None, "", "?", "-"):
            continue
        raw_str = str(raw).strip()
        if not raw_str:
            continue
        if ent_type == "ip":
            try:
                ipaddress.ip_address(raw_str.split("%", 1)[0])
            except ValueError:
                continue
        if ent_type == "phone" and not any(ch.isdigit() for ch in raw_str):
            continue

        canon = canonicalize_entity(ent_type, raw_str)
        # Skip duplicate URL/domain if URL already extracted on custom log unless domain field explicitly present
        key = (ent_type, canon)
        if key in line_bucket:
            continue
        line_bucket.add(key)
        out.append(
            ExtractedOccurrence(
                entity_type=ent_type,
                raw_value=raw_str,
                canonical_value=canon,
                source_ref=SourceReference(
                    file_name=file_name,
                    line_number=record.line_number,
                    line_end=record.line_end,
                    snippet=snippet,
                    location_type=loc_type,
                    location_label=loc_label,
                ),
                extraction_method="structured_field",
            )
        )
    return out


def extract_entities_from_file(ingested_file: IngestedFile) -> list[ExtractedOccurrence]:
    """
    Scan every raw line (1-based) of an ingested file and emit ExtractedOccurrence items
    with exact file_name, line_number, location metadata, and redacted snippet provenance.
    """
    occurrences: list[ExtractedOccurrence] = []
    file_name = ingested_file.info.file_name
    skipped_email_lines = ingested_file.skipped_email_header_lines

    line_loc_meta: dict[int, tuple[str, str | None]] = {}
    for rec in ingested_file.records:
        lt = str(rec.fields.get("location_type") or "line")
        ll = str(rec.fields["location_label"]) if rec.fields.get("location_label") else None
        if lt != "line" or ll:
            for ln in range(rec.line_number, rec.line_end + 1):
                line_loc_meta.setdefault(ln, (lt, ll))

    seen_by_line: dict[int, set[tuple[str, str]]] = {}

    for line_idx, line in enumerate(ingested_file.raw_lines, start=1):
        if not line.strip():
            continue
        snippet = redact_sensitive_secrets(line.strip()[:240])
        seen_on_line = seen_by_line.setdefault(line_idx, set())
        loc_type, loc_label = line_loc_meta.get(line_idx, ("line", None))

        url_spans: list[tuple[int, int]] = []
        for url_m in _URL_RE.finditer(line):
            clean_url = url_m.group(0).rstrip(".,;)\"'")
            url_spans.append((url_m.start(), url_m.start() + len(clean_url)))

        upi_spans: list[tuple[int, int]] = [m.span() for m in _UPI_RE.finditer(line)]
        mac_spans: list[tuple[int, int]] = [
            m.span() for m in _PATTERNS[3][1].finditer(line)
        ]

        ipv6_matches = _extract_valid_ipv6_matches(line, mac_spans)
        ipv6_spans = [(s, e) for s, e, _, _ in ipv6_matches]

        for _, _, raw_v6, canon_v6 in ipv6_matches:
            key = ("ip", canon_v6)
            if key not in seen_on_line:
                seen_on_line.add(key)
                occurrences.append(
                    ExtractedOccurrence(
                        entity_type="ip",
                        raw_value=raw_v6,
                        canonical_value=canon_v6,
                        source_ref=SourceReference(
                            file_name=file_name,
                            line_number=line_idx,
                            line_end=line_idx,
                            snippet=snippet,
                            location_type=loc_type,
                            location_label=loc_label,
                        ),
                        extraction_method="regex+ipaddress",
                    )
                )

        for entity_type, pattern in _PATTERNS:
            if entity_type == "email" and line_idx in skipped_email_lines:
                continue
            for match in pattern.finditer(line):
                start, end = match.span()
                raw_val = match.group(0)
                if entity_type == "url":
                    raw_val = raw_val.rstrip(".,;)\"'")
                elif entity_type == "email":
                    # Do not duplicate UPI handles as regular email entities
                    if _overlaps_any(start, end, upi_spans):
                        continue
                elif entity_type == "ip":
                    if _overlaps_any(start, end, ipv6_spans):
                        continue
                elif entity_type == "filename":
                    if start > 0 and line[start - 1] == "@":
                        continue
                    if _overlaps_any(start, end, url_spans):
                        continue

                canonical = canonicalize_entity(entity_type, raw_val)
                key = (entity_type, canonical)
                if key in seen_on_line:
                    continue
                seen_on_line.add(key)

                occurrences.append(
                    ExtractedOccurrence(
                        entity_type=entity_type,
                        raw_value=raw_val,
                        canonical_value=canonical,
                        source_ref=SourceReference(
                            file_name=file_name,
                            line_number=line_idx,
                            line_end=line_idx,
                            snippet=snippet,
                            location_type=loc_type,
                            location_label=loc_label,
                        ),
                        extraction_method="regex",
                    )
                )

    # Second pass: emit entities from explicit mapped/structured fields not already captured by regex
    has_structured_source = any(
        any(k in r.fields for k in ("upi_id", "dns_query", "domain", "username", "profile_url", "device_id", "account_number", "caller", "callee", "_mapped_timestamp"))
        for r in ingested_file.records
    )
    if has_structured_source:
        for rec in ingested_file.records:
            occurrences.extend(_extract_from_mapped_record_fields(file_name, rec, seen_by_line))

    return occurrences


def extract_entities(ingested_files: list[IngestedFile]) -> list[ExtractedOccurrence]:
    """Extract all entity occurrences across a list of ingested files."""
    all_occurrences: list[ExtractedOccurrence] = []
    for f in ingested_files:
        all_occurrences.extend(extract_entities_from_file(f))
    return all_occurrences
