"""Structured cross-source entity correlation using NetworkX and suspect profile identification."""

from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass

import networkx as nx

from app.core.constants import LEGAL_DISCLAIMER
from app.schemas.investigation import (
    ExtractedEntity,
    ExtractedOccurrence,
    Finding,
    GraphEdge,
    GraphNode,
    GraphResponse,
    ParsedRecord,
    SourceReference,
    SuspectProfile,
)
from app.services.extraction import canonicalize_entity
from app.services.ingestion import IngestedFile
from app.services.normalisation import make_entity_id

# Allowed entity-type pairs for constrained generic line co-occurrence fallback
_COMPATIBLE_GENERIC_PAIRS: set[frozenset[str]] = {
    frozenset({"suspect_id", "ip"}),
    frozenset({"suspect_id", "phone"}),
    frozenset({"suspect_id", "url"}),
    frozenset({"suspect_id", "account"}),
    frozenset({"suspect_id", "api_token"}),
    frozenset({"suspect_id", "employee_id"}),
    frozenset({"employee_id", "ip"}),
    frozenset({"employee_id", "mac"}),
    frozenset({"employee_id", "api_token"}),
    frozenset({"employee_id", "filename"}),
    frozenset({"api_token", "ip"}),
    frozenset({"api_token", "filename"}),
    frozenset({"transaction_id", "account"}),
    frozenset({"transaction_id", "upi_id"}),
    frozenset({"transaction_id", "ip"}),
    frozenset({"transaction_id", "phone"}),
    frozenset({"account", "upi_id"}),
    frozenset({"phone", "upi_id"}),
    frozenset({"username", "profile_url"}),
    frozenset({"username", "url"}),
    frozenset({"username", "phone"}),
    frozenset({"device_id", "mac"}),
    frozenset({"device_id", "employee_id"}),
}

_STRENGTH_BASE_CONFIDENCE: dict[str, tuple[float, float, str]] = {
    # strength_key: (base_conf, max_conf, label)
    "direct_structured": (0.86, 0.98, "Direct structured field"),
    "explicit_contextual": (0.76, 0.93, "Explicit contextual link"),
    "normalised_match": (0.80, 0.95, "Normalised identifier match"),
    "temporal_association": (0.62, 0.78, "Temporal association"),
    "weak_cooccurrence": (0.46, 0.62, "Weak co-occurrence"),
}

_CHAT_PREFIX_RE = re.compile(r"^\[[^\]]+\]\s+([^:]+?):\s*(.+)$")
_URL_REF_RE = re.compile(r"[?&]ref=(S-\d{2,})", re.IGNORECASE)
_URL_ACC_RE = re.compile(r"[?&]account=(ACC-\d+)", re.IGNORECASE)


@dataclass
class _EdgeEvidenceItem:
    ref: SourceReference
    relationship_type: str
    reason: str
    strength: str


def _lookup_entity_id(
    entity_map: dict[str, ExtractedEntity],
    value: str | None,
    candidate_types: tuple[str, ...],
) -> str | None:
    if not value:
        return None
    for etype in candidate_types:
        canon = canonicalize_entity(etype, value)
        eid = make_entity_id(etype, canon)
        if eid in entity_map:
            return eid
    return None


def _line_ref(
    file_name: str,
    line_number: int,
    line_end: int,
    raw_text: str,
    fields: dict | None = None,
) -> SourceReference:
    lines = raw_text.strip().splitlines()
    snippet = lines[0][:200] if lines else ""
    lt = str(fields.get("location_type") or "line") if fields else "line"
    ll = str(fields["location_label"]) if fields and fields.get("location_label") else None
    return SourceReference(
        file_name=file_name,
        line_number=line_number,
        line_end=line_end,
        snippet=snippet,
        location_type=lt,
        location_label=ll,
    )


def _find_occurrences_for_record(
    occurrences: list[ExtractedOccurrence],
    file_name: str,
    line_start: int,
    line_end: int,
) -> list[ExtractedOccurrence]:
    return [
        o
        for o in occurrences
        if o.source_ref.file_name == file_name and line_start <= o.source_ref.line_number <= line_end
    ]


