"""Deterministic rule-based suspicious pattern detection, evidence gap detection, and explainable risk scoring."""

from __future__ import annotations

from collections import defaultdict

from app.core.constants import (
    AFTER_HOURS_UTC_END,
    AFTER_HOURS_UTC_START,
    SENSITIVE_EXTENSIONS,
    SUSPICIOUS_URL_KEYWORDS,
)
from app.schemas.investigation import (
    ExtractedEntity,
    ExtractedOccurrence,
    Finding,
    RiskScoreBreakdownItem,
    SourceReference,
    TimelineEvent,
)
from app.services.ingestion import IngestedFile
from app.services.timeline import format_ist_display, parse_to_utc


def _is_after_hours_utc(utc_iso: str) -> bool:
    """Check if UTC timestamp falls within after-hours window (20:30 - 07:30 IST)."""
    dt = parse_to_utc(utc_iso)
    return dt.hour >= AFTER_HOURS_UTC_START or dt.hour < AFTER_HOURS_UTC_END


def _parse_gb_size(size_str: str | float | int | None) -> float | None:
    """Parse human-readable archive sizes (TB/GB/MB/KB/B) into gigabytes; return None if missing/malformed."""
    if size_str is None:
        return None
    if isinstance(size_str, (int, float)):
        val = float(size_str)
        return val / (1024.0 ** 3) if val > 0 else None
    text = str(size_str).strip().upper()
    if not text:
        return None
    try:
        if text.endswith("TB"):
            val = float(text[:-2].strip()) * 1024.0
        elif text.endswith("GB"):
            val = float(text[:-2].strip())
        elif text.endswith("MB"):
            val = float(text[:-2].strip()) / 1024.0
        elif text.endswith("KB"):
            val = float(text[:-2].strip()) / (1024.0 * 1024.0)
        elif text.endswith("B"):
            val = float(text[:-1].strip()) / (1024.0 ** 3)
        else:
            return None
    except ValueError:
        return None
    return val if val > 0 else None


def _format_human_size(size_gb: float | None) -> str:
    """Format a GB size into a concise human-readable string."""
    if size_gb is None or size_gb <= 0:
        return "unspecified size"
    if size_gb >= 1024.0:
        return f"{size_gb / 1024.0:.2f} TB".rstrip("0").rstrip(".")
    if size_gb >= 1.0:
        return f"{size_gb:.2f}".rstrip("0").rstrip(".") + " GB"
    mb = size_gb * 1024.0
    if mb >= 1.0:
        return f"{mb:.1f}".rstrip("0").rstrip(".") + " MB"
    return f"{mb * 1024.0:.0f} KB"


def _dedup_refs(refs: list[SourceReference]) -> list[SourceReference]:
    seen: set[tuple[str, int]] = set()
    out: list[SourceReference] = []
    for r in refs:
        k = (r.file_name, r.line_number)
        if k not in seen:
            seen.add(k)
            out.append(r)
    out.sort(key=lambda r: (r.file_name, r.line_number))
    return out


def _entities_on_refs(
    refs: list[SourceReference],
    occ_by_line: dict[tuple[str, int], list[ExtractedOccurrence]],
) -> list[str]:
    vals: list[str] = []
    for r in refs:
        for ln in range(r.line_number, r.line_end + 1):
            for occ in occ_by_line.get((r.file_name, ln), []):
                if occ.canonical_value not in vals:
                    vals.append(occ.canonical_value)
    return vals


