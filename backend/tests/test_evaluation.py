"""Tests for quantitative evaluation metrics, traceability bounds, complete PDF generation, and FastAPI endpoints."""

from __future__ import annotations

import base64
import re
import zlib
from pathlib import Path

from fastapi.testclient import TestClient

from app.main import app
from app.schemas.investigation import (
    Finding,
    GraphEdge,
    GraphNode,
    GraphResponse,
    SourceReference,
)
from app.services.evaluation import evaluate_case, verify_traceability
from app.services.ingestion import ingest_file
from app.services.pipeline import analyze_scenario, generate_case_report
from app.services.reporting import generate_pdf_report

client = TestClient(app)


def _extract_pdf_text(pdf_path: Path) -> tuple[str, int]:
    """Decode ReportLab ASCII85+Flate page streams and return (extracted_text, page_count)."""
    data = pdf_path.read_bytes()
    pages = []
    for m in re.finditer(rb"stream[\r\n]+(.*?)endstream", data, re.S):
        raw = m.group(1).strip(b"\r\n")
        dec_bytes = None
        for decoder in (
            lambda b: zlib.decompress(base64.a85decode(b, adobe=True)),
            lambda b: zlib.decompress(b),
        ):
            try:
                dec_bytes = decoder(raw)
                break
            except Exception:
                continue
        if dec_bytes is not None:
            dec = dec_bytes.decode("latin1", errors="ignore")
            lits = re.findall(r"\(([^()]*)\)", dec)
            pages.append(" ".join(lits))
    return " ".join(pages), len(pages)


def test_scenario_a_evaluation_metrics() -> None:
    case = analyze_scenario("scenario_a")
    ev = case.evaluation
    assert ev.ground_truth_available is True
    assert ev.entity_precision == 1.0
    assert ev.entity_recall == 1.0
    assert ev.entity_f1 == 1.0
    assert ev.relationship_recall == 1.0
    assert ev.relationship_precision >= 0.30
    assert ev.relationship_f1 >= 0.45
    assert ev.relationship_accuracy >= 0.90
    assert ev.details["relationship_tp"] == 10
    assert ev.details["relationship_fn"] == 0
    assert ev.details["relationship_fp"] <= 23
    assert ev.event_ordering_accuracy == 1.0
    assert ev.evidence_retrieval_pct == 100.0
    assert ev.report_traceability_pct == 100.0
    assert ev.avg_processing_time_ms_per_file > 0.0


def test_scenario_b_evaluation_metrics() -> None:
    case = analyze_scenario("scenario_b")
    ev = case.evaluation
    assert ev.ground_truth_available is True
    assert ev.entity_precision == 1.0
    assert ev.entity_recall == 1.0
    assert ev.entity_f1 == 1.0
    assert ev.relationship_recall == 1.0
    assert ev.relationship_precision >= 0.90
    assert ev.relationship_f1 >= 0.94
    assert ev.relationship_accuracy >= 0.97
    assert ev.details["relationship_tp"] == 10
    assert ev.details["relationship_fn"] == 0
    assert ev.details["relationship_fp"] <= 1
    assert ev.event_ordering_accuracy == 1.0
    assert ev.evidence_retrieval_pct == 100.0
    assert ev.report_traceability_pct == 100.0
    assert ev.avg_processing_time_ms_per_file > 0.0