def _extract_eml_relations(
    ingested: IngestedFile,
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_in_file: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    fname = ingested.info.file_name
    from_occ = [o for o in occs_in_file if o.entity_type == "email" and o.source_ref.line_number == int(record.fields.get("from_line", 1))]
    sender_eid = (
        make_entity_id(from_occ[0].entity_type, from_occ[0].canonical_value)
        if from_occ
        else None
    )

    # 1. Received header IP -> sender email (email relay origin)
    for occ in occs_in_file:
        line_txt = ingested.raw_lines[occ.source_ref.line_number - 1].lower()
        if occ.entity_type == "ip" and line_txt.startswith("received:") and sender_eid:
            emit(
                sender_eid,
                make_entity_id("ip", occ.canonical_value),
                "ORIGINATED_FROM_IP",
                f"Email Received header links sender to relay IP {occ.canonical_value}.",
                "direct_structured",
                occ.source_ref,
            )

    # 2. Sender email -> phishing URL in body; URL ref/account params -> suspect/account
    for occ in occs_in_file:
        if occ.entity_type == "url":
            url_eid = make_entity_id("url", occ.canonical_value)
            if sender_eid:
                emit(
                    sender_eid,
                    url_eid,
                    "CONTAINED_URL",
                    f"Email body from sender contains URL {occ.canonical_value}.",
                    "direct_structured",
                    occ.source_ref,
                )
            ref_m = _URL_REF_RE.search(occ.canonical_value)
            if ref_m:
                sus_eid = _lookup_entity_id(entity_map, ref_m.group(1), ("suspect_id",))
                if sus_eid:
                    emit(
                        sus_eid,
                        url_eid,
                        "ASSOCIATED_WITH_URL",
                        f"URL query parameter references suspect identifier {ref_m.group(1).upper()}.",
                        "explicit_contextual",
                        occ.source_ref,
                    )

    # 3. Same-line body attribution (e.g., "support officer S-01 on +91-98XXXXXX10")
    by_line: dict[int, list[ExtractedOccurrence]] = defaultdict(list)
    for occ in occs_in_file:
        by_line[occ.source_ref.line_number].append(occ)
    for ln, line_occs in by_line.items():
        suspects = [o for o in line_occs if o.entity_type == "suspect_id"]
        phones = [o for o in line_occs if o.entity_type == "phone"]
        for s in suspects:
            for p in phones:
                emit(
                    make_entity_id("suspect_id", s.canonical_value),
                    make_entity_id("phone", p.canonical_value),
                    "USES_PHONE",
                    f"Email body line {ln} attributes contact phone {p.canonical_value} to {s.canonical_value}.",
                    "explicit_contextual",
                    p.source_ref,
                )


def _extract_transaction_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    emit: callable,
) -> None:
    fields = record.fields
    txn_eid = _lookup_entity_id(entity_map, fields.get("transaction_id") or fields.get("reference_id"), ("transaction_id",))
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text, fields)
    from_eid = _lookup_entity_id(entity_map, fields.get("from_account") or fields.get("sender") or fields.get("account_number"), ("account",))
    to_eid = _lookup_entity_id(entity_map, fields.get("to_account") or fields.get("receiver"), ("account",))
    upi_eid = _lookup_entity_id(entity_map, fields.get("upi_id"), ("upi_id",))
    ip_eid = _lookup_entity_id(entity_map, fields.get("initiated_ip") or fields.get("source_ip"), ("ip",))
    phone_eid = _lookup_entity_id(entity_map, fields.get("beneficiary_phone") or fields.get("phone"), ("phone",))

    if not txn_eid and upi_eid and (from_eid or to_eid):
        acc_target = to_eid or from_eid
        if acc_target:
            emit(upi_eid, acc_target, "LINKED_TO_ACCOUNT", f"Financial record links UPI ID {fields.get('upi_id')} with account.", "direct_structured", ref)
        return
    if not txn_eid:
        return

    try:
        amount = float(fields.get("amount_inr") or fields.get("transaction_amount") or 0)
    except ValueError:
        amount = 0.0
    remarks = str(fields.get("remarks") or fields.get("description") or "").lower()
    is_anomalous = amount >= 10000.0 or any(k in remarks for k in ("mule", "cashout", "kyc", "collect"))

    if upi_eid:
        emit(txn_eid, upi_eid, "PAID_VIA_UPI", f"Transaction {fields.get('transaction_id')} used UPI ID {fields.get('upi_id')}.", "direct_structured", ref)
    if upi_eid and to_eid:
        emit(upi_eid, to_eid, "LINKED_TO_ACCOUNT", f"UPI handle {fields.get('upi_id')} settled into account {fields.get('to_account') or fields.get('receiver')}.", "direct_structured", ref)
    if upi_eid and from_eid and not to_eid:
        emit(upi_eid, from_eid, "LINKED_TO_ACCOUNT", f"UPI handle {fields.get('upi_id')} linked to account {fields.get('from_account') or fields.get('sender')}.", "direct_structured", ref)

    if from_eid:
        emit(
            txn_eid,
            from_eid,
            "INVOLVES_ACCOUNT",
            f"Transaction {fields.get('transaction_id')} debited source account {fields.get('from_account')}.",
            "direct_structured",
            ref,
        )
    if to_eid:
        emit(
            txn_eid,
            to_eid,
            "INVOLVES_ACCOUNT",
            f"Transaction {fields.get('transaction_id')} credited beneficiary account {fields.get('to_account')}.",
            "direct_structured",
            ref,
        )
    if ip_eid:
        emit(
            txn_eid,
            ip_eid,
            "INITIATED_FROM_IP",
            f"Transaction {fields.get('transaction_id')} initiated from IP {fields.get('initiated_ip')}.",
            "direct_structured",
            ref,
        )
    if phone_eid:
        emit(
            txn_eid,
            phone_eid,
            "BENEFICIARY_PHONE",
            f"Transaction {fields.get('transaction_id')} lists beneficiary phone {fields.get('beneficiary_phone')}.",
            "direct_structured",
            ref,
        )
    if is_anomalous and from_eid and to_eid:
        emit(
            from_eid,
            to_eid,
            "TRANSFERRED_FUNDS_TO",
            f"High-value or anomalous transfer ({fields.get('transaction_id')}) moved funds from {fields.get('from_account')} to {fields.get('to_account')}.",
            "direct_structured",
            ref,
        )
    if is_anomalous and to_eid and phone_eid:
        emit(
            to_eid,
            phone_eid,
            "LINKED_ACCOUNT_PHONE",
            f"Suspicious beneficiary account {fields.get('to_account')} is paired with phone {fields.get('beneficiary_phone')} in {fields.get('transaction_id')}.",
            "direct_structured",
            ref,
        )


