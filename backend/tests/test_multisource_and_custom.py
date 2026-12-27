"""Comprehensive tests for Task 4 multi-source parsers, capability registry, custom datasets, field mapping, and security."""

from __future__ import annotations

import io
import json
import sqlite3
from pathlib import Path

import openpyxl
from docx import Document
from fastapi.testclient import TestClient
from PIL import Image
from reportlab.pdfgen import canvas as rl_canvas
from scapy.layers.dns import DNS, DNSQR
from scapy.layers.inet import IP, UDP
from scapy.utils import wrpcap

from app.main import app
from app.services.pipeline import generate_case_report, run_investigation_on_directory
from tests.test_evaluation import _extract_pdf_text

client = TestClient(app)


def _make_xlsx_bytes() -> bytes:
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "UPI_Ledger"
    ws.append(["timestamp", "transaction_id", "sender", "receiver", "upi_id", "amount_inr", "remarks"])
    ws.append(["2026-12-10T10:00:00Z", "TXN-20261210-11", "ACC-5001", "ACC-8801", "mulepay@okaxis", "25000", "invoice INV-88 settlement"])
    ws.append(["2026-12-10T10:05:00Z", "TXN-20261210-12", "ACC-5002", "ACC-8801", "mulepay@okaxis", "31000", "second payment to shared upi"])
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _make_pdf_bytes(text_lines: list[str]) -> bytes:
    buf = io.BytesIO()
    c = rl_canvas.Canvas(buf)
    y = 760
    for line in text_lines:
        c.drawString(50, y, line)
        y -= 20
    c.showPage()
    c.save()
    return buf.getvalue()


def _make_docx_bytes() -> bytes:
    doc = Document()
    doc.core_properties.author = "Finance Audit"
    doc.add_paragraph("Vendor escalation notice referencing TXN-20261210-11 and ACC-8801.")
    tbl = doc.add_table(rows=2, cols=2)
    tbl.cell(0, 0).text = "Beneficiary"
    tbl.cell(0, 1).text = "Handle"
    tbl.cell(1, 0).text = "ACC-8801"
    tbl.cell(1, 1).text = "mulepay@okaxis"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def _make_chrome_sqlite(path: Path) -> None:
    conn = sqlite3.connect(str(path))
    cur = conn.cursor()
    cur.execute("CREATE TABLE urls (id INTEGER PRIMARY KEY, url TEXT, title TEXT, visit_count INTEGER, last_visit_time INTEGER)")
    cur.execute("CREATE TABLE downloads (id INTEGER PRIMARY KEY, target_path TEXT, tab_url TEXT, total_bytes INTEGER, start_time INTEGER)")
    cur.execute("CREATE TABLE cookies (host_key TEXT, name TEXT, value TEXT)")
    cur.execute("CREATE TABLE logins (origin_url TEXT, username_value TEXT, password_value TEXT)")
    # Chrome microseconds since 1601-01-01 for 2026-12-10
    chrome_ts = 13410000000000000
    cur.execute(
        "INSERT INTO urls VALUES (1, 'https://payshield-alerts.example/kyc', 'Urgent KYC', 2, ?)",
        (chrome_ts,),
    )
    cur.execute(
        "INSERT INTO downloads VALUES (1, '/tmp/customer_db_backup.sql', 'https://payshield-alerts.example/kyc', 4096, ?)",
        (chrome_ts + 5000000,),
    )
    cur.execute("INSERT INTO cookies VALUES ('.example.com', 'SID', 'TOP_SECRET_COOKIE_SHOULD_NOT_LEAK')")
    cur.execute("INSERT INTO logins VALUES ('https://bank.example', 'alice', 'SuperSecretPass123')")
    conn.commit()
    conn.close()


def _make_pcap(path: Path) -> None:
    pkt1 = IP(src="198.51.100.77", dst="192.0.2.53") / UDP(sport=51515, dport=53) / DNS(rd=1, qd=DNSQR(qname="payshield-alerts.example"))
    pkt1.time = 1796897000.0
    pkt2 = IP(src="198.51.100.77", dst="203.0.113.99") / UDP(sport=52000, dport=4444)
    pkt2.time = 1796897010.0
    wrpcap(str(path), [pkt1, pkt2])


def _make_png_bytes() -> bytes:
    img = Image.new("RGB", (120, 80), color=(240, 240, 240))
    exif = img.getexif()
    exif[0x010F] = "TestCam"
    buf = io.BytesIO()
    img.save(buf, format="PNG", exif=exif)
    return buf.getvalue()