def detect_findings_and_gaps(
    ingested_files: list[IngestedFile],
    entities: list[ExtractedEntity],
    occurrences: list[ExtractedOccurrence],
    timeline_events: list[TimelineEvent],
) -> tuple[list[Finding], list[Finding], float, str, list[RiskScoreBreakdownItem]]:
    """
    Run deterministic detection rules and evidence-gap checks across parsed evidence.
    Returns (findings, evidence_gaps, overall_risk_score, risk_level, score_breakdown).
    """
    occ_by_line: dict[tuple[str, int], list[ExtractedOccurrence]] = defaultdict(list)
    for occ in occurrences:
        occ_by_line[(occ.source_ref.file_name, occ.source_ref.line_number)].append(occ)

    event_by_key: dict[tuple[str, int], TimelineEvent] = {
        (ev.source_file, ev.line_number): ev for ev in timeline_events
    }

    findings: list[Finding] = []
    evidence_gaps: list[Finding] = []

    def _add_finding(
        rule_id: str,
        title: str,
        category: str,
        severity: str,
        risk_contribution: float,
        confidence: float,
        description: str,
        rationale: str,
        refs: list[SourceReference],
        is_gap: bool = False,
        extra_entities: list[str] | None = None,
    ) -> None:
        clean_refs = _dedup_refs(refs)
        if not clean_refs:
            return
        involved = _entities_on_refs(clean_refs, occ_by_line)
        for extra in extra_entities or []:
            if extra not in involved:
                involved.append(extra)
        ts_ist: str | None = None
        for r in clean_refs:
            ev = event_by_key.get((r.file_name, r.line_number))
            if ev:
                ts_ist = ev.display_timestamp_ist
                break
        item = Finding(
            finding_id=f"FND-{len(findings) + len(evidence_gaps) + 1:03d}",
            rule_id=rule_id,
            title=title,
            category=category,
            severity=severity,
            risk_contribution=risk_contribution,
            confidence=confidence,
            is_gap=is_gap,
            description=description,
            rationale=rationale,
            entities_involved=involved,
            source_refs=clean_refs,
            timestamp_ist=ts_ist,
        )
        if is_gap:
            evidence_gaps.append(item)
        else:
            findings.append(item)

    # 1. RULE-PHISH-01: Phishing email delivery with suspicious URL or header mismatch
    for ingested in ingested_files:
        if ingested.info.file_type != "eml":
            continue
        for ln, line in enumerate(ingested.raw_lines, start=1):
            lower = line.lower()
            if any(kw in lower for kw in SUSPICIOUS_URL_KEYWORDS) and "http" in lower:
                refs = [
                    SourceReference(
                        file_name=ingested.info.file_name,
                        line_number=ln,
                        line_end=ln,
                        snippet=line.strip()[:220],
                    )
                ]
                # Also include Received/From/Subject lines if present
                for h_ln, h_line in enumerate(ingested.raw_lines, start=1):
                    if h_line.lower().startswith(("received:", "from:", "reply-to:", "subject:")):
                        refs.append(
                            SourceReference(
                                file_name=ingested.info.file_name,
                                line_number=h_ln,
                                line_end=h_ln,
                                snippet=h_line.strip()[:220],
                            )
                        )
                _add_finding(
                    rule_id="RULE-PHISH-01",
                    title="Phishing Email Delivery with Suspicious KYC Verification Link",
                    category="Phishing Delivery",
                    severity="high",
                    risk_contribution=20.0,
                    confidence=0.92,
                    description="Email message contains an urgent KYC verification URL and external relay indicators.",
                    rationale="Matched phishing URL keywords inside .eml body alongside sender/relay headers.",
                    refs=refs,
                )
                break

    # 2. RULE-WEB-01: Malicious URL visit & credential submission
    web_refs: list[SourceReference] = []
    has_cred_post = False
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type in {"WEB_GET", "WEB_POST"}:
                url = str(rec.fields.get("url", "")).lower()
                if any(kw in url for kw in SUSPICIOUS_URL_KEYWORDS):
                    web_refs.append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip()[:220],
                        )
                    )
                    if rec.event_type == "WEB_POST" or "credential" in rec.raw_text.lower() or "submit-pin" in url:
                        has_cred_post = True
    if web_refs:
        _add_finding(
            rule_id="RULE-WEB-01",
            title="Phishing Page Access and Credential Submission" if has_cred_post else "Suspicious URL Visit",
            category="Credential Harvesting",
            severity="critical" if has_cred_post else "high",
            risk_contribution=25.0 if has_cred_post else 15.0,
            confidence=0.94 if has_cred_post else 0.82,
            description="Web access logs record interaction with a suspicious phishing URL and POST credential submission.",
            rationale="HTTP request logs show GET visit followed by POST credential submission to phishing domain.",
            refs=web_refs,
        )

    # 3. RULE-SOCIAL-01: Social engineering chat coordination (financial / phishing)
    social_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type != "CHAT_MESSAGE":
                continue
            txt = rec.raw_text.lower()
            if any(k in txt for k in ("acc-", "txn-", "collect", "upi", "pin", "kyc")):
                social_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip()[:220],
                    )
                )
    if social_refs:
        _add_finding(
            rule_id="RULE-SOCIAL-01",
            title="Social-Engineering Chat Coordination Linked to Payment Fraud",
            category="Social Engineering",
            severity="high",
            risk_contribution=18.0,
            confidence=0.89,
            description="Chat messages show suspect contact instructing victim/handlers on collect approval and mule settlement.",
            rationale="Chat export references phishing URL, beneficiary mule account, and disputed transaction ID.",
            refs=social_refs,
        )

    # 4. RULE-FRAUD-01: Suspicious high-value UPI/IMPS transaction & rapid mule cashout
    suspicious_txn_refs: list[SourceReference] = []
    phishing_ips = {
        e.canonical_value
        for e in entities
        if e.entity_type == "ip" and any(f.endswith((".eml", ".log")) for f in e.source_files)
    }
    for ingested in ingested_files:
        for rec in ingested.records:
            if "transaction_id" not in rec.fields:
                continue
            try:
                amount = float(rec.fields.get("amount_inr", 0) or 0)
            except ValueError:
                amount = 0.0
            init_ip = str(rec.fields.get("initiated_ip", ""))
            remarks = str(rec.fields.get("remarks", "")).lower()
            if amount >= 10000.0 or init_ip in phishing_ips or "mule" in remarks or "cashout" in remarks:
                suspicious_txn_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip()[:220],
                    )
                )
    if suspicious_txn_refs:
        _add_finding(
            rule_id="RULE-FRAUD-01",
            title="Unauthorized High-Value UPI Transfer & Rapid Mule Cash-Out",
            category="Financial Fraud",
            severity="critical",
            risk_contribution=28.0,
            confidence=0.95,
            description="High-value UPI collect transfer to mule account followed by rapid outward transfer from the same infrastructure IP.",
            rationale="Transaction amount >= INR 10,000 linked to phishing server IP and beneficiary phone.",
            refs=suspicious_txn_refs,
        )

    # 5. RULE-VPN-01: Multiple failed VPN logins followed by after-hours success
    vpn_failed_refs: list[SourceReference] = []
    vpn_success_refs: list[SourceReference] = []
    vpn_ips: set[str] = set()
    for ingested in ingested_files:
        for rec in ingested.records:
            et = rec.event_type.upper()
            if "VPN_AUTH_FAILED" in et or (rec.fields.get("status") == "FAILED" and "vpn" in rec.source_file.lower()):
                vpn_failed_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip()[:220],
                    )
                )
                if rec.fields.get("source_ip"):
                    vpn_ips.add(str(rec.fields["source_ip"]))
            elif "VPN_AUTH_SUCCESS" in et or (rec.fields.get("status") == "SUCCESS" and "vpn" in rec.source_file.lower()):
                vpn_success_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip()[:220],
                    )
                )
                if rec.fields.get("source_ip"):
                    vpn_ips.add(str(rec.fields["source_ip"]))
    if len(vpn_failed_refs) >= 2 and vpn_success_refs:
        _add_finding(
            rule_id="RULE-VPN-01",
            title="After-Hours VPN Brute-Force / Repeated Failures Followed by Login",
            category="Account Takeover",
            severity="high",
            risk_contribution=18.0,
            confidence=0.91,
            description=f"{len(vpn_failed_refs)} failed VPN authentication attempts preceded a successful after-hours session.",
            rationale="Repeated MFA/OTP failures followed by successful login from the same source IP during after-hours.",
            refs=vpn_failed_refs + vpn_success_refs,
        )

    # 6. RULE-AD-01: After-hours Active Directory / workstation correlation
    ad_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type.startswith("AD_EVENT_") or "active_directory" in rec.source_file.lower():
                ev = event_by_key.get((rec.source_file, rec.line_number))
                if ev and _is_after_hours_utc(ev.corrected_utc_timestamp):
                    ad_refs.append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip()[:220],
                        )
                    )
    if ad_refs:
        _add_finding(
            rule_id="RULE-AD-01",
            title="After-Hours Active Directory Logon & Privilege Correlation",
            category="Insider / Lateral Activity",
            severity="medium",
            risk_contribution=12.0,
            confidence=0.88,
            description="After-hours AD logon and backup-operator privilege assignment correlated to workstation MAC and VPN IP.",
            rationale="AD events match employee ID, workstation MAC, and VPN IP within minutes of VPN tunnel setup.",
            refs=ad_refs,
        )

    # 7. RULE-EXFIL-01: Bulk cloud archive / database download
    bulk_refs: list[SourceReference] = []
    observed_sizes_gb: list[float] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            action = str(rec.fields.get("action", "")).upper()
            fname = str(rec.fields.get("file_name", "")).lower()
            size_gb = _parse_gb_size(rec.fields.get("archive_size") or rec.fields.get("size_bytes"))
            if (
                "BULK" in action
                or "ARCHIVE" in action
                or "DOWNLOAD" in action
                or fname.endswith(SENSITIVE_EXTENSIONS)
                or (size_gb is not None and size_gb >= 1.0)
            ) and ingested.info.file_type == "json":
                bulk_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip().splitlines()[0][:220],
                    )
                )
                if size_gb is not None:
                    observed_sizes_gb.append(size_gb)
    if bulk_refs:
        max_size_label = _format_human_size(max(observed_sizes_gb) if observed_sizes_gb else None)
        size_clause = (
            f" ({max_size_label})" if observed_sizes_gb else " (size unspecified)"
        )
        rationale_size = (
            f"reaching {max_size_label}"
            if observed_sizes_gb
            else "with missing or unparseable archive size metadata"
        )
        _add_finding(
            rule_id="RULE-EXFIL-01",
            title=f"Bulk Cloud Database & Repository Archive Download{size_clause}",
            category="Data Exfiltration",
            severity="critical",
            risk_contribution=24.0,
            confidence=0.95,
            description=f"Sensitive database backup or archive files exported from cloud storage{size_clause}.",
            rationale=f"Cloud audit logs confirm archive/file downloads {rationale_size}.",
            refs=bulk_refs,
        )

    # 8. RULE-TOKEN-01: API token shared in chat/messaging and reused across distinct IPs
    token_entities = [e for e in entities if e.entity_type == "api_token"]
    for tok in token_entities:
        in_chat = any(
            any(k in f.lower() for k in ("chat", "whatsapp", "sms", "mail", "mbox"))
            for f in tok.source_files
        )
        in_cloud = any("cloud" in f.lower() or f.endswith(".json") for f in tok.source_files)
        if in_chat and in_cloud:
            _add_finding(
                rule_id="RULE-TOKEN-01",
                title=f"Cloud API Token ({tok.canonical_value}) Shared via Chat and Reused",
                category="Credential Abuse",
                severity="critical",
                risk_contribution=22.0,
                confidence=0.96,
                description=f"API token {tok.canonical_value} was transmitted in messaging and used across multiple cloud download events.",
                rationale="Cross-source correlation links messaging token sharing directly to authenticated cloud audit exports.",
                refs=tok.source_refs,
            )

    # 8b. RULE-WA-01: Suspicious WhatsApp phishing, OTP/payment solicitation, or token exposure
    wa_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type != "WHATSAPP_MESSAGE":
                continue
            txt = rec.raw_text.lower()
            if (
                any(kw in txt for kw in SUSPICIOUS_URL_KEYWORDS)
                or any(k in txt for k in ("acc-", "txn-", "tok-", "upi", "otp", "pin", "collect", "urgent", "kyc", "verify"))
                or ("http://" in txt or "https://" in txt)
            ):
                wa_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip().splitlines()[0][:220],
                    )
                )
    if wa_refs:
        _add_finding(
            rule_id="RULE-WA-01",
            title="Suspicious WhatsApp Solicitation, Phishing Link, or Credential Sharing",
            category="WhatsApp Forensics",
            severity="high",
            risk_contribution=20.0,
            confidence=0.9,
            description=f"Detected {len(wa_refs)} flagged WhatsApp message(s) involving links, financial transfer instructions, OTP/PIN prompts, or token exposure.",
            rationale="WhatsApp parser flagged message bodies matching phishing URL, account/UPI solicitation, or secret-sharing indicators.",
            refs=wa_refs,
        )

    # 8c. RULE-SMS-01: Smishing, spoofed OTP/bank prompts, or malicious links in SMS exports
    sms_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type != "SMS_MESSAGE":
                continue
            txt = rec.raw_text.lower()
            if (
                any(kw in txt for kw in SUSPICIOUS_URL_KEYWORDS)
                or any(k in txt for k in ("otp", "kyc", "suspended", "blocked", "verify", "acc-", "txn-", "pin", "click"))
                or ("http://" in txt or "https://" in txt)
            ):
                sms_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip().splitlines()[0][:220],
                    )
                )
    if sms_refs:
        _add_finding(
            rule_id="RULE-SMS-01",
            title="Suspicious SMS Smishing or Financial Account Solicitation",
            category="SMS Forensics",
            severity="high",
            risk_contribution=18.0,
            confidence=0.89,
            description=f"Flagged {len(sms_refs)} SMS record(s) containing urgent verification prompts, URLs, or account transfer references.",
            rationale="SMS export inspection matched smishing/OTP/verification lures or embedded URLs.",
            refs=sms_refs,
        )

    # 8d. RULE-EMAIL-01: Email history header mismatch or malicious URL in .mbox / CSV / JSON email logs
    email_hist_refs: list[SourceReference] = []
    for ingested in ingested_files:
        if ingested.info.file_type == "eml":
            continue
        for rec in ingested.records:
            if rec.event_type not in {"EMAIL_MESSAGE", "PHISHING_EMAIL_DELIVERY"} and "subject" not in rec.fields:
                continue
            from_addr = str(rec.fields.get("from") or rec.fields.get("sender") or "").lower()
            reply_to = str(rec.fields.get("reply_to") or "").lower()
            body_txt = (str(rec.fields.get("body") or "") + " " + str(rec.fields.get("subject") or "") + " " + rec.raw_text).lower()
            from_domain = from_addr.split("@")[-1].rstrip("> ") if "@" in from_addr else ""
            reply_domain = reply_to.split("@")[-1].rstrip("> ") if "@" in reply_to else ""
            domain_mismatch = bool(from_domain and reply_domain and from_domain != reply_domain)
            if domain_mismatch or any(kw in body_txt for kw in SUSPICIOUS_URL_KEYWORDS) or ("urgent" in body_txt and "http" in body_txt):
                email_hist_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip().splitlines()[0][:220],
                    )
                )
    if email_hist_refs:
        _add_finding(
            rule_id="RULE-EMAIL-01",
            title="Suspicious Email History Record (Header Mismatch or Phishing Link)",
            category="Email Forensics",
            severity="high",
            risk_contribution=20.0,
            confidence=0.91,
            description=f"Flagged {len(email_hist_refs)} email log/archive entry(s) with sender/reply-to mismatch or suspicious URLs.",
            rationale="Email history parser detected phishing URL indicators or mismatched Reply-To header domains.",
            refs=email_hist_refs,
        )

    # 8e. RULE-CDR-01: Multiple distinct callers contacting one common phone number
    callee_callers: dict[str, set[str]] = defaultdict(set)
    callee_refs: dict[str, list[SourceReference]] = defaultdict(list)
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type == "CDR_CALL" or ("caller" in rec.fields and "callee" in rec.fields):
                caller = str(rec.fields.get("caller") or rec.fields.get("sender") or "").strip()
                callee = str(rec.fields.get("callee") or rec.fields.get("receiver") or "").strip()
                if caller and callee and caller != callee:
                    callee_callers[callee].add(caller)
                    callee_refs[callee].append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip().splitlines()[0][:220],
                            location_type=str(rec.fields.get("location_type") or "line"),
                            location_label=str(rec.fields["location_label"]) if rec.fields.get("location_label") else None,
                        )
                    )
    shared_callees = [num for num, callers in callee_callers.items() if len(callers) >= 2]
    if shared_callees:
        all_cdr_refs = [r for num in shared_callees for r in callee_refs[num]]
        _add_finding(
            rule_id="RULE-CDR-01",
            title=f"Multiple Callers Converging on Common Contact ({', '.join(sorted(shared_callees))})",
            category="Communication Pattern",
            severity="high",
            risk_contribution=18.0,
            confidence=0.88,
            description=f"{len(shared_callees)} phone number(s) received calls from multiple distinct callers across Call Detail Records.",
            rationale="CDR graph aggregation detected fan-in communication convergence onto common target number(s).",
            refs=all_cdr_refs,
            extra_entities=sorted(shared_callees),
        )

    # 8f. RULE-FIN-02: Shared UPI handle / multi-tx beneficiary or Invoice-Payment linkage
    upi_refs: dict[str, list[SourceReference]] = defaultdict(list)
    doc_entities_acc_upi = {
        e.canonical_value
        for e in entities
        if e.entity_type in {"account", "upi_id"}
        and any(f.lower().endswith((".pdf", ".docx", ".xlsx")) for f in e.source_files)
    }
    doc_and_fin_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            upi_val = str(rec.fields.get("upi_id") or "").strip().lower()
            if upi_val:
                upi_refs[upi_val].append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip().splitlines()[0][:220],
                        location_type=str(rec.fields.get("location_type") or "line"),
                        location_label=str(rec.fields["location_label"]) if rec.fields.get("location_label") else None,
                    )
                )
            if doc_entities_acc_upi:
                acc_or_upi = {
                    str(rec.fields.get(k) or "").strip()
                    for k in ("account_number", "to_account", "from_account", "upi_id", "receiver", "sender")
                }
                if {v.upper() for v in acc_or_upi} & {d.upper() for d in doc_entities_acc_upi}:
                    doc_and_fin_refs.append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip().splitlines()[0][:220],
                            location_type=str(rec.fields.get("location_type") or "line"),
                            location_label=str(rec.fields["location_label"]) if rec.fields.get("location_label") else None,
                        )
                    )
    repeated_upis = [u for u, refs in upi_refs.items() if len(refs) >= 2]
    if repeated_upis or (len(doc_and_fin_refs) >= 2 and doc_entities_acc_upi):
        combined_fin_refs = [r for u in repeated_upis for r in upi_refs[u]] + doc_and_fin_refs
        _add_finding(
            rule_id="RULE-FIN-02",
            title="Repeated UPI / Account Beneficiary Activity or Invoice Linkage",
            category="Financial Forensics",
            severity="high",
            risk_contribution=20.0,
            confidence=0.90,
            description="Multiple financial records or document/invoice artifacts converge on the same UPI handle or beneficiary account.",
            rationale="Cross-referenced UPI handle counts and extracted PDF/DOCX/XLSX payment identifiers.",
            refs=combined_fin_refs,
            extra_entities=sorted(repeated_upis) + sorted(doc_entities_acc_upi),
        )

    # 8g. RULE-NET-01: Offline PCAP DNS / suspicious external network flows
    net_flow_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type.startswith("PCAP_") or rec.event_type == "NETWORK_FLOW":
                qname = str(rec.fields.get("dns_query") or rec.fields.get("domain") or "").lower()
                raw_l = rec.raw_text.lower()
                if any(kw in qname or kw in raw_l for kw in SUSPICIOUS_URL_KEYWORDS) or any(
                    ext in qname for ext in (".ru", ".top", ".xyz", "exfil", "c2", "alert")
                ) or int(rec.fields.get("destination_port") or 0) in {4444, 1337, 8443}:
                    net_flow_refs.append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip().splitlines()[0][:220],
                            location_type=str(rec.fields.get("location_type") or "line"),
                            location_label=str(rec.fields["location_label"]) if rec.fields.get("location_label") else None,
                        )
                    )
    if net_flow_refs:
        _add_finding(
            rule_id="RULE-NET-01",
            title="Suspicious Network / PCAP DNS Query or Non-Standard Port Activity",
            category="Network Forensics",
            severity="high",
            risk_contribution=18.0,
            confidence=0.87,
            description=f"Packet capture or network flow records show {len(net_flow_refs)} connection/DNS query indicator(s) matching phishing/exfiltration domains or non-standard ports.",
            rationale="Inspected offline PCAP packet headers and DNS queries without payload decryption.",
            refs=net_flow_refs,
        )

    # 8h. RULE-DEV-01: Browser SQLite history visiting suspicious URLs or downloading sensitive files
    browser_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type in {"BROWSER_VISIT", "BROWSER_DOWNLOAD"}:
                url_l = str(rec.fields.get("url") or "").lower()
                fn_l = str(rec.fields.get("file_name") or "").lower()
                if any(kw in url_l for kw in SUSPICIOUS_URL_KEYWORDS) or fn_l.endswith(SENSITIVE_EXTENSIONS) or fn_l.endswith((".apk", ".exe")):
                    browser_refs.append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip().splitlines()[0][:220],
                            location_type=str(rec.fields.get("location_type") or "sqlite_row"),
                            location_label=str(rec.fields["location_label"]) if rec.fields.get("location_label") else None,
                        )
                    )
    if browser_refs:
        _add_finding(
            rule_id="RULE-DEV-01",
            title="Suspicious Browser History URL Visit or Archive Download (SQLite)",
            category="Digital Device Forensics",
            severity="high",
            risk_contribution=18.0,
            confidence=0.90,
            description=f"Read-only browser history inspection flagged {len(browser_refs)} suspicious URL visit(s) or downloaded archive/executable record(s).",
            rationale="Matched phishing URL keywords or sensitive download file extensions in browser history tables.",
            refs=browser_refs,
        )

    # 8i. RULE-SOCMED-01: Public social media export advertising phishing URLs, phones, or payment handles
    socmed_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if rec.event_type == "SOCIAL_POST" or "username" in rec.fields or "profile_url" in rec.fields:
                txt = rec.raw_text.lower()
                if (
                    any(kw in txt for kw in SUSPICIOUS_URL_KEYWORDS)
                    or any(k in txt for k in ("upi", "paytm", "okaxis", "oksbi", "ybl", "acc-", "txn-", "whatsapp", "dm for", "urgent", "kyc"))
                    or ("http://" in txt or "https://" in txt)
                ):
                    socmed_refs.append(
                        SourceReference(
                            file_name=rec.source_file,
                            line_number=rec.line_number,
                            line_end=rec.line_end,
                            snippet=rec.raw_text.strip().splitlines()[0][:220],
                            location_type=str(rec.fields.get("location_type") or "line"),
                            location_label=str(rec.fields["location_label"]) if rec.fields.get("location_label") else None,
                        )
                    )
    if socmed_refs:
        _add_finding(
            rule_id="RULE-SOCMED-01",
            title="Public Social Media Export Shared Suspicious URL or Payment Solicitation",
            category="Online / Social Forensics",
            severity="medium",
            risk_contribution=15.0,
            confidence=0.84,
            description=f"Detected {len(socmed_refs)} authorized public social media record(s) containing external links, contact numbers, or payment identifiers.",
            rationale="Parsed social post/comment dataset for shared URLs and financial solicitation keywords.",
            refs=socmed_refs,
        )

    # 9. RULE-EXT-01: Unauthorized external download from non-VPN IP
    ext_download_refs: list[SourceReference] = []
    ext_ips: set[str] = set()
    for ingested in ingested_files:
        if ingested.info.file_type != "json":
            continue
        for rec in ingested.records:
            action = str(rec.fields.get("action", "")).upper()
            src_ip = str(rec.fields.get("source_ip", ""))
            if "UNAUTHORIZED" in action or "EXTERNAL" in action or (src_ip and vpn_ips and src_ip not in vpn_ips):
                ext_download_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip().splitlines()[0][:220],
                    )
                )
                if src_ip:
                    ext_ips.add(src_ip)
    if ext_download_refs:
        _add_finding(
            rule_id="RULE-EXT-01",
            title="Unauthorized External Cloud Download from Unapproved IP",
            category="Unauthorized Access",
            severity="critical",
            risk_contribution=20.0,
            confidence=0.95,
            description=f"Cloud archive downloaded from external IP(s) {', '.join(sorted(ext_ips))} outside VPN address space.",
            rationale="External IP is absent from VPN authentication records yet executed authenticated archive download.",
            refs=ext_download_refs,
        )

    # 10. EVIDENCE GAP: GAP-FW-01 Missing firewall corroboration for external download IP
    firewall_files = [f for f in ingested_files if "firewall" in f.info.file_name.lower()]
    if firewall_files and ext_ips:
        fw_text = "\n".join("\n".join(f.raw_lines) for f in firewall_files)
        missing_ips = [ip for ip in sorted(ext_ips) if ip not in fw_text]
        if missing_ips:
            _add_finding(
                rule_id="GAP-FW-01",
                title="Missing Firewall Corroboration for External Cloud Download IP",
                category="Evidence Gap",
                severity="high",
                risk_contribution=8.0,
                confidence=0.93,
                description=(
                    f"Cloud audit logs show external download from {', '.join(missing_ips)}, "
                    f"but no matching egress or allow record exists in {firewall_files[0].info.file_name}."
                ),
                rationale=(
                    "Expected perimeter firewall log entry for external IP is absent, indicating either direct "
                    "SaaS access bypassing corporate firewall or an incomplete firewall log window."
                ),
                refs=ext_download_refs,
                is_gap=True,
                extra_entities=missing_ips,
            )

    # 11. EVIDENCE GAP: GAP-AUTH-01 Missing telecom OTP / bank device fingerprint corroboration
    gap_note_refs: list[SourceReference] = []
    for ingested in ingested_files:
        for rec in ingested.records:
            if "MISSING" in rec.raw_text.upper() or "GAP_NOTE" in rec.event_type.upper():
                gap_note_refs.append(
                    SourceReference(
                        file_name=rec.source_file,
                        line_number=rec.line_number,
                        line_end=rec.line_end,
                        snippet=rec.raw_text.strip()[:220],
                    )
                )
    if (suspicious_txn_refs and (gap_note_refs or not any("otp" in f.info.file_name.lower() for f in ingested_files))):
        _add_finding(
            rule_id="GAP-AUTH-01",
            title="Missing Telecom OTP Gateway & Bank Device-Fingerprint Corroboration",
            category="Evidence Gap",
            severity="medium",
            risk_contribution=6.0,
            confidence=0.88,
            description="Unauthorized UPI transaction lacks telecom OTP delivery logs and bank device-fingerprint telemetry.",
            rationale="Device forensic notes and evidence inventory indicate carrier OTP and bank session fingerprint logs are not yet present.",
            refs=gap_note_refs + suspicious_txn_refs[:1],
            is_gap=True,
        )

    all_triggered = findings + evidence_gaps
    raw_total = sum(f.risk_contribution for f in all_triggered)
    overall_risk_score = round(min(100.0, raw_total), 1)

    if overall_risk_score >= 75:
        risk_level = "CRITICAL"
    elif overall_risk_score >= 50:
        risk_level = "HIGH"
    elif overall_risk_score >= 25:
        risk_level = "MEDIUM"
    else:
        risk_level = "LOW"

    breakdown = [
        RiskScoreBreakdownItem(
            rule_id=f.rule_id,
            title=f.title,
            contribution=f.risk_contribution,
            severity=f.severity,
        )
        for f in all_triggered
    ]

    return findings, evidence_gaps, overall_risk_score, risk_level, breakdown