def _extract_web_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    url_val = str(fields.get("url", ""))
    url_eid = _lookup_entity_id(entity_map, url_val, ("url",))
    server_eid = _lookup_entity_id(entity_map, fields.get("server"), ("ip",))
    actor_eid = _lookup_entity_id(entity_map, record.actor, ("suspect_id", "employee_id"))
    account_eid = _lookup_entity_id(entity_map, fields.get("account"), ("account",))

    # Client IP (first IP token at line start)
    first_tok = record.raw_text.strip().split()[0] if record.raw_text.strip() else ""
    client_ip_eid = _lookup_entity_id(entity_map, first_tok, ("ip",))

    if actor_eid and client_ip_eid:
        emit(
            actor_eid,
            client_ip_eid,
            "OPERATED_FROM_IP",
            f"Web access log attributes request by {record.actor} to client IP {first_tok}.",
            "direct_structured",
            ref,
        )
    if actor_eid and url_eid:
        emit(
            actor_eid,
            url_eid,
            "ASSOCIATED_WITH_URL",
            f"Web access log records {record.actor} accessing {url_val}.",
            "direct_structured",
            ref,
        )
    if url_eid and server_eid:
        emit(
            url_eid,
            server_eid,
            "HOSTED_ON_IP",
            f"Web access log indicates {url_val} was served by {fields.get('server')}.",
            "direct_structured",
            ref,
        )
    if url_eid and account_eid and fields.get("http_method") == "POST":
        emit(
            url_eid,
            account_eid,
            "SUBMITTED_ACCOUNT_CREDENTIALS",
            f"Credential submission POST to {url_val} referenced account {fields.get('account')}.",
            "direct_structured",
            ref,
        )

    # URL query parameter attribution (?ref=S-01 or ?account=ACC-1042)
    if url_eid:
        ref_m = _URL_REF_RE.search(url_val)
        if ref_m:
            sus_eid = _lookup_entity_id(entity_map, ref_m.group(1), ("suspect_id",))
            if sus_eid:
                emit(
                    sus_eid,
                    url_eid,
                    "ASSOCIATED_WITH_URL",
                    f"Requested URL carries suspect reference parameter {ref_m.group(1).upper()}.",
                    "explicit_contextual",
                    ref,
                )
        acc_m = _URL_ACC_RE.search(url_val)
        if acc_m:
            acc_eid = _lookup_entity_id(entity_map, acc_m.group(1), ("account",))
            if acc_eid:
                emit(
                    acc_eid,
                    url_eid,
                    "REFERENCED_IN_URL",
                    f"Requested URL query parameter targets account {acc_m.group(1).upper()}.",
                    "explicit_contextual",
                    ref,
                )


def _extract_vpn_or_ad_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    emp_eid = _lookup_entity_id(
        entity_map,
        fields.get("employee_id") or fields.get("user") or record.actor,
        ("employee_id",),
    )
    if not emp_eid:
        return

    src_ip = fields.get("source_ip") or fields.get("src_ip")
    ip_eid = _lookup_entity_id(entity_map, str(src_ip) if src_ip else None, ("ip",))
    mac_val = fields.get("workstation_mac") or fields.get("mac")
    mac_eid = _lookup_entity_id(entity_map, str(mac_val) if mac_val else None, ("mac",))

    if ip_eid:
        emit(
            emp_eid,
            ip_eid,
            "AUTHENTICATED_FROM_IP",
            f"Authentication/logon record links {fields.get('employee_id') or fields.get('user')} to source IP {src_ip}.",
            "direct_structured",
            ref,
        )
    if mac_eid:
        emit(
            emp_eid,
            mac_eid,
            "ASSIGNED_WORKSTATION_MAC",
            f"Authentication/AD record correlates {fields.get('employee_id') or fields.get('user')} with workstation MAC {mac_val}.",
            "direct_structured",
            ref,
        )


def _extract_firewall_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    user_eid = _lookup_entity_id(entity_map, fields.get("user") or record.actor, ("employee_id", "suspect_id"))
    src_ip = fields.get("src")
    src_eid = _lookup_entity_id(entity_map, str(src_ip) if src_ip else None, ("ip",))
    if user_eid and src_eid:
        emit(
            user_eid,
            src_eid,
            "AUTHENTICATED_FROM_IP",
            f"Firewall log records {fields.get('event', 'tunnel')} traffic for {fields.get('user')} from source IP {src_ip}.",
            "direct_structured",
            ref,
        )


def _extract_cloud_json_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    actor_val = fields.get("actor") or fields.get("employee_id") or fields.get("user")
    actor_eid = _lookup_entity_id(entity_map, str(actor_val) if actor_val else None, ("employee_id", "suspect_id"))
    ip_val = fields.get("source_ip")
    ip_eid = _lookup_entity_id(entity_map, str(ip_val) if ip_val else None, ("ip",))
    tok_val = fields.get("api_token")
    tok_eid = _lookup_entity_id(entity_map, str(tok_val) if tok_val else None, ("api_token",))
    file_val = fields.get("file_name")
    file_eid = _lookup_entity_id(entity_map, str(file_val) if file_val else None, ("filename",))
    sec_file_val = fields.get("secondary_file")
    sec_file_eid = _lookup_entity_id(entity_map, str(sec_file_val) if sec_file_val else None, ("filename",))

    is_external = "UNAUTHORIZED" in str(fields.get("action", "")).upper() or "EXTERNAL" in str(fields.get("action", "")).upper()

    if actor_eid and ip_eid:
        rel_type = "OPERATED_FROM_IP" if actor_eid.startswith("suspect_id:") else "AUTHENTICATED_FROM_IP"
        emit(
            actor_eid,
            ip_eid,
            rel_type,
            f"Cloud audit event {fields.get('event_id', '')} links actor {actor_val} to IP {ip_val}.",
            "direct_structured",
            ref,
        )
    if actor_eid and tok_eid:
        rel_type = "USED_API_TOKEN" if actor_eid.startswith("suspect_id:") else "ISSUED_OR_USED_TOKEN"
        emit(
            actor_eid,
            tok_eid,
            rel_type,
            f"Cloud audit event {fields.get('event_id', '')} shows actor {actor_val} using token {tok_val}.",
            "direct_structured",
            ref,
        )
    if actor_eid and file_eid and not is_external:
        emit(
            actor_eid,
            file_eid,
            "ACCESSED_FILE",
            f"Cloud audit event {fields.get('event_id', '')} records {actor_val} downloading {file_val}.",
            "direct_structured",
            ref,
        )
    if tok_eid and ip_eid and is_external:
        emit(
            tok_eid,
            ip_eid,
            "TOKEN_USED_FROM_IP",
            f"Cloud audit event {fields.get('event_id', '')} used API token {tok_val} from external IP {ip_val}.",
            "direct_structured",
            ref,
        )
    if tok_eid and file_eid and (file_val == "repo_snapshot.zip" or is_external or "ARCHIVE" in str(fields.get("action", "")).upper()):
        emit(
            tok_eid,
            file_eid,
            "TOKEN_ACCESSED_FILE",
            f"API token {tok_val} authorized download of archive {file_val}.",
            "direct_structured",
            ref,
        )
    if actor_eid and sec_file_eid and not is_external:
        emit(
            actor_eid,
            sec_file_eid,
            "ACCESSED_FILE",
            f"Cloud audit event {fields.get('event_id', '')} also references {sec_file_val}.",
            "direct_structured",
            ref,
        )


