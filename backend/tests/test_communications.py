"""Tests for WhatsApp, SMS, and multi-email (.mbox/.xml/.txt/.csv) ingestion, flagging presets, and reporting."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.services.pipeline import generate_case_report, get_case_communications, run_investigation_on_directory
from tests.test_evaluation import _extract_pdf_text

client = TestClient(app)


def test_whatsapp_sms_and_mbox_full_pipeline(tmp_path: Path) -> None:
    wa_file = tmp_path / "whatsapp_chat_export.txt"
    wa_file.write_text(
        "09/12/2026, 20:00 - Messages and calls are end-to-end encrypted.\n"
        "09/12/2026, 20:05 - +91-98XXXXXX10: Please complete KYC at https://payshield-alerts.example/kyc?ref=S-01 and send to ACC-9981\n"
        "[09/12/2026, 20:10:30] Victim: Should I approve UPI collect TXN-20261209-77 now?\n",
        encoding="utf-8",
    )

    sms_xml = tmp_path / "sms_backup.xml"
    sms_xml.write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<smses count="2">\n'
        '  <sms address="+91-98XXXXXX10" date="1796846700000" type="1" body="URGENT OTP verify at https://payshield-alerts.example/submit-pin" contact_name="UnknownCaller" />\n'
        '  <sms address="BANKALERT" date="1796847000000" type="1" body="TXN-20261209-77 debited to ACC-9981" />\n'
        "</smses>\n",
        encoding="utf-8",
    )

    mbox_file = tmp_path / "email_history.mbox"
    mbox_file.write_text(
        "From alerts@fakebank.example Wed Dec 09 19:50:00 2026\n"
        "From: alerts@fakebank.example\n"
        "To: victim@workplace.example\n"
        "Reply-To: collector@external-mule.example\n"
        "Date: Wed, 09 Dec 2026 19:50:00 +0000\n"
        "Subject: Urgent KYC Account Verification\n"
        "\n"
        "Click https://payshield-alerts.example/kyc immediately to prevent freeze.\n"
        "\n"
        "From colleague@workplace.example Wed Dec 09 20:20:00 2026\n"
        "From: colleague@workplace.example\n"
        "To: victim@workplace.example\n"
        "Date: Wed, 09 Dec 2026 20:20:00 +0000\n"
        "Subject: Weekly sync notes\n"
        "\n"
        "Sharing agenda for tomorrow morning.\n",
        encoding="utf-8",
    )

    case = run_investigation_on_directory(
        case_id="case-comms-multi",
        evidence_dir=tmp_path,
        title="Multi-Channel Communication Triage",
    )

    # All 3 files parsed cleanly
    by_name = {f.file_name: f for f in case.overview.evidence_files}
    assert by_name["whatsapp_chat_export.txt"].parse_status == "ok"
    assert by_name["whatsapp_chat_export.txt"].evidence_category == "whatsapp"
    assert by_name["sms_backup.xml"].parse_status == "ok"
    assert by_name["sms_backup.xml"].evidence_category == "sms"
    assert by_name["email_history.mbox"].parse_status == "ok"
    assert by_name["email_history.mbox"].evidence_category == "email"

    # Detection rules for WhatsApp, SMS, and Email History triggered
    rule_ids = {f.rule_id for f in case.findings.findings}
    assert {"RULE-WA-01", "RULE-SMS-01", "RULE-EMAIL-01"}.issubset(rule_ids)

    # Timeline preset flags and categories populated
    wa_events = [e for e in case.timeline.events if e.evidence_category == "whatsapp"]
    sms_events = [e for e in case.timeline.events if e.evidence_category == "sms"]
    email_events = [e for e in case.timeline.events if e.evidence_category == "email"]
    assert len(wa_events) >= 2
    assert len(sms_events) == 2
    assert len(email_events) == 2
    assert any("whatsapp-flagged" in e.preset_flags for e in wa_events)
    assert any("sms-flagged" in e.preset_flags for e in sms_events)
    assert any("email-flagged" in e.preset_flags for e in email_events)

    # Communications view + API
    comms = get_case_communications("case-comms-multi")
    assert comms.channel_counts["whatsapp"] >= 2
    assert comms.channel_counts["sms"] == 2
    assert comms.channel_counts["email"] == 2
    assert comms.flagged_count >= 3

    # PDF includes Communication Artifacts section
    pdf_path, _ = generate_case_report("case-comms-multi")
    pdf_text, _ = _extract_pdf_text(pdf_path)
    assert "Communication Artifacts" in pdf_text
    assert "WHATSAPP" in pdf_text
    assert "SMS" in pdf_text
    assert "EMAIL" in pdf_text


def test_upload_and_communications_endpoint() -> None:
    wa_bytes = (
        b"09/12/2026, 21:00 - +91-98XXXXXX10: Share TOK-9981-EXFIL now\n"
        b"09/12/2026, 21:05 - EMP-9001: Uploaded archive to https://drop.example/upload\n"
    )
    resp = client.post(
        "/api/evidence/upload",
        files=[("files", ("whatsapp_export.txt", wa_bytes, "text/plain"))],
        data={"title": "Uploaded WhatsApp Case"},
    )
    assert resp.status_code == 200
    case_id = resp.json()["case_id"]

    comm_resp = client.get(f"/api/cases/{case_id}/communications")
    assert comm_resp.status_code == 200
    payload = comm_resp.json()
    assert payload["channel_counts"]["whatsapp"] == 2
    assert payload["flagged_count"] >= 1