def test_relationship_false_positive_penalization(tmp_path: Path) -> None:
    f = tmp_path / "sample.log"
    f.write_text("2026-12-10T10:00:00Z EMP-1 198.51.100.1 198.51.100.2\n", encoding="utf-8")
    ing = ingest_file(f)

    nodes = [
        GraphNode(id="e1", label="EMP-1", entity_type="employee_id"),
        GraphNode(id="i1", label="198.51.100.1", entity_type="ip"),
        GraphNode(id="i2", label="198.51.100.2", entity_type="ip"),
    ]
    ref = [SourceReference(file_name="sample.log", line_number=1, line_end=1, snippet="line1")]
    edges = [
        # True positive
        GraphEdge(id="E1", source="e1", target="i1", relationship_type="AUTH", reason="r1", confidence=0.9, source_refs=ref),
        # False positive (not in ground truth)
        GraphEdge(id="E2", source="i1", target="i2", relationship_type="CO", reason="r2", confidence=0.7, source_refs=ref),
    ]
    graph = GraphResponse(case_id="rel-fp", nodes=nodes, edges=edges, node_count=3, edge_count=2)
    gt = {
        "expected_entities": [
            {"entity_type": "employee_id", "value": "EMP-1"},
            {"entity_type": "ip", "value": "198.51.100.1"},
            {"entity_type": "ip", "value": "198.51.100.2"},
        ],
        "expected_relationships": [{"source": "EMP-1", "target": "198.51.100.1"}],
        "expected_event_order": [],
        "retrieval_queries": [],
    }
    ev = evaluate_case("rel-fp", None, gt, [ing], [], [], graph, [], [], [], 1.0)
    # TP=1, FP=1, FN=0, Universe C(3,2)=3 -> TN=1
    assert ev.relationship_precision == 0.5
    assert ev.relationship_recall == 1.0
    assert ev.relationship_f1 == 0.6667
    assert ev.relationship_accuracy == 0.6667


def test_traceability_valid_and_invalid_source_ranges(tmp_path: Path) -> None:
    f = tmp_path / "two_lines.txt"
    f.write_text("line one\nline two\n", encoding="utf-8")
    ing = ingest_file(f)

    valid_finding = Finding(
        finding_id="F1",
        rule_id="R1",
        title="Valid Range",
        category="Test",
        severity="low",
        confidence=0.8,
        description="desc",
        rationale="rat",
        source_refs=[SourceReference(file_name="two_lines.txt", line_number=1, line_end=2)],
    )
    missing_file_finding = Finding(
        finding_id="F2",
        rule_id="R2",
        title="Missing File",
        category="Test",
        severity="low",
        confidence=0.8,
        description="desc",
        rationale="rat",
        source_refs=[SourceReference(file_name="ghost.txt", line_number=1, line_end=1)],
    )
    out_of_bounds_end = Finding(
        finding_id="F3",
        rule_id="R3",
        title="Bad Line End",
        category="Test",
        severity="low",
        confidence=0.8,
        description="desc",
        rationale="rat",
        source_refs=[SourceReference(file_name="two_lines.txt", line_number=1, line_end=5)],
    )
    reversed_range = Finding(
        finding_id="F4",
        rule_id="R4",
        title="Reversed Range",
        category="Test",
        severity="low",
        confidence=0.8,
        description="desc",
        rationale="rat",
        source_refs=[SourceReference(file_name="two_lines.txt", line_number=2, line_end=1)],
    )
    empty_graph = GraphResponse(case_id="trace", nodes=[], edges=[], node_count=0, edge_count=0)

    total, verified, pct = verify_traceability(
        [ing], [valid_finding, missing_file_finding, out_of_bounds_end, reversed_range], [], empty_graph
    )
    assert total == 4
    assert verified == 1
    assert pct == 25.0