def _extract_chat_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    m = _CHAT_PREFIX_RE.match(record.raw_text.strip())
    if not m:
        return
    prefix, message = m.groups()
    msg_lower = message.lower()

    # Entities appearing in the sender prefix (left of ':')
    prefix_eids: list[str] = []
    for occ in occs_on_line:
        if occ.raw_value in prefix:
            eid = make_entity_id(occ.entity_type, occ.canonical_value)
            if eid in entity_map and eid not in prefix_eids:
                prefix_eids.append(eid)

    # Sender alias correlation (e.g. "+91-98XXXXXX10 (S-01)" or "EMP-2217 (S-02)")
    if len(prefix_eids) >= 2:
        for i in range(len(prefix_eids)):
            for j in range(i + 1, len(prefix_eids)):
                u, v = prefix_eids[i], prefix_eids[j]
                pair = {entity_map[u].entity_type, entity_map[v].entity_type}
                if pair == {"suspect_id", "phone"}:
                    emit(u, v, "USES_PHONE", "Chat sender header attributes phone number to suspect handle.", "explicit_contextual", ref)
                elif pair == {"suspect_id", "employee_id"}:
                    emit(u, v, "CORRELATES_WITH_EMPLOYEE", "Chat sender header links employee ID and suspect handle.", "explicit_contextual", ref)

    is_suspect_or_emp_sender = any(
        entity_map[eid].entity_type in {"suspect_id", "employee_id"} for eid in prefix_eids
    )
    if not is_suspect_or_emp_sender:
        return

    # Link suspect/employee/sender phone ONLY to targeted investigative entities in the message body
    body_occs = [o for o in occs_on_line if o.raw_value not in prefix]
    for s_eid in prefix_eids:
        s_ent = entity_map[s_eid]
        for occ in body_occs:
            t_eid = make_entity_id(occ.entity_type, occ.canonical_value)
            if t_eid not in entity_map or t_eid == s_eid:
                continue
            if occ.entity_type == "api_token":
                rel = "USED_API_TOKEN" if s_ent.entity_type == "suspect_id" else "ISSUED_OR_USED_TOKEN"
                emit(s_eid, t_eid, rel, f"Chat message by {s_ent.canonical_value} shared API token {occ.canonical_value}.", "explicit_contextual", ref)
            elif occ.entity_type == "account":
                acc_val = occ.canonical_value
                # Only treat account as suspect-linked beneficiary if targeted (to/into/beneficiary), not "from ACC-..."
                is_targeted = bool(
                    re.search(
                        rf"\b(?:to|into|beneficiary)\s+{re.escape(acc_val)}\b",
                        message,
                        re.IGNORECASE,
                    )
                )
                if is_targeted:
                    if s_ent.entity_type == "suspect_id":
                        emit(s_eid, t_eid, "LINKED_TO_ACCOUNT", f"Chat instructions from {s_ent.canonical_value} direct funds to {acc_val}.", "explicit_contextual", ref)
                    elif s_ent.entity_type == "phone":
                        emit(s_eid, t_eid, "LINKED_ACCOUNT_PHONE", f"Chat sender phone {s_ent.canonical_value} directed funds into {acc_val}.", "explicit_contextual", ref)
            elif occ.entity_type == "ip" and s_ent.entity_type == "suspect_id" and ("via " in msg_lower or "from " in msg_lower or "on " in msg_lower):
                emit(s_eid, t_eid, "OPERATED_FROM_IP", f"Chat message attributes activity by {s_ent.canonical_value} to IP {occ.canonical_value}.", "explicit_contextual", ref)
            elif occ.entity_type == "filename" and s_ent.entity_type == "employee_id":
                emit(s_eid, t_eid, "ACCESSED_FILE", f"Chat message by {s_ent.canonical_value} references exported file {occ.canonical_value}.", "explicit_contextual", ref)

    # Also link API token <-> external IP / archive when explicitly co-mentioned in token-sharing/mirror chat
    tok_occs = [o for o in body_occs if o.entity_type == "api_token"]
    for tok in tok_occs:
        tok_eid = make_entity_id("api_token", tok.canonical_value)
        for occ in body_occs:
            if occ.entity_type == "ip":
                emit(tok_eid, make_entity_id("ip", occ.canonical_value), "TOKEN_USED_FROM_IP", f"Chat message pairs API token {tok.canonical_value} with external IP {occ.canonical_value}.", "explicit_contextual", ref)
            elif occ.entity_type == "filename" and ("mirror" in msg_lower or "download" in msg_lower) and occ.canonical_value == "repo_snapshot.zip":
                emit(tok_eid, make_entity_id("filename", occ.canonical_value), "TOKEN_ACCESSED_FILE", f"Chat message links token {tok.canonical_value} to mirror download of {occ.canonical_value}.", "explicit_contextual", ref)