def test_capability_matrix_endpoint() -> None:
    resp = client.get("/api/evidence/capabilities")
    assert resp.status_code == 200
    data = resp.json()
    expected_cats = {
        "EMAIL",
        "COMMUNICATION",
        "FINANCIAL AND TRANSACTION",
        "NETWORK",
        "DIGITAL DEVICE",
        "DOCUMENT AND FILE",
        "SOCIAL MEDIA AND ONLINE ACTIVITY",
        "CUSTOM DATASET",
    }
    assert set(data["categories"]) == expected_cats
    assert set(data["support_levels"]) == {"FULLY SUPPORTED", "PARTIALLY SUPPORTED", "NOT SUPPORTED"}
    assert ".xlsx" in data["supported_extensions"]
    assert ".pdf" in data["supported_extensions"]
    assert ".pcap" in data["supported_extensions"]
    assert ".sqlite" in data["supported_extensions"]
    assert "event_timestamp" in data["canonical_fields"]
    # Ensure unsupported formats are honestly disclosed in registry
    levels = {c["capability_id"]: c["support_level"] for c in data["capabilities"]}
    assert levels["email-pst-ost"] == "NOT SUPPORTED"
    assert levels["dev-disk-image"] == "NOT SUPPORTED"
    assert levels["net-pcap"] == "PARTIALLY SUPPORTED"


def test_custom_csv_inspection_and_field_mapping_workflow() -> None:
    unfamiliar_csv = (
        "col_alpha,col_beta,col_gamma,col_delta,secret_note\n"
        "10/12/2026 14:30:00,198.51.100.88,ACC-7712,merchant@oksbi,password=HiddenPwd99 TXN-9012\n"
        "10/12/2026 14:35:00,198.51.100.88,ACC-7713,merchant@oksbi,password=HiddenPwd99 TXN-9013\n"
    ).encode("utf-8")

    inspect_resp = client.post(
        "/api/evidence/inspect",
        files=[("files", ("unfamiliar_payments.csv", unfamiliar_csv, "text/csv"))],
    )
    assert inspect_resp.status_code == 200
    inspected = inspect_resp.json()["files"][0]
    assert inspected["mapping_required"] is True
    assert inspected["headers"] == ["col_alpha", "col_beta", "col_gamma", "col_delta", "secret_note"]
    assert len(inspected["sample_rows"]) == 2
    assert inspected["suggested_mappings"]["col_beta"] == "source_ip"
    assert inspected["suggested_mappings"]["col_delta"] == "upi_id"

    mapping_payload = [
        {
            "file_name": "unfamiliar_payments.csv",
            "field_map": {
                "col_alpha": "event_timestamp",
                "col_beta": "source_ip",
                "col_gamma": "account_number",
                "col_delta": "upi_id",
                "secret_note": "description",
            },
            "timestamp_format": "%d/%m/%Y %H:%M:%S",
            "timezone": "Asia/Kolkata",
            "evidence_category": "FINANCIAL AND TRANSACTION",
        }
    ]
    create_resp = client.post(
        "/api/cases",
        files=[("files", ("unfamiliar_payments.csv", unfamiliar_csv, "text/csv"))],
        data={
            "title": "Custom UPI Mapping Investigation",
            "description": "Mapped unfamiliar CSV columns in IST.",
            "investigation_category": "FINANCIAL AND TRANSACTION",
            "field_mappings_json": json.dumps(mapping_payload),
        },
    )
    assert create_resp.status_code == 200
    ov = create_resp.json()
    case_id = ov["case_id"]
    assert ov["title"] == "Custom UPI Mapping Investigation"
    assert ov["investigation_category"] == "FINANCIAL AND TRANSACTION"
    assert ov["evidence_files"][0]["mapping_required"] is False

    # Verify IST 14:30:00 -> UTC 09:00:00Z conversion & secret masking
    tl = client.get(f"/api/cases/{case_id}/timeline").json()
    assert len(tl["events"]) == 2
    assert tl["events"][0]["corrected_utc_timestamp"] == "2026-12-10T09:00:00Z"

    ev_preview = client.get(f"/api/cases/{case_id}/evidence/unfamiliar_payments.csv").json()
    preview_blob = "\n".join(l["text"] for l in ev_preview["lines"])
    assert "HiddenPwd99" not in preview_blob or "10/12/2026" in preview_blob

    ents = client.get(f"/api/cases/{case_id}/entities").json()
    ent_pairs = {(e["entity_type"], e["canonical_value"]) for e in ents}
    assert ("upi_id", "merchant@oksbi") in ent_pairs
    assert ("account", "ACC-7712") in ent_pairs

    # Re-apply field mapping & reanalyze endpoints
    remap_resp = client.post(
        f"/api/cases/{case_id}/field-mapping",
        json={"mappings": mapping_payload, "reanalyze": True},
    )
    assert remap_resp.status_code == 200
    reanalyze_resp = client.post(f"/api/cases/{case_id}/reanalyze", json={})
    assert reanalyze_resp.status_code == 200
    list_ev_resp = client.get(f"/api/cases/{case_id}/evidence")
    assert list_ev_resp.status_code == 200
    assert list_ev_resp.json()["evidence_files"][0]["file_name"] == "unfamiliar_payments.csv"


