"""Tests for UTC normalisation, source-specific -120s VPN clock drift, and Asia/Kolkata display."""

from __future__ import annotations

from app.services.pipeline import analyze_scenario


def test_scenario_b_vpn_clock_drift_minus_120_seconds() -> None:
    case = analyze_scenario("scenario_b")
    events = case.timeline.events
    assert events

    vpn_events = [e for e in events if e.source_file == "vpn_auth.csv"]
    other_events = [e for e in events if e.source_file != "vpn_auth.csv"]

    assert len(vpn_events) == 4
    for ev in vpn_events:
        assert ev.clock_corrected is True
        assert ev.clock_offset_seconds == -120
        assert ev.raw_timestamp == ev.utc_timestamp
        assert ev.corrected_utc_timestamp != ev.utc_timestamp

    # Verify exact -120s shift on VPN login success (17:04:45Z -> 17:02:45Z)
    vpn_success = next(e for e in vpn_events if e.line_number == 5)
    assert vpn_success.raw_timestamp == "2026-12-09T17:04:45Z"
    assert vpn_success.utc_timestamp == "2026-12-09T17:04:45Z"
    assert vpn_success.corrected_utc_timestamp == "2026-12-09T17:02:45Z"
    assert vpn_success.display_timestamp_ist == "2026-12-09 22:32:45 IST"

    # Non-VPN sources must remain completely unmodified
    for ev in other_events:
        assert ev.clock_corrected is False
        assert ev.clock_offset_seconds == 0
        assert ev.corrected_utc_timestamp == ev.utc_timestamp

    # Timeline must be sorted chronologically by corrected_utc_timestamp
    corrected_times = [e.corrected_utc_timestamp for e in events]
    assert corrected_times == sorted(corrected_times)

    # Specifically verify causal ordering: VPN login (17:02:45Z) < Firewall tunnel (17:03:15Z) < AD logon (17:04:10Z)
    fw_tunnel = next(e for e in events if e.source_file == "firewall.log" and e.line_number == 1)
    ad_logon = next(e for e in events if e.source_file == "active_directory.log" and e.line_number == 1)
    assert events.index(vpn_success) < events.index(fw_tunnel) < events.index(ad_logon)


def test_scenario_a_timeline_sorted_and_ist_formatted() -> None:
    case = analyze_scenario("scenario_a")
    events = case.timeline.events
    assert len(events) >= 8
    corrected_times = [e.corrected_utc_timestamp for e in events]
    assert corrected_times == sorted(corrected_times)
    for ev in events:
        assert ev.clock_corrected is False
        assert ev.display_timestamp_ist.endswith("IST")