def _extract_device_note_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)

    # Device triage line 1: MAC + OWNER_PHONE + ACCOUNT
    mac_eid = _lookup_entity_id(entity_map, fields.get("mac"), ("mac",))
    owner_phone_eid = _lookup_entity_id(entity_map, fields.get("owner_phone"), ("phone",))
    acc_eid = _lookup_entity_id(entity_map, fields.get("account"), ("account",))
    if mac_eid and owner_phone_eid:
        emit(mac_eid, owner_phone_eid, "DEVICE_OWNER_PHONE", f"Device triage associates MAC {fields.get('mac')} with owner phone {fields.get('owner_phone')}.", "direct_structured", ref)
    if owner_phone_eid and acc_eid:
        emit(owner_phone_eid, acc_eid, "ACCOUNT_OWNER_PHONE", f"Device triage links owner phone {fields.get('owner_phone')} to victim account {fields.get('account')}.", "direct_structured", ref)

    # Browser history line: URL -> ref=S-01 (do NOT link victim device notes URL to server IP unless URL hosts it)
    url_occ = next((o for o in occs_on_line if o.entity_type == "url"), None)
    if url_occ:
        url_eid = make_entity_id("url", url_occ.canonical_value)
        ref_m = _URL_REF_RE.search(url_occ.canonical_value)
        if ref_m:
            sus_eid = _lookup_entity_id(entity_map, ref_m.group(1), ("suspect_id",))
            if sus_eid:
                emit(sus_eid, url_eid, "ASSOCIATED_WITH_URL", f"Browser history URL carries suspect ref {ref_m.group(1).upper()}.", "explicit_contextual", ref)

    # SMS inbound line: sender + ref + body ACC
    sender_eid = _lookup_entity_id(entity_map, fields.get("sender"), ("phone",))
    ref_eid = _lookup_entity_id(entity_map, fields.get("ref"), ("suspect_id", "transaction_id"))
    if sender_eid and ref_eid and ref_eid.startswith("suspect_id:"):
        emit(ref_eid, sender_eid, "USES_PHONE", f"Device SMS triage links sender {fields.get('sender')} with ref {fields.get('ref')}.", "explicit_contextual", ref)
    for occ in occs_on_line:
        if occ.entity_type == "account":
            to_acc_eid = make_entity_id("account", occ.canonical_value)
            if ref_eid and ref_eid.startswith("suspect_id:"):
                emit(ref_eid, to_acc_eid, "LINKED_TO_ACCOUNT", f"SMS prompt attributed to {fields.get('ref')} references beneficiary {occ.canonical_value}.", "explicit_contextual", ref)
            if sender_eid:
                emit(sender_eid, to_acc_eid, "LINKED_ACCOUNT_PHONE", f"SMS from {fields.get('sender')} solicits transfer to {occ.canonical_value}.", "explicit_contextual", ref)

    # Bank alert SMS: ref=TXN -> from=ACC, to=ACC
    if ref_eid and ref_eid.startswith("transaction_id:"):
        from_eid = _lookup_entity_id(entity_map, fields.get("from"), ("account",))
        to_eid = _lookup_entity_id(entity_map, fields.get("to"), ("account",))
        if from_eid:
            emit(ref_eid, from_eid, "INVOLVES_ACCOUNT", f"Bank alert SMS links {fields.get('ref')} to source account {fields.get('from')}.", "direct_structured", ref)
        if to_eid:
            emit(ref_eid, to_eid, "INVOLVES_ACCOUNT", f"Bank alert SMS links {fields.get('ref')} to destination account {fields.get('to')}.", "direct_structured", ref)


def _extract_messaging_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    """Extract structured links from WhatsApp, SMS, and CSV/JSON/MBOX email logs."""
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    et = record.event_type.upper()

    sender_val = fields.get("from") or fields.get("sender") or fields.get("address") or record.actor
    recipient_val = fields.get("to") or fields.get("recipient")
    sender_eid = _lookup_entity_id(
        entity_map,
        str(sender_val) if sender_val else None,
        ("email", "phone", "suspect_id", "employee_id"),
    )
    recipient_eid = _lookup_entity_id(
        entity_map,
        str(recipient_val) if recipient_val else None,
        ("email", "phone", "suspect_id", "employee_id"),
    )

    if sender_eid and recipient_eid and sender_eid != recipient_eid:
        rel_type = "SENT_EMAIL_TO" if "EMAIL" in et else "MESSAGED_CONTACT"
        emit(
            sender_eid,
            recipient_eid,
            rel_type,
            f"{et} record connects sender {sender_val} with recipient {recipient_val}.",
            "direct_structured",
            ref,
        )

    for occ in occs_on_line:
        t_eid = make_entity_id(occ.entity_type, occ.canonical_value)
        if t_eid not in entity_map or t_eid == sender_eid:
            continue
        if sender_eid and occ.entity_type == "url":
            emit(
                sender_eid,
                t_eid,
                "CONTAINED_URL",
                f"{et} sent by {sender_val} contained URL {occ.canonical_value}.",
                "direct_structured",
                ref,
            )
        elif sender_eid and occ.entity_type == "api_token":
            emit(
                sender_eid,
                t_eid,
                "USED_API_TOKEN",
                f"{et} sent by {sender_val} exposed API token {occ.canonical_value}.",
                "explicit_contextual",
                ref,
            )
        elif sender_eid and occ.entity_type == "account":
            emit(
                sender_eid,
                t_eid,
                "LINKED_TO_ACCOUNT",
                f"{et} from {sender_val} referenced financial account {occ.canonical_value}.",
                "explicit_contextual",
                ref,
            )
        elif sender_eid and occ.entity_type == "transaction_id":
            emit(
                sender_eid,
                t_eid,
                "REFERENCED_TRANSACTION",
                f"{et} from {sender_val} cited transaction {occ.canonical_value}.",
                "explicit_contextual",
                ref,
            )


