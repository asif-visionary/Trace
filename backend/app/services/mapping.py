"""Custom dataset schema inspection, JSON flattening, field mapping suggestions, and secret redaction."""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from app.core.constants import CANONICAL_FIELDS

_KNOWN_BUILTIN_COLUMNS: set[str] = {
    "timestamp",
    "time",
    "date",
    "created_at",
    "event_time",
    "event_type",
    "channel",
    "action",
    "type",
    "employee_id",
    "actor",
    "user",
    "source_ip",
    "src_ip",
    "workstation_mac",
    "mac",
    "transaction_id",
    "from_account",
    "to_account",
    "initiated_ip",
    "beneficiary_phone",
    "amount_inr",
    "remarks",
    "status",
    "reason",
    "file_name",
    "archive_size",
    "api_token",
    "secondary_file",
    "sender",
    "recipient",
    "from",
    "to",
    "subject",
    "body",
    "message",
}

_HEADER_SYNONYMS: dict[str, str] = {
    "timestamp": "event_timestamp",
    "event_timestamp": "event_timestamp",
    "time": "event_timestamp",
    "datetime": "event_timestamp",
    "date": "event_timestamp",
    "created_at": "event_timestamp",
    "sent_at": "event_timestamp",
    "call_time": "event_timestamp",
    "logged_at": "event_timestamp",
    "sender": "sender",
    "from": "sender",
    "from_user": "sender",
    "from_account": "sender",
    "origin": "sender",
    "receiver": "receiver",
    "to": "receiver",
    "recipient": "receiver",
    "to_account": "receiver",
    "beneficiary": "receiver",
    "caller": "caller",
    "a_party": "caller",
    "calling_number": "caller",
    "callee": "callee",
    "b_party": "callee",
    "called_number": "callee",
    "dialed_number": "callee",
    "source_ip": "source_ip",
    "src_ip": "source_ip",
    "src": "source_ip",
    "client_ip": "source_ip",
    "origin_ip": "source_ip",
    "initiated_ip": "source_ip",
    "destination_ip": "destination_ip",
    "dst_ip": "destination_ip",
    "dst": "destination_ip",
    "dest_ip": "destination_ip",
    "remote_ip": "destination_ip",
    "source_port": "source_port",
    "src_port": "source_port",
    "sport": "source_port",
    "destination_port": "destination_port",
    "dst_port": "destination_port",
    "dport": "destination_port",
    "port": "destination_port",
    "protocol": "protocol",
    "proto": "protocol",
    "url": "url",
    "uri": "url",
    "link": "url",
    "visited_url": "url",
    "shared_url": "url",
    "domain": "domain",
    "host": "domain",
    "dns_query": "domain",
    "qname": "domain",
    "email": "email",
    "email_address": "email",
    "from_email": "email",
    "to_email": "email",
    "phone": "phone",
    "phone_number": "phone",
    "mobile": "phone",
    "msisdn": "phone",
    "beneficiary_phone": "phone",
    "account_number": "account_number",
    "account": "account_number",
    "acct": "account_number",
    "bank_account": "account_number",
    "beneficiary_account": "account_number",
    "iban": "account_number",
    "upi_id": "upi_id",
    "upi": "upi_id",
    "vpa": "upi_id",
    "transaction_id": "transaction_id",
    "txn_id": "transaction_id",
    "utr": "transaction_id",
    "payment_id": "transaction_id",
    "transaction_amount": "transaction_amount",
    "amount": "transaction_amount",
    "amount_inr": "transaction_amount",
    "value": "transaction_amount",
    "employee_id": "employee_id",
    "emp_id": "employee_id",
    "staff_id": "employee_id",
    "device_id": "device_id",
    "serial": "device_id",
    "usb_id": "device_id",
    "mac_address": "mac_address",
    "mac": "mac_address",
    "workstation_mac": "mac_address",
    "file_name": "file_name",
    "filename": "file_name",
    "attachment": "file_name",
    "downloaded_file": "file_name",
    "description": "description",
    "remarks": "description",
    "summary": "description",
    "notes": "description",
    "reason": "description",
    "message": "message",
    "body": "message",
    "text": "message",
    "post_text": "message",
    "comment": "message",
    "username": "username",
    "handle": "username",
    "user_handle": "username",
    "author_handle": "username",
    "profile_url": "profile_url",
    "profile": "profile_url",
    "reference_id": "reference_id",
    "ref": "reference_id",
    "invoice_id": "reference_id",
    "gateway_ref": "reference_id",
    "workstation": "workstation",
    "hostname": "workstation",
}

_SECRET_KV_RE = re.compile(
    r"(?i)\b(password|passwd|pwd|secret|client_secret|auth_secret|session_cookie|private_key)\s*([:=])\s*([^\s,;\"']+|\"[^\"]*\")"
)
_BEARER_RE = re.compile(r"(?i)\b(Bearer)\s+[A-Za-z0-9._~+/=-]{8,}")

