"""Regression tests for database persistence, permanent storage, idempotent seeding, and WhatsApp adapter."""

from __future__ import annotations

import io
import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, inspect, select

from app.core.database import check_db_health, get_engine, session_scope
from app.main import app
from app.models.investigation_models import (
    AnalysisRun,
    AuditEventRow,
    EntityRow,
    EvidenceFileRow,
    InvestigationRow,
    ReportRow,
)
from app.services import pipeline, seed, storage
from app.services.parsers.whatsapp_parser import (
    _parse_wtsexporter_json_payload,
    find_wtsexporter_executable,
    parse_whatsapp_database_or_backup,
    parse_whatsapp_exported_text,
)

client = TestClient(app)


def test_eleven_relational_tables_and_health_endpoint() -> None:
    resp = client.get("/api/health")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "ok"
    assert body["database_connected"] is True

    inspector = inspect(get_engine())
    tables = set(inspector.get_table_names())
    expected = {
        "investigations",
        "evidence_files",
        "parsed_records",
        "entities",
        "entity_mentions",
        "relationships",
        "events",
        "findings",
        "analysis_runs",
        "reports",
        "audit_events",
    }
    assert expected.issubset(tables)
    health = check_db_health()
    assert health["connected"] is True


def test_idempotent_seeding_preserves_custom_cases_and_avoids_duplicates() -> None:
    # Create a custom case first
    files = [
        ("files", ("custom_log.log", b"2026-12-10T09:00:00Z LOGIN user=EMP-9901 ip=198.51.100.99\n", "text/plain"))
    ]
    create_resp = client.post(
        "/api/cases",
        data={"title": "Custom Retention Check", "investigation_category": "NETWORK"},
        files=files,
    )
    assert create_resp.status_code == 200
    custom_case_id = create_resp.json()["case_id"]

    # Seed Scenario A twice via API load-demo & seed CLI helper
    r1 = client.post("/api/scenarios/scenario_a/load-demo")
    r2 = client.post("/api/scenarios/scenario_a/load-demo")
    assert r1.status_code == 200
    assert r2.status_code == 200
    seed.ensure_scenario_seeded("scenario_a")

    with session_scope() as db:
        inv_a = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == "scenario_a"))
        assert inv_a is not None
        ev_count_a = db.scalar(
            select(func.count(EvidenceFileRow.id)).where(EvidenceFileRow.investigation_id == inv_a.id)
        )
        assert ev_count_a == 5  # never duplicated on repeat demo loads

        custom_row = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == custom_case_id))
        assert custom_row is not None

    # Ensure custom case appears in GET /api/cases alongside scenarios
    list_resp = client.get("/api/cases")
    assert list_resp.status_code == 200
    ids = {c["case_id"] for c in list_resp.json()}
    assert custom_case_id in ids
    assert "scenario_a" in ids


def test_permanent_storage_immutability_and_path_traversal_guard() -> None:
    artifact = storage.preserve_original_evidence(
        case_id="case-storage-guard",
        original_filename="../../evil\\..\\secret.log",
        raw_bytes=b"line1 EMP-1234 203.0.113.10\n",
    )
    assert ".." not in artifact.relative_path
    assert artifact.relative_path.startswith("evidence/case-storage-guard/")
    assert storage.stored_file_exists(artifact.relative_path)
    assert storage.verify_stored_hash(artifact.relative_path, artifact.sha256)

    with pytest.raises(ValueError):
        storage.load_stored_bytes("../.env")