def _extract_cdr_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text, fields)
    caller_eid = _lookup_entity_id(entity_map, fields.get("caller") or fields.get("sender"), ("phone",))
    callee_eid = _lookup_entity_id(entity_map, fields.get("callee") or fields.get("receiver"), ("phone",))
    if caller_eid and callee_eid and caller_eid != callee_eid:
        emit(
            caller_eid,
            callee_eid,
            "CALLED_NUMBER",
            f"CDR entry records communication between {fields.get('caller') or fields.get('sender')} and {fields.get('callee') or fields.get('receiver')}.",
            "direct_structured",
            ref,
        )


def _extract_network_pcap_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text, fields)
    src_eid = _lookup_entity_id(entity_map, fields.get("source_ip"), ("ip",))
    dst_eid = _lookup_entity_id(entity_map, fields.get("destination_ip"), ("ip",))
    dom_eid = _lookup_entity_id(entity_map, fields.get("dns_query") or fields.get("domain"), ("domain",))
    url_eid = _lookup_entity_id(entity_map, fields.get("url"), ("url",))

    if src_eid and dst_eid and src_eid != dst_eid:
        emit(src_eid, dst_eid, "COMMUNICATED_WITH_IP", f"Network/PCAP {fields.get('protocol', '')} packet connects {fields.get('source_ip')} to {fields.get('destination_ip')}.", "direct_structured", ref)
    if src_eid and dom_eid:
        emit(src_eid, dom_eid, "QUERIED_DOMAIN", f"Host {fields.get('source_ip')} queried domain {fields.get('dns_query') or fields.get('domain')}.", "direct_structured", ref)
    if src_eid and url_eid:
        emit(src_eid, url_eid, "ACCESSED_URL", f"Source IP {fields.get('source_ip')} requested URL {fields.get('url')}.", "direct_structured", ref)


def _extract_document_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text, record.fields)
    acc_eids = [make_entity_id(o.entity_type, o.canonical_value) for o in occs_on_line if o.entity_type == "account"]
    upi_eids = [make_entity_id(o.entity_type, o.canonical_value) for o in occs_on_line if o.entity_type == "upi_id"]
    txn_eids = [make_entity_id(o.entity_type, o.canonical_value) for o in occs_on_line if o.entity_type == "transaction_id"]
    url_eids = [make_entity_id(o.entity_type, o.canonical_value) for o in occs_on_line if o.entity_type == "url"]
    email_eids = [make_entity_id(o.entity_type, o.canonical_value) for o in occs_on_line if o.entity_type == "email"]

    for t in txn_eids:
        for a in acc_eids:
            emit(t, a, "INVOICE_REFERENCES_ACCOUNT", f"Document {record.source_file} links transaction {t.split(':',1)[1]} and account {a.split(':',1)[1]}.", "explicit_contextual", ref)
        for u in upi_eids:
            emit(t, u, "PAID_VIA_UPI", f"Document {record.source_file} links transaction and UPI handle.", "explicit_contextual", ref)
    for e in email_eids:
        for url in url_eids:
            emit(e, url, "DOCUMENT_LINKS_URL", f"Document {record.source_file} associates email {e.split(':',1)[1]} with URL.", "explicit_contextual", ref)
    for a in acc_eids:
        for u in upi_eids:
            emit(a, u, "LINKED_TO_ACCOUNT", f"Document {record.source_file} co-references account and UPI ID.", "explicit_contextual", ref)


def _extract_social_media_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    fields = record.fields
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text, fields)
    user_eid = _lookup_entity_id(entity_map, fields.get("username"), ("username",))
    prof_eid = _lookup_entity_id(entity_map, fields.get("profile_url"), ("profile_url",))
    anchor_eids = [eid for eid in (user_eid, prof_eid) if eid]

    if user_eid and prof_eid:
        emit(user_eid, prof_eid, "SOCIAL_PROFILE_LINK", f"Social export ties handle {fields.get('username')} to profile URL.", "direct_structured", ref)

    for anchor in anchor_eids:
        for occ in occs_on_line:
            t_eid = make_entity_id(occ.entity_type, occ.canonical_value)
            if t_eid not in entity_map or t_eid == anchor:
                continue
            if occ.entity_type == "url":
                emit(anchor, t_eid, "SHARED_URL", f"Public profile/post shared URL {occ.canonical_value}.", "explicit_contextual", ref)
            elif occ.entity_type == "phone":
                emit(anchor, t_eid, "MENTIONED_PHONE", f"Public post/profile mentioned contact {occ.canonical_value}.", "explicit_contextual", ref)
            elif occ.entity_type in {"account", "upi_id"}:
                emit(anchor, t_eid, "LINKED_TO_ACCOUNT", f"Public post/profile advertised payment identifier {occ.canonical_value}.", "explicit_contextual", ref)


