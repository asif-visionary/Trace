"""Tests for structured cross-source entity correlation, confidence stratification, and false-edge prevention."""

from __future__ import annotations

from pathlib import Path

from app.core.config import settings
from app.services.evaluation import load_ground_truth
from app.services.pipeline import analyze_scenario, run_investigation_on_directory


def test_scenario_a_relationships_match_ground_truth_without_clique_noise() -> None:
    case = analyze_scenario("scenario_a")
    gt = load_ground_truth(settings.SCENARIO_A_DIR)
    assert gt is not None

    node_labels = {n.id: n.label for n in case.graph.nodes}
    pair_list = [
        tuple(sorted([node_labels[e.source], node_labels[e.target]]))
        for e in case.graph.edges
    ]
    # No duplicate or reversed duplicate edges
    assert len(pair_list) == len(set(pair_list))
    actual_pairs = set(pair_list)

    for rel in gt["expected_relationships"]:
        pair = tuple(sorted([rel["source"], rel["target"]]))
        assert pair in actual_pairs

    # Ensure unrelated entities from .eml clique, Referer header, and victim chat are NOT connected
    assert tuple(sorted(["ananya.sharma@example.in", "203.0.113.45"])) not in actual_pairs
    assert tuple(sorted(["ananya.sharma@example.in", "S-01"])) not in actual_pairs
    assert tuple(sorted(["https://mail.example.in/", "S-01"])) not in actual_pairs
    assert tuple(sorted(["ACC-1042", "S-01"])) not in actual_pairs
    assert tuple(sorted(["ACC-1042", "+91-98XXXXXX10"])) not in actual_pairs

    for edge in case.graph.edges:
        assert edge.reason
        assert 0.0 < edge.confidence <= 1.0
        assert len(edge.source_refs) >= 1

    suspect_ids = {sp.suspect_id for sp in case.findings.suspect_profiles}
    assert "S-01" in suspect_ids


def test_scenario_b_relationships_match_ground_truth_without_clique_noise() -> None:
    case = analyze_scenario("scenario_b")
    gt = load_ground_truth(settings.SCENARIO_B_DIR)
    assert gt is not None

    node_labels = {n.id: n.label for n in case.graph.nodes}
    pair_list = [
        tuple(sorted([node_labels[e.source], node_labels[e.target]]))
        for e in case.graph.edges
    ]
    assert len(pair_list) == len(set(pair_list))
    actual_pairs = set(pair_list)

    for rel in gt["expected_relationships"]:
        pair = tuple(sorted([rel["source"], rel["target"]]))
        assert pair in actual_pairs

    # Ensure firewall DST gateway IPs, file-to-file pairs, and direct IP-MAC co-occurrence are NOT created
    assert tuple(sorted(["EMP-2217", "192.0.2.10"])) not in actual_pairs
    assert tuple(sorted(["EMP-2217", "192.0.2.25"])) not in actual_pairs
    assert tuple(sorted(["customer_db_backup.sql", "repo_snapshot.zip"])) not in actual_pairs
    assert tuple(sorted(["198.51.100.42", "00:1B:44:11:3A:B7"])) not in actual_pairs

    for edge in case.graph.edges:
        assert edge.reason
        assert 0.0 < edge.confidence <= 1.0
        assert len(edge.source_refs) >= 1

    suspect_ids = {sp.suspect_id for sp in case.findings.suspect_profiles}
    assert "S-02" in suspect_ids
    assert "EMP-2217" in suspect_ids


def test_confidence_stratification_weak_vs_structured(tmp_path: Path) -> None:
    # Weak generic co-occurrence in unstructured text must stay <= 0.62
    weak_dir = tmp_path / "weak"
    weak_dir.mkdir()
    (weak_dir / "notes.txt").write_text(
        "2026-12-10T10:00:00Z Incident review mentioned EMP-7700 and 198.51.100.90 together.\n",
        encoding="utf-8",
    )
    weak_case = run_investigation_on_directory("weak-case", weak_dir, "Weak Co-occurrence")
    assert weak_case.graph.edge_count == 1
    weak_edge = weak_case.graph.edges[0]
    assert weak_edge.confidence <= 0.62
    assert "[Weak co-occurrence]" in weak_edge.reason

    # Structured field relationship in VPN CSV must score >= 0.86
    strong_dir = tmp_path / "strong"
    strong_dir.mkdir()
    (strong_dir / "vpn_auth.csv").write_text(
        "timestamp,event_type,employee_id,source_ip,workstation_mac,status,auth_method,reason\n"
        "2026-12-10T10:00:00Z,VPN_AUTH_SUCCESS,EMP-7700,198.51.100.90,00:1B:44:11:3A:B7,SUCCESS,MFA,OK\n",
        encoding="utf-8",
    )
    strong_case = run_investigation_on_directory("strong-case", strong_dir, "Structured Field")
    ip_edge = next(e for e in strong_case.graph.edges if e.relationship_type == "AUTHENTICATED_FROM_IP")
    assert ip_edge.confidence >= 0.86
    assert "[Direct structured field]" in ip_edge.reason
