"""Tests for deterministic entity extraction, IPv6 validation, URL-filename disambiguation, and 1-based line refs."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.services.extraction import canonicalize_entity, extract_entities
from app.services.ingestion import ingest_directory, ingest_file
from app.services.normalisation import normalise_and_deduplicate


def _assert_all_refs_exist_on_line(files, occurrences) -> None:
    lines_by_file = {f.info.file_name: f.raw_lines for f in files}
    for occ in occurrences:
        fname = occ.source_ref.file_name
        ln = occ.source_ref.line_number
        assert fname in lines_by_file
        assert 1 <= ln <= len(lines_by_file[fname])
        assert occ.raw_value in lines_by_file[fname][ln - 1]


def test_scenario_a_entity_extraction_and_line_provenance() -> None:
    files = ingest_directory(settings.SCENARIO_A_DIR)
    occs = extract_entities(files)
    _assert_all_refs_exist_on_line(files, occs)

    entities = normalise_and_deduplicate(occs)
    by_val = {(e.entity_type, e.canonical_value) for e in entities}

    assert ("ip", "203.0.113.45") in by_val
    assert ("transaction_id", "TXN-20261209-77") in by_val
    assert ("suspect_id", "S-01") in by_val
    assert ("phone", "+91-98XXXXXX10") in by_val
    assert ("account", "ACC-9981") in by_val
    assert ("email", "support-verify@payshield-alerts.example") in by_val
    assert ("mac", "00:1A:2B:3C:4D:5E") in by_val


def test_scenario_b_entity_extraction_and_line_provenance() -> None:
    files = ingest_directory(settings.SCENARIO_B_DIR, clock_offsets={"vpn_auth.csv": -120})
    occs = extract_entities(files)
    _assert_all_refs_exist_on_line(files, occs)

    entities = normalise_and_deduplicate(occs)
    by_val = {(e.entity_type, e.canonical_value) for e in entities}

    assert ("employee_id", "EMP-2217") in by_val
    assert ("ip", "198.51.100.42") in by_val
    assert ("mac", "00:1B:44:11:3A:B7") in by_val
    assert ("ip", "203.0.113.88") in by_val
    assert ("suspect_id", "S-02") in by_val
    assert ("filename", "customer_db_backup.sql") in by_val
    assert ("filename", "repo_snapshot.zip") in by_val
    assert ("api_token", "TOK-9942-AX") in by_val


def test_entity_canonicalization() -> None:
    assert canonicalize_entity("mac", "00-1b-44-11-3a-b7") == "00:1B:44:11:3A:B7"
    assert canonicalize_entity("email", "User@Example.IN") == "user@example.in"
    assert canonicalize_entity("url", "https://example.com/path.") == "https://example.com/path"
    assert canonicalize_entity("ip", "2001:0db8:0000:0000:0000:0000:0000:0001") == "2001:db8::1"


def test_ipv6_extraction_and_invalid_rejection(tmp_path: Path) -> None:
    log_file = tmp_path / "ipv6_sample.log"
    log_file.write_text(
        "\n".join([
            "2026-12-10T01:00:00Z src=2001:0db8:85a3:0000:0000:8a2e:0370:7334 dst=fe80::1ff:fe23:4567:890a",
            "2026-12-10T01:01:00Z mapped=::ffff:192.0.2.15 mac=00:1B:44:11:3A:B7",
            "2026-12-10T01:02:00Z invalid1=2001:db8:::1 invalid2=gggg::1 time=12:34:56",
        ]),
        encoding="utf-8",
    )
    ingested = ingest_file(log_file)
    occs = extract_entities([ingested])
    _assert_all_refs_exist_on_line([ingested], occs)

    ip_occs = [o for o in occs if o.entity_type == "ip"]
    ip_vals = {o.canonical_value for o in ip_occs}

    assert "2001:db8:85a3::8a2e:370:7334" in ip_vals
    assert "fe80::1ff:fe23:4567:890a" in ip_vals
    assert "::ffff:192.0.2.15" in ip_vals
    # Embedded IPv4 inside ::ffff:192.0.2.15 must not be double-extracted as 192.0.2.15
    assert "192.0.2.15" not in ip_vals
    assert "2001:db8:::1" not in ip_vals
    assert "gggg::1" not in ip_vals
    assert "12:34:56" not in ip_vals

    mac_vals = {o.canonical_value for o in occs if o.entity_type == "mac"}
    assert "00:1B:44:11:3A:B7" in mac_vals


def test_url_suffix_not_misclassified_as_filename(tmp_path: Path) -> None:
    notes = tmp_path / "url_vs_file.txt"
    notes.write_text(
        "\n".join([
            "[2026-12-10T02:00:00Z] EMP-101 visited https://cdn.example/downloads/bundle.zip and https://docs.example/guide.pdf",
            "[2026-12-10T02:01:00Z] EMP-101 exported local archive finance_export.sql and audit_bundle.zip",
        ]),
        encoding="utf-8",
    )
    ingested = ingest_file(notes)
    occs = extract_entities([ingested])
    entities = normalise_and_deduplicate(occs)

    filenames = {e.canonical_value for e in entities if e.entity_type == "filename"}
    urls = {e.canonical_value for e in entities if e.entity_type == "url"}

    assert "https://cdn.example/downloads/bundle.zip" in urls
    assert "https://docs.example/guide.pdf" in urls
    assert "bundle.zip" not in filenames
    assert "guide.pdf" not in filenames
    assert filenames == {"finance_export.sql", "audit_bundle.zip"}