def _extract_generic_constrained_relations(
    record: ParsedRecord,
    entity_map: dict[str, ExtractedEntity],
    occs_on_line: list[ExtractedOccurrence],
    emit: callable,
) -> None:
    """Fallback for unstructured lines: only link compatible entity types with weak_cooccurrence confidence."""
    ref = _line_ref(record.source_file, record.line_number, record.line_end, record.raw_text)
    eids = sorted(
        {
            make_entity_id(o.entity_type, o.canonical_value)
            for o in occs_on_line
            if make_entity_id(o.entity_type, o.canonical_value) in entity_map
        }
    )
    for i in range(len(eids)):
        for j in range(i + 1, len(eids)):
            u, v = eids[i], eids[j]
            pair = frozenset({entity_map[u].entity_type, entity_map[v].entity_type})
            if pair in _COMPATIBLE_GENERIC_PAIRS:
                emit(
                    u,
                    v,
                    "CO_OCCURS_WITH",
                    f"Weak co-occurrence on same line in {record.source_file}.",
                    "weak_cooccurrence",
                    ref,
                )


def build_correlation_graph(
    case_id: str,
    ingested_files: list[IngestedFile],
    entities: list[ExtractedEntity],
    occurrences: list[ExtractedOccurrence],
) -> tuple[nx.Graph, GraphResponse]:
    """
    Build a NetworkX entity correlation graph using structured evidence semantics,
    entity-type compatibility, and confidence stratification.
    """
    entity_map: dict[str, ExtractedEntity] = {e.entity_id: e for e in entities}
    occ_by_file_line: dict[tuple[str, int], list[ExtractedOccurrence]] = defaultdict(list)
    occ_by_file: dict[str, list[ExtractedOccurrence]] = defaultdict(list)
    for occ in occurrences:
        occ_by_file_line[(occ.source_ref.file_name, occ.source_ref.line_number)].append(occ)
        occ_by_file[occ.source_ref.file_name].append(occ)

    edge_evidence: dict[tuple[str, str], list[_EdgeEvidenceItem]] = defaultdict(list)

    def emit(
        u: str,
        v: str,
        relationship_type: str,
        reason: str,
        strength: str,
        ref: SourceReference,
    ) -> None:
        if u == v or u not in entity_map or v not in entity_map:
            return
        canon_u, canon_v = (u, v) if u < v else (v, u)
        edge_evidence[(canon_u, canon_v)].append(
            _EdgeEvidenceItem(
                ref=ref,
                relationship_type=relationship_type,
                reason=reason,
                strength=strength,
            )
        )

    for ingested in ingested_files:
        fname = ingested.info.file_name
        ftype = ingested.info.file_type

        if ftype in {"eml", "mbox"}:
            for record in ingested.records:
                msg_start = min(record.line_number, int(record.fields.get("from_line", record.line_number)))
                # Scan up to 10 lines before Date/From for Received headers inside the same message block
                block_start = max(1, msg_start - 10) if ftype == "mbox" else 1
                msg_occs = [
                    o
                    for o in occ_by_file[fname]
                    if block_start <= o.source_ref.line_number <= record.line_end
                ]
                _extract_eml_relations(ingested, record, entity_map, msg_occs, emit)
            continue

        for record in ingested.records:
            et = record.event_type.upper()
            occs_on_line = _find_occurrences_for_record(
                occurrences, fname, record.line_number, record.line_end
            )

            if "transaction_id" in record.fields or et in {"FINANCIAL_TRANSACTION", "FINANCIAL_XLSX_RECORD"}:
                _extract_transaction_relations(record, entity_map, emit)
            elif et == "CDR_CALL" or ("caller" in record.fields and "callee" in record.fields):
                _extract_cdr_relations(record, entity_map, emit)
            elif et.startswith("PCAP_") or et == "NETWORK_FLOW" or ("source_ip" in record.fields and "destination_ip" in record.fields):
                _extract_network_pcap_relations(record, entity_map, emit)
            elif et in {"PDF_PAGE", "DOCX_PARAGRAPH", "DOCX_TABLE_ROW", "DOCX_HYPERLINK", "XLSX_ROW"}:
                _extract_document_relations(record, entity_map, occs_on_line, emit)
            elif et == "SOCIAL_POST" or "username" in record.fields or "profile_url" in record.fields:
                _extract_social_media_relations(record, entity_map, occs_on_line, emit)
            elif et in {"WEB_GET", "WEB_POST"}:
                _extract_web_relations(record, entity_map, occs_on_line, emit)
            elif "VPN_AUTH" in et or et.startswith("AD_EVENT_") or "active_directory" in fname.lower():
                _extract_vpn_or_ad_relations(record, entity_map, emit)
            elif "firewall" in fname.lower() or "VPN_TUNNEL" in et or "INTERNAL_CLOUD_PROXY" in et:
                _extract_firewall_relations(record, entity_map, emit)
            elif et in {"WHATSAPP_MESSAGE", "SMS_MESSAGE", "EMAIL_MESSAGE"}:
                _extract_messaging_relations(record, entity_map, occs_on_line, emit)
            elif ftype in {"json", "ndjson"}:
                _extract_cloud_json_relations(record, entity_map, emit)
            elif et == "CHAT_MESSAGE":
                _extract_chat_relations(record, entity_map, occs_on_line, emit)
            elif "device" in fname.lower() or any(
                k in record.fields for k in ("owner_phone", "resolved_ip", "from", "to")
            ):
                _extract_device_note_relations(record, entity_map, occs_on_line, emit)
            else:
                _extract_generic_constrained_relations(record, entity_map, occs_on_line, emit)

    graph = nx.Graph()
    for ent in entities:
        graph.add_node(
            ent.entity_id,
            label=ent.display_label,
            entity_type=ent.entity_type,
            occurrence_count=ent.occurrences,
            source_files=ent.source_files,
        )

    edges_out: list[GraphEdge] = []
    for idx, ((u, v), items) in enumerate(sorted(edge_evidence.items()), start=1):
        # Deduplicate SourceReferences while preserving strongest evidence tier
        dedup_refs: list[SourceReference] = []
        seen_ref_keys: set[tuple[str, int]] = set()
        for item in items:
            key = (item.ref.file_name, item.ref.line_number)
            if key not in seen_ref_keys:
                seen_ref_keys.add(key)
                dedup_refs.append(item.ref)
        dedup_refs.sort(key=lambda r: (r.file_name, r.line_number))

        # Select primary relationship item by highest strength tier
        best_item = max(
            items,
            key=lambda it: _STRENGTH_BASE_CONFIDENCE[it.strength][0],
        )
        base_conf, max_conf, strength_label = _STRENGTH_BASE_CONFIDENCE[best_item.strength]
        shared_files = {r.file_name for r in dedup_refs}

        confidence = round(
            min(
                max_conf,
                base_conf
                + 0.04 * max(0, len(shared_files) - 1)
                + 0.02 * max(0, len(dedup_refs) - 1),
            ),
            2,
        )

        reason = f"[{strength_label}] {best_item.reason} (Corroborated across {', '.join(sorted(shared_files))}.)"

        graph.add_edge(
            u,
            v,
            relationship_type=best_item.relationship_type,
            reason=reason,
            confidence=confidence,
            source_refs=dedup_refs,
        )
        edges_out.append(
            GraphEdge(
                id=f"EDGE-{idx:04d}",
                source=u,
                target=v,
                relationship_type=best_item.relationship_type,
                reason=reason,
                confidence=confidence,
                source_refs=dedup_refs,
            )
        )

    nodes_out: list[GraphNode] = []
    for ent in entities:
        degree = graph.degree(ent.entity_id) if ent.entity_id in graph else 0
        nodes_out.append(
            GraphNode(
                id=ent.entity_id,
                label=ent.display_label,
                entity_type=ent.entity_type,
                risk_score=0.0,
                is_suspect=(ent.entity_type == "suspect_id"),
                occurrence_count=ent.occurrences,
                source_files=ent.source_files,
                metadata={"degree": degree, "confidence": ent.confidence},
            )
        )

    response = GraphResponse(
        case_id=case_id,
        nodes=nodes_out,
        edges=edges_out,
        node_count=len(nodes_out),
        edge_count=len(edges_out),
    )
    return graph, response


