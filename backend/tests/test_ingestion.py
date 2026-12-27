"""Tests for multi-format evidence ingestion, SHA-256 integrity, and malformed-file handling."""

from __future__ import annotations

import hashlib
from pathlib import Path

from app.core.config import settings
from app.services.ingestion import ingest_directory, ingest_file
from app.services.integrity import compute_sha256_file, preserve_evidence_bytes, verify_file_integrity


def test_scenario_a_files_parse_and_hash() -> None:
    files = ingest_directory(settings.SCENARIO_A_DIR)
    names = {f.info.file_name for f in files}
    assert names == {
        "phishing_email.eml",
        "bank_transactions.csv",
        "web_access.log",
        "chat_export.txt",
        "device_notes.txt",
    }
    for f in files:
        assert f.info.parse_status == "ok"
        assert f.info.record_count >= 1
        assert len(f.info.sha256) == 64
        expected = hashlib.sha256((settings.SCENARIO_A_DIR / f.info.file_name).read_bytes()).hexdigest()
        assert f.info.sha256 == expected
        assert verify_file_integrity(settings.SCENARIO_A_DIR / f.info.file_name, expected)


def test_scenario_b_files_parse_and_hash() -> None:
    files = ingest_directory(settings.SCENARIO_B_DIR, clock_offsets={"vpn_auth.csv": -120})
    names = {f.info.file_name for f in files}
    assert names == {
        "vpn_auth.csv",
        "active_directory.log",
        "cloud_audit.json",
        "chat_export.txt",
        "firewall.log",
    }
    by_name = {f.info.file_name: f for f in files}
    assert by_name["vpn_auth.csv"].info.clock_offset_seconds == -120
    assert by_name["cloud_audit.json"].info.clock_offset_seconds == 0
    for f in files:
        assert f.info.parse_status == "ok"
        assert f.info.record_count >= 2
        assert compute_sha256_file(settings.SCENARIO_B_DIR / f.info.file_name) == f.info.sha256


def test_malformed_files_handled_gracefully(tmp_path: Path) -> None:
    bad_json = tmp_path / "broken.json"
    bad_json.write_text('{"timestamp": "2026-12-09T10:00:00Z", "action": "OK"}\n{not valid json\n', encoding="utf-8")
    ingested_json = ingest_file(bad_json)
    assert ingested_json.info.parse_status == "partial"
    assert ingested_json.info.record_count == 1
    assert ingested_json.info.parse_warnings

    empty_csv = tmp_path / "empty.csv"
    empty_csv.write_text("", encoding="utf-8")
    ingested_csv = ingest_file(empty_csv)
    assert ingested_csv.info.parse_status == "partial"

    unknown_ext = tmp_path / "binary.bin"
    unknown_ext.write_bytes(b"\x00\x01\x02")
    ingested_bin = ingest_file(unknown_ext)
    assert ingested_bin.info.parse_status == "error"


def test_preserve_evidence_bytes_does_not_overwrite(tmp_path: Path) -> None:
    p1, h1 = preserve_evidence_bytes("chat.txt", b"first version", tmp_path)
    p2, h2 = preserve_evidence_bytes("chat.txt", b"second version", tmp_path)
    assert p1 != p2
    assert p1.read_bytes() == b"first version"
    assert p2.read_bytes() == b"second version"
    assert h1 != h2