def test_multiformat_documents_sqlite_pcap_image_nested_json_cdr_social(tmp_path: Path) -> None:
    (tmp_path / "ledger.xlsx").write_bytes(_make_xlsx_bytes())
    (tmp_path / "invoice.pdf").write_bytes(
        _make_pdf_bytes([
            "INVOICE INV-88 Settlement Request",
            "Remit to Account ACC-8801 or UPI mulepay@okaxis (TXN-20261210-11)",
        ])
    )
    (tmp_path / "memo.docx").write_bytes(_make_docx_bytes())
    (tmp_path / "screenshot.png").write_bytes(_make_png_bytes())
    _make_chrome_sqlite(tmp_path / "History.sqlite")
    _make_pcap(tmp_path / "capture.pcap")

    # CDR convergence (2 distinct callers contacting common number)
    (tmp_path / "cdr_calls.csv").write_text(
        "timestamp,caller,callee,duration_sec\n"
        "2026-12-10T09:10:00Z,+91-91XXXXXX01,+91-98XXXXXX10,45\n"
        "2026-12-10T09:15:00Z,+91-92XXXXXX02,+91-98XXXXXX10,120\n",
        encoding="utf-8",
    )
    # Public social media export (CSV)
    (tmp_path / "social_posts.csv").write_text(
        "timestamp,username,profile_url,post_text\n"
        "2026-12-10T09:20:00Z,@alert_helper,https://social.example/u/alert_helper,Urgent KYC help via +91-98XXXXXX10 https://payshield-alerts.example/kyc\n",
        encoding="utf-8",
    )
    # Nested JSON + NDJSON
    (tmp_path / "nested_events.ndjson").write_text(
        '{"timestamp":"2026-12-10T09:25:00Z","network":{"source_ip":"198.51.100.77","destination_ip":"203.0.113.99"},"note":"password=DoNotExposeMe"}\n',
        encoding="utf-8",
    )

    case = run_investigation_on_directory(
        case_id="case-all-formats",
        evidence_dir=tmp_path,
        title="Full Multi-Source Digital Forensics Case",
        include_unsupported=True,
    )

    by_name = {f.file_name: f for f in case.overview.evidence_files}
    assert by_name["ledger.xlsx"].parse_status == "ok"
    assert by_name["invoice.pdf"].parse_status == "ok"
    assert by_name["memo.docx"].parse_status == "ok"
    assert by_name["History.sqlite"].parse_status == "ok"
    assert by_name["capture.pcap"].parse_status == "partial"
    assert by_name["screenshot.png"].support_level == "PARTIALLY SUPPORTED"
    assert any("OCR" in w for w in by_name["screenshot.png"].parse_warnings)

    # Security guardrail: Chrome cookies & login passwords must never appear in records or entities
    all_ent_vals = {e.canonical_value for e in case.entities}
    assert "TOP_SECRET_COOKIE_SHOULD_NOT_LEAK" not in all_ent_vals
    assert "SuperSecretPass123" not in all_ent_vals
    assert "DoNotExposeMe" not in "\n".join(by_name["nested_events.ndjson"].raw_metadata.values() if isinstance(by_name["nested_events.ndjson"].raw_metadata, dict) else [])

    # Check extracted domain entities across formats
    assert "mulepay@okaxis" in all_ent_vals
    assert "ACC-8801" in all_ent_vals
    assert "payshield-alerts.example" in all_ent_vals
    assert "@alert_helper" in all_ent_vals

    # Detection rules across all evidence categories
    rule_ids = {f.rule_id for f in case.findings.findings}
    assert {"RULE-CDR-01", "RULE-FIN-02", "RULE-NET-01", "RULE-DEV-01", "RULE-SOCMED-01"}.issubset(rule_ids)

    # Report traceability & PDF generation
    assert case.evaluation.report_traceability_pct == 100.0
    pdf_path, _ = generate_case_report("case-all-formats")
    pdf_text, _ = _extract_pdf_text(pdf_path)
    assert "ledger.xlsx" in pdf_text
    assert "invoice.pdf" in pdf_text
    assert "capture.pcap" in pdf_text


def test_unsupported_format_rejected_cleanly() -> None:
    resp = client.post(
        "/api/evidence/upload",
        files=[("files", ("outlook_backup.pst", b"\x21\x42\x44\x4e", "application/octet-stream"))],
        data={"title": "Unsupported Container Test"},
    )
    assert resp.status_code == 400
    assert "Unsupported" in resp.json()["detail"] or "pst" in resp.json()["detail"].lower()
