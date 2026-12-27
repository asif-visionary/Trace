"""Tests for rule-based suspicious pattern detection, dynamic archive sizing, evidence gaps, and traceability."""

from __future__ import annotations

import json
from pathlib import Path

from app.services.pipeline import analyze_scenario, run_investigation_on_directory


def _assert_findings_traceable(case) -> None:
    bounds = {f.info.file_name: f.info.line_count for f in case.ingested_files}
    all_items = case.findings.findings + case.findings.evidence_gaps
    assert len(all_items) >= 1
    for item in all_items:
        assert len(item.source_refs) >= 1
        for ref in item.source_refs:
            assert ref.file_name in bounds
            assert 1 <= ref.line_number <= ref.line_end <= bounds[ref.file_name]


def test_scenario_a_detection_and_gaps() -> None:
    case = analyze_scenario("scenario_a")
    rule_ids = {f.rule_id for f in case.findings.findings}
    gap_ids = {g.rule_id for g in case.findings.evidence_gaps}

    assert {"RULE-PHISH-01", "RULE-WEB-01", "RULE-SOCIAL-01", "RULE-FRAUD-01"}.issubset(rule_ids)
    assert "GAP-AUTH-01" in gap_ids
    assert 0.0 < case.findings.overall_risk_score <= 100.0
    _assert_findings_traceable(case)


def test_scenario_b_detection_and_missing_firewall_corroboration() -> None:
    case = analyze_scenario("scenario_b")
    rule_ids = {f.rule_id for f in case.findings.findings}
    gap_ids = {g.rule_id for g in case.findings.evidence_gaps}

    assert {"RULE-VPN-01", "RULE-AD-01", "RULE-EXFIL-01", "RULE-TOKEN-01", "RULE-EXT-01"}.issubset(rule_ids)
    assert "GAP-FW-01" in gap_ids

    fw_gap = next(g for g in case.findings.evidence_gaps if g.rule_id == "GAP-FW-01")
    assert "203.0.113.88" in fw_gap.description or "203.0.113.88" in fw_gap.entities_involved
    _assert_findings_traceable(case)


def test_exfiltration_rule_uses_dynamic_archive_size(tmp_path: Path) -> None:
    # Case 1: 3.4 GB archive
    dir_34 = tmp_path / "case_34gb"
    dir_34.mkdir()
    (dir_34 / "cloud_audit.json").write_text(
        json.dumps(
            [
                {
                    "event_id": "E-1",
                    "timestamp": "2026-12-10T18:00:00Z",
                    "actor": "EMP-4040",
                    "source_ip": "198.51.100.10",
                    "action": "ARCHIVE_EXPORT_DOWNLOAD",
                    "file_name": "hr_payroll.zip",
                    "archive_size": "3.4 GB",
                }
            ],
            indent=2,
        ),
        encoding="utf-8",
    )
    case_34 = run_investigation_on_directory("case-34gb", dir_34, "3.4 GB Test")
    exfil_34 = next(f for f in case_34.findings.findings if f.rule_id == "RULE-EXFIL-01")
    assert "3.4 GB" in exfil_34.title
    assert "1.8 GB" not in exfil_34.title

    # Case 2: 512 MB archive
    dir_512 = tmp_path / "case_512mb"
    dir_512.mkdir()
    (dir_512 / "cloud_audit.json").write_text(
        json.dumps(
            [
                {
                    "event_id": "E-2",
                    "timestamp": "2026-12-10T18:05:00Z",
                    "actor": "EMP-4041",
                    "source_ip": "198.51.100.11",
                    "action": "BULK_DOWNLOAD",
                    "file_name": "leads.sql",
                    "archive_size": "512 MB",
                }
            ],
            indent=2,
        ),
        encoding="utf-8",
    )
    case_512 = run_investigation_on_directory("case-512mb", dir_512, "512 MB Test")
    exfil_512 = next(f for f in case_512.findings.findings if f.rule_id == "RULE-EXFIL-01")
    assert "512 MB" in exfil_512.title
    assert "1.8 GB" not in exfil_512.title

    # Case 3: Malformed / missing archive_size handled gracefully
    dir_bad = tmp_path / "case_bad_size"
    dir_bad.mkdir()
    (dir_bad / "cloud_audit.json").write_text(
        json.dumps(
            [
                {
                    "event_id": "E-3",
                    "timestamp": "2026-12-10T18:10:00Z",
                    "actor": "EMP-4042",
                    "source_ip": "198.51.100.12",
                    "action": "BULK_DOWNLOAD",
                    "file_name": "secrets.sql",
                    "archive_size": "unknown-size",
                }
            ],
            indent=2,
        ),
        encoding="utf-8",
    )
    case_bad = run_investigation_on_directory("case-bad-size", dir_bad, "Malformed Size Test")
    exfil_bad = next(f for f in case_bad.findings.findings if f.rule_id == "RULE-EXFIL-01")
    assert "size unspecified" in exfil_bad.title
    assert "1.8 GB" not in exfil_bad.title