def test_complete_pdf_report_contents_and_multipage(tmp_path: Path) -> None:
    case = analyze_scenario("scenario_b")
    pdf_path, meta = generate_case_report("scenario_b")
    assert pdf_path.exists()
    assert pdf_path.read_bytes().startswith(b"%PDF-")
    assert meta.traceability_pct == 100.0

    text, pages = _extract_pdf_text(pdf_path)
    assert pages >= 2
    assert "Executive Summary" in text
    assert "Extracted Entities Table" in text
    assert "Investigation Limitations" in text
    assert "Investigator Disclaimer" in text
    assert "INVESTIGATION LEAD NOTICE" in text
    for ef in case.overview.evidence_files:
        assert ef.sha256 in text

    # Verify > 6 source references are never truncated and multi-page tables render cleanly
    distinct_refs = [
        SourceReference(file_name="vpn_auth.csv", line_number=i, line_end=i)
        for i in range(1, 6)
    ] + [
        SourceReference(file_name="cloud_audit.json", line_number=i, line_end=i)
        for i in range(1, 5)
    ]
    finding_many = Finding(
        finding_id="F-MANY",
        rule_id="RULE-MANY",
        title="Multi-Ref Finding",
        category="Test",
        severity="high",
        risk_contribution=10.0,
        confidence=0.9,
        description="Testing > 6 source refs",
        rationale="All refs must remain visible",
        entities_involved=["EMP-2217"],
        source_refs=distinct_refs,
    )
    long_timeline = list(case.timeline.events) * 6  # force multi-page timeline table
    custom_pdf, _ = generate_pdf_report(
        overview=case.overview,
        graph=case.graph,
        timeline_events=long_timeline,
        findings=case.findings.findings + [finding_many],
        evidence_gaps=case.findings.evidence_gaps,
        suspect_profiles=case.findings.suspect_profiles,
        evaluation=case.evaluation,
        output_dir=tmp_path,
        entities=case.entities,
    )
    custom_text, custom_pages = _extract_pdf_text(custom_pdf)
    assert custom_pages >= 3
    assert "cloud_audit.json:4" in custom_text  # 9th reference must not be discarded


def test_api_endpoints_and_clock_offset_preservation() -> None:
    assert client.get("/api/health").status_code == 200
    assert len(client.get("/api/scenarios").json()) == 2
    assert client.get("/api/scenarios/scenario_a").status_code == 200
    assert client.get("/api/scenarios/unknown").status_code == 404

    # Apply custom clock offset to Scenario B (-300s), then query Scenario A evaluation
    # without load-demo, confirming Scenario B's custom offset stays preserved.
    custom_analyze = client.post(
        "/api/scenarios/scenario_b/analyze",
        json={"clock_offsets_seconds": {"vpn_auth.csv": -300}},
    )
    assert custom_analyze.status_code == 200
    assert custom_analyze.json()["clock_offsets_applied"]["vpn_auth.csv"] == -300

    assert client.get("/api/cases/scenario_a/evaluation").status_code == 200
    assert client.get("/api/cases/scenario_b/evaluation").status_code == 200
    tl_after = client.get("/api/cases/scenario_b/timeline").json()
    assert tl_after["clock_offsets_applied"]["vpn_auth.csv"] == -300

    # Restore default demo for subsequent checks
    load_resp = client.post("/api/scenarios/scenario_b/load-demo")
    assert load_resp.status_code == 200
    assert load_resp.json()["clock_offsets_applied"]["vpn_auth.csv"] == -120

    assert client.get("/api/cases/scenario_b/overview").status_code == 200
    assert client.get("/api/cases/scenario_b/entities").status_code == 200
    assert client.get("/api/cases/scenario_b/graph").status_code == 200
    assert client.get("/api/cases/scenario_b/findings").status_code == 200

    search_resp = client.get("/api/cases/scenario_b/search", params={"q": "TOK-9942-AX"})
    assert search_resp.status_code == 200
    assert search_resp.json()["total_matches"] >= 4

    report_resp = client.get("/api/cases/scenario_b/report")
    assert report_resp.status_code == 200
    assert report_resp.headers["content-type"] == "application/pdf"
    assert report_resp.content.startswith(b"%PDF-")

    preview_resp = client.get("/api/cases/scenario_b/evidence/vpn_auth.csv")
    assert preview_resp.status_code == 200
    assert preview_resp.json()["line_count"] == 5
    assert preview_resp.json()["lines"][0]["line_number"] == 1

    upload_resp = client.post(
        "/api/evidence/upload",
        files=[("files", ("note.txt", b"[2026-12-09T12:00:00Z] EMP-3301 accessed 198.51.100.99", "text/plain"))],
        data={"title": "Ad-hoc Upload"},
    )
    assert upload_resp.status_code == 200
    uploaded_id = upload_resp.json()["case_id"]
    assert client.get(f"/api/cases/{uploaded_id}/entities").status_code == 200