def test_restart_persistence_and_report_history() -> None:
    wa_bytes = (
        "09/12/2026, 20:05 - SuspectAccount: Wire payout now to ACC-4412 via https://verify-login.example/pay\n"
        "09/12/2026, 20:07 - TargetUser: Sent from +91-98XXXXXX22\n"
    ).encode("utf-8")

    up_resp = client.post(
        "/api/cases",
        data={
            "title": "Restart Survival Case",
            "investigation_category": "COMMUNICATION",
        },
        files=[("files", ("whatsapp_suspect_export.txt", wa_bytes, "text/plain"))],
    )
    assert up_resp.status_code == 200
    case_id = up_resp.json()["case_id"]

    # Update metadata via PUT /api/cases/{case_id}
    put_resp = client.put(
        f"/api/cases/{case_id}",
        json={"title": "Restart Survival Case (Verified)"},
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["title"] == "Restart Survival Case (Verified)"

    # Generate PDF report and inspect persisted report listing
    rep_resp = client.get(f"/api/cases/{case_id}/report")
    assert rep_resp.status_code == 200
    assert rep_resp.content.startswith(b"%PDF-")

    reports_list = client.get(f"/api/cases/{case_id}/reports")
    assert reports_list.status_code == 200
    meta_items = reports_list.json()
    assert len(meta_items) >= 1
    assert not meta_items[0]["report_path"].startswith(("C:", "/", "\\\\"))

    # Simulate fresh lookup directly from DB (as after process restart)
    hydrated = pipeline.get_case(case_id)
    assert hydrated.overview.title == "Restart Survival Case (Verified)"
    assert hydrated.overview.total_files == 1
    assert any(e.canonical_value == "ACC-4412" for e in hydrated.entities)

    # Re-analyze and ensure run_number increments without duplicating entity rows
    pre_ent_count = len(hydrated.entities)
    re_resp = client.post(f"/api/cases/{case_id}/analyze", json={})
    assert re_resp.status_code == 200
    assert re_resp.json()["total_entities"] == pre_ent_count

    with session_scope() as db:
        inv = db.scalar(select(InvestigationRow).where(InvestigationRow.case_id == case_id))
        assert inv is not None
        db_ent_count = db.scalar(
            select(func.count(EntityRow.id)).where(EntityRow.investigation_id == inv.id)
        )
        run_count = db.scalar(
            select(func.count(AnalysisRun.id)).where(AnalysisRun.investigation_id == inv.id)
        )
        rep_count = db.scalar(
            select(func.count(ReportRow.id)).where(ReportRow.investigation_id == inv.id)
        )
        audit_actions = set(
            db.scalars(select(AuditEventRow.action).where(AuditEventRow.investigation_id == inv.id)).all()
        )
        assert db_ent_count == pre_ent_count
        assert run_count >= 2
        assert rep_count >= 1
        assert {"EVIDENCE_UPLOADED", "CASE_UPDATED", "REPORT_GENERATED", "REANALYSIS_COMPLETED"}.issubset(audit_actions)


def test_whatsapp_isolated_adapter_and_encrypted_backup_safety() -> None:
    assert find_wtsexporter_executable() is not None

    sample_chat = (
        "09/12/2026, 21:00 - Victim: Received alert from +91-98XXXXXX10\n"
        "09/12/2026, 21:01 - +91-98XXXXXX10: Open https://payshield-alerts.example/kyc?ref=S-01\n"
    )
    out = parse_whatsapp_exported_text(
        case_id="test-wa-unit",
        file_name="whatsapp_export.txt",
        raw_text=sample_chat,
        timezone_name="Asia/Kolkata",
    )
    assert len(out.records) == 2
    assert out.records[1].fields["channel"] == "whatsapp"
    assert "https://payshield-alerts.example/kyc?ref=S-01" in out.records[1].fields["urls"]

    # JSON conversion parity test matching wtsexporter chat.to_json() format
    mock_wts_json = {
        "+919800000010@s.whatsapp.net": {
            "name": "Suspect Contact",
            "type": "ANDROID",
            "messages": {
                "101": {
                    "from_me": False,
                    "timestamp": 1796846700,
                    "data": "Approve ACC-9981 now at https://payshield-alerts.example/verify",
                    "sender": "+91-98XXXXXX10",
                    "meta": False,
                    "media": False,
                }
            },
        }
    }
    json_records = _parse_wtsexporter_json_payload(
        mock_wts_json,
        file_name="msgstore.db",
        timezone_name="UTC",
    )
    assert len(json_records) == 1
    assert json_records[0].fields["location_label"] == "chat:Suspect Contact seq#101"

    # Encrypted backup without key never executes decryption or leaks fake data
    crypt_out = parse_whatsapp_database_or_backup(
        case_id="test-crypt",
        file_name="msgstore.db.crypt14",
        raw_bytes=b"SYNTHETIC_CRYPT14_HEADER_BYTES",
        ext=".crypt14",
        decryption_key=None,
    )
    assert crypt_out.status == "partial"
    assert crypt_out.records == []
    assert any("decryption key" in w.lower() for w in crypt_out.warnings)


def test_enrichment_skips_rfc5737_and_ai_summary_endpoint() -> None:
    resp = client.post("/api/cases/scenario_a/enrich")
    assert resp.status_code == 200
    body = resp.json()
    assert body["reserved_skipped"] >= 1
    assert body["public_queried"] == 0
    assert all(item["status"] == "reserved_offline" for item in body["items"])

    ai_resp = client.post("/api/cases/scenario_a/ai-summary")
    assert ai_resp.status_code == 200
    ai_body = ai_resp.json()
    assert "disclaimer" in ai_body
    assert "summary_markdown" in ai_body