_URL_VAL_RE = re.compile(r"^https?://", re.IGNORECASE)
_EMAIL_VAL_RE = re.compile(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$")
_UPI_VAL_RE = re.compile(
    r"^[A-Za-z0-9._-]{2,}@(?:oksbi|okaxis|okicici|okhdfcbank|ybl|paytm|ibl|axl|upi|sbi|hdfcbank|icici|kotak|fbl|apl)$",
    re.IGNORECASE,
)
_PHONE_VAL_RE = re.compile(r"^\+?\d{1,3}[- ]?\d{2,}[Xx*\d-]{4,}$")
_MAC_VAL_RE = re.compile(r"^(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}$")
_TS_VAL_RE = re.compile(r"^\d{4}-\d{2}-\d{2}[T ]\d{2}:\d{2}|^\d{1,2}/\d{1,2}/\d{2,4}")
_ACC_VAL_RE = re.compile(r"^(?:ACC-\d+|\d{9,18})$", re.IGNORECASE)


def redact_sensitive_secrets(text: str) -> str:
    """Mask credential/secret values cleanly while preserving TOK-* forensic token identifiers."""
    masked = _SECRET_KV_RE.sub(lambda m: f"{m.group(1)}{m.group(2)}[REDACTED]", text)
    masked = _BEARER_RE.sub(lambda m: f"{m.group(1)} [REDACTED]", masked)
    return masked


def flatten_json_dict(obj: dict[str, Any], parent_key: str = "", sep: str = ".") -> dict[str, Any]:
    """Flatten nested JSON dictionaries safely for inspection, mapping, and attribute storage."""
    items: dict[str, Any] = {}
    for k, v in obj.items():
        new_key = f"{parent_key}{sep}{k}" if parent_key else str(k)
        if isinstance(v, dict):
            items.update(flatten_json_dict(v, new_key, sep=sep))
        elif isinstance(v, list):
            if all(not isinstance(el, (dict, list)) for el in v):
                items[new_key] = ", ".join(str(el) for el in v)
            else:
                items[new_key] = f"[{len(v)} items]"
                for idx, el in enumerate(v[:5]):
                    if isinstance(el, dict):
                        items.update(flatten_json_dict(el, f"{new_key}[{idx}]", sep=sep))
        else:
            items[new_key] = v
    return items


def _infer_column_from_values(values: list[str]) -> str | None:
    non_empty = [v.strip() for v in values if v and str(v).strip()]
    if not non_empty:
        return None
    hits: dict[str, int] = {}
    for raw in non_empty[:10]:
        val = str(raw).strip()
        if _UPI_VAL_RE.match(val):
            hits["upi_id"] = hits.get("upi_id", 0) + 1
        elif _EMAIL_VAL_RE.match(val):
            hits["email"] = hits.get("email", 0) + 1
        elif _URL_VAL_RE.match(val):
            hits["url"] = hits.get("url", 0) + 1
        elif _MAC_VAL_RE.match(val):
            hits["mac_address"] = hits.get("mac_address", 0) + 1
        elif _PHONE_VAL_RE.match(val):
            hits["phone"] = hits.get("phone", 0) + 1
        elif _TS_VAL_RE.match(val):
            hits["event_timestamp"] = hits.get("event_timestamp", 0) + 1
        elif _ACC_VAL_RE.match(val):
            hits["account_number"] = hits.get("account_number", 0) + 1
        else:
            try:
                ipaddress.ip_address(val)
                hits["source_ip"] = hits.get("source_ip", 0) + 1
            except ValueError:
                pass
    if not hits:
        return None
    best_field, count = max(hits.items(), key=lambda kv: kv[1])
    if count >= max(1, len(non_empty[:10]) // 2):
        return best_field
    return None


def suggest_field_mappings(
    headers: list[str],
    sample_rows: list[dict[str, Any]],
) -> dict[str, str]:
    """Suggest canonical field mappings for unfamiliar CSV / flattened JSON columns."""
    suggestions: dict[str, str] = {}
    canonical_set = set(CANONICAL_FIELDS)

    for header in headers:
        norm = header.strip().lower().replace(" ", "_").replace("-", "_")
        leaf = norm.split(".")[-1]
        if norm in canonical_set:
            suggestions[header] = norm
            continue
        if norm in _HEADER_SYNONYMS:
            suggestions[header] = _HEADER_SYNONYMS[norm]
            continue
        if leaf in _HEADER_SYNONYMS:
            suggestions[header] = _HEADER_SYNONYMS[leaf]
            continue

        col_values = [str(r.get(header, "")) for r in sample_rows if r.get(header) not in (None, "")]
        inferred = _infer_column_from_values(col_values)
        if inferred:
            # Disambiguate second IP column as destination_ip
            if inferred == "source_ip" and "source_ip" in suggestions.values():
                inferred = "destination_ip"
            suggestions[header] = inferred

    return suggestions


def requires_manual_mapping(headers: list[str]) -> bool:
    """Return True when structured headers do not closely match known built-in schemas."""
    if not headers:
        return False
    norm_headers = {h.strip().lower().replace(" ", "_").replace("-", "_") for h in headers}
    known_hits = len(norm_headers & _KNOWN_BUILTIN_COLUMNS)
    # If fewer than 2 recognized built-in schema columns match, require explicit mapping review
    return known_hits < 2