def identify_suspect_profiles(
    graph: nx.Graph,
    entities: list[ExtractedEntity],
    findings: list[Finding],
    overall_risk_score: float,
) -> tuple[list[SuspectProfile], list[GraphNode]]:
    """
    Identify suspect profiles deterministically from suspect_id/employee_id/high-risk actor entities
    and compute node-level risk scores from linked findings.
    """
    entity_risk: dict[str, float] = defaultdict(float)
    entity_findings: dict[str, list[Finding]] = defaultdict(list)

    for f in findings:
        for val in f.entities_involved:
            entity_risk[val] += f.risk_contribution
            entity_findings[val].append(f)

    candidates: list[ExtractedEntity] = [
        e for e in entities if e.entity_type == "suspect_id"
    ]
    for e in entities:
        if e.entity_type == "employee_id" and entity_risk.get(e.canonical_value, 0.0) >= 25.0:
            candidates.append(e)

    profiles: list[SuspectProfile] = []
    suspect_values = {c.canonical_value for c in candidates}

    for cand in candidates:
        eid = cand.entity_id
        neighbors = list(graph.neighbors(eid)) if eid in graph else []
        linked_labels = sorted(
            {graph.nodes[n].get("label", n) for n in neighbors}
        )
        linked_findings = entity_findings.get(cand.canonical_value, [])

        direct_score = entity_risk.get(cand.canonical_value, 0.0)
        neighbor_score = sum(entity_risk.get(lbl, 0.0) * 0.25 for lbl in linked_labels)
        raw_score = min(100.0, max(direct_score, overall_risk_score * 0.85) + min(15.0, neighbor_score))
        risk_score = round(min(100.0, raw_score), 1)

        if risk_score >= 75:
            risk_level = "CRITICAL"
        elif risk_score >= 50:
            risk_level = "HIGH"
        elif risk_score >= 25:
            risk_level = "MEDIUM"
        else:
            risk_level = "LOW"

        rule_ids = sorted({f.rule_id for f in linked_findings})
        rationale = (
            f"Linked to {len(linked_labels)} correlated entities across {len(cand.source_files)} evidence files "
            f"({', '.join(cand.source_files)})"
            + (f" and triggered rules {', '.join(rule_ids)}." if rule_ids else ".")
        )

        refs: list[SourceReference] = []
        seen_refs: set[tuple[str, int]] = set()
        for r in cand.source_refs:
            k = (r.file_name, r.line_number)
            if k not in seen_refs:
                seen_refs.add(k)
                refs.append(r)

        profiles.append(
            SuspectProfile(
                suspect_id=cand.canonical_value,
                label=f"Suspect Profile {cand.canonical_value}",
                entity_type=cand.entity_type,
                risk_score=risk_score,
                risk_level=risk_level,
                linked_entities=linked_labels,
                rationale=rationale,
                disclaimer=LEGAL_DISCLAIMER,
                source_refs=refs,
            )
        )

    profiles.sort(key=lambda p: (-p.risk_score, p.suspect_id))

    updated_nodes: list[GraphNode] = []
    for ent in entities:
        degree = graph.degree(ent.entity_id) if ent.entity_id in graph else 0
        node_risk = round(min(100.0, entity_risk.get(ent.canonical_value, 0.0)), 1)
        updated_nodes.append(
            GraphNode(
                id=ent.entity_id,
                label=ent.display_label,
                entity_type=ent.entity_type,
                risk_score=node_risk,
                is_suspect=(ent.canonical_value in suspect_values),
                occurrence_count=ent.occurrences,
                source_files=ent.source_files,
                metadata={"degree": degree, "confidence": ent.confidence},
            )
        )

    return profiles, updated_nodes
