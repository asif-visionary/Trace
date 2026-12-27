"""Ground-truth evaluation metrics calculated from actual pipeline outputs and measured timings."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from app.schemas.investigation import (
    EvaluationMetrics,
    EvaluationSampleSizes,
    ExtractedEntity,
    ExtractedOccurrence,
    Finding,
    GraphResponse,
    TimelineEvent,
)
from app.services.ingestion import IngestedFile
from app.services.retrieval import search_evidence


def load_ground_truth(scenario_dir: Path) -> dict[str, Any] | None:
    """Load ground_truth.json from a scenario directory if present."""
    gt_path = scenario_dir / "ground_truth.json"
    if not gt_path.exists():
        return None
    return json.loads(gt_path.read_text(encoding="utf-8"))


def verify_traceability(
    ingested_files: list[IngestedFile],
    findings: list[Finding],
    evidence_gaps: list[Finding],
    graph: GraphResponse,
) -> tuple[int, int, float]:
    """
    Verify that every finding, evidence gap, and graph edge cites at least one valid
    SourceReference where:
      1. The source file exists among ingested files.
      2. 1 <= line_number <= actual file line_count.
      3. line_end >= line_number and line_end <= actual file line_count.
    """
    line_bounds: dict[str, int] = {
        f.info.file_name: f.info.line_count for f in ingested_files
    }

    items: list[list[Any]] = []
    for f in findings + evidence_gaps:
        items.append(f.source_refs)
    for e in graph.edges:
        items.append(e.source_refs)

    total = len(items)
    if total == 0:
        return 0, 0, 100.0

    verified = 0
    for refs in items:
        if refs and all(
            r.file_name in line_bounds
            and line_bounds[r.file_name] >= 1
            and 1 <= r.line_number <= line_bounds[r.file_name]
            and r.line_number <= r.line_end <= line_bounds[r.file_name]
            for r in refs
        ):
            verified += 1

    pct = round((verified / total) * 100.0, 2)
    return total, verified, pct


def evaluate_case(
    case_id: str,
    scenario_id: str | None,
    ground_truth: dict[str, Any] | None,
    ingested_files: list[IngestedFile],
    entities: list[ExtractedEntity],
    occurrences: list[ExtractedOccurrence],
    graph: GraphResponse,
    timeline_events: list[TimelineEvent],
    findings: list[Finding],
    evidence_gaps: list[Finding],
    total_processing_time_ms: float,
) -> EvaluationMetrics:
    """
    Compute actual entity precision/recall/F1, relationship precision/recall/F1 and
    candidate-universe relationship accuracy, event ordering accuracy, average processing
    time per file, evidence retrieval percentage, and report traceability.
    """
    file_count = max(1, len(ingested_files))
    avg_time_ms = round(total_processing_time_ms / file_count, 3)

    total_traceable, verified_traceable, traceability_pct = verify_traceability(
        ingested_files, findings, evidence_gaps, graph
    )

    if not ground_truth:
        return EvaluationMetrics(
            case_id=case_id,
            scenario_id=scenario_id,
            ground_truth_available=False,
            avg_processing_time_ms_per_file=avg_time_ms,
            total_processing_time_ms=round(total_processing_time_ms, 3),
            report_traceability_pct=traceability_pct,
            sample_sizes=EvaluationSampleSizes(
                evidence_files=len(ingested_files),
                ground_truth_entities=0,
                extracted_entities=len(entities),
                ground_truth_relationships=0,
                ground_truth_ordered_events=0,
                retrieval_queries=0,
                findings_and_claims=total_traceable,
            ),
            methodology={
                "note": "No ground_truth.json available for custom uploaded case; computed processing latency and traceability only.",
            },
        )

    # 1. Entity Precision, Recall, F1
    expected_entity_set: set[tuple[str, str]] = {
        (item["entity_type"], item["value"])
        for item in ground_truth.get("expected_entities", [])
    }
    extracted_entity_set: set[tuple[str, str]] = {
        (ent.entity_type, ent.canonical_value) for ent in entities
    }

    true_positives = expected_entity_set & extracted_entity_set
    false_positives = extracted_entity_set - expected_entity_set
    false_negatives = expected_entity_set - extracted_entity_set

    precision = len(true_positives) / len(extracted_entity_set) if extracted_entity_set else 0.0
    recall = len(true_positives) / len(expected_entity_set) if expected_entity_set else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) > 0 else 0.0

    # 2. Relationship Precision, Recall, F1, and Candidate-Universe Accuracy
    node_label_by_id = {n.id: n.label for n in graph.nodes}
    predicted_pairs: set[tuple[str, str]] = set()
    for edge in graph.edges:
        u = node_label_by_id.get(edge.source, edge.source)
        v = node_label_by_id.get(edge.target, edge.target)
        if u != v:
            predicted_pairs.add((min(u, v), max(u, v)))

    expected_rels = ground_truth.get("expected_relationships", [])
    expected_pairs: set[tuple[str, str]] = {
        (min(rel["source"], rel["target"]), max(rel["source"], rel["target"]))
        for rel in expected_rels
        if rel["source"] != rel["target"]
    }

    rel_tp = predicted_pairs & expected_pairs
    rel_fp = predicted_pairs - expected_pairs
    rel_fn = expected_pairs - predicted_pairs

    rel_precision = len(rel_tp) / len(predicted_pairs) if predicted_pairs else 0.0
    rel_recall = len(rel_tp) / len(expected_pairs) if expected_pairs else 0.0
    rel_f1 = (
        (2 * rel_precision * rel_recall / (rel_precision + rel_recall))
        if (rel_precision + rel_recall) > 0
        else 0.0
    )

    # Candidate universe: all unordered distinct entity pairs over (extracted entities U expected entities)
    entity_universe: set[str] = {n.label for n in graph.nodes} | {
        v for _, v in expected_entity_set
    }
    for u, v in expected_pairs | predicted_pairs:
        entity_universe.add(u)
        entity_universe.add(v)
    n_entities = len(entity_universe)
    total_candidate_pairs = (n_entities * (n_entities - 1)) // 2

    if total_candidate_pairs > 0:
        rel_tn = max(0, total_candidate_pairs - len(rel_tp) - len(rel_fp) - len(rel_fn))
        rel_accuracy = (len(rel_tp) + rel_tn) / total_candidate_pairs
    else:
        rel_tn = 0
        rel_accuracy = 1.0 if not expected_pairs and not predicted_pairs else 0.0

    # 3. Event ordering accuracy (pairwise concordance across reconstructed timeline)
    expected_order = ground_truth.get("expected_event_order", [])
    timeline_pos: dict[tuple[str, int], int] = {}
    for pos, ev in enumerate(timeline_events):
        key = (ev.source_file, ev.line_number)
        if key not in timeline_pos:
            timeline_pos[key] = pos

    positions: list[int | None] = [
        timeline_pos.get((item["source_file"], int(item["line_number"])))
        for item in expected_order
    ]

    concordant_pairs = 0
    total_pairs = 0
    for i in range(len(positions)):
        for j in range(i + 1, len(positions)):
            total_pairs += 1
            pi, pj = positions[i], positions[j]
            if pi is not None and pj is not None and pi < pj:
                concordant_pairs += 1
    ordering_accuracy = (concordant_pairs / total_pairs) if total_pairs > 0 else 0.0

    # 4. Evidence retrieval percentage
    queries = ground_truth.get("retrieval_queries", [])
    retrieved_hits = 0
    for q in queries:
        res = search_evidence(case_id, ingested_files, occurrences, q["query"], limit=25)
        if any(
            m.file_name == q["expected_file"] and m.line_number == int(q["expected_line"])
            for m in res.matches
        ):
            retrieved_hits += 1
    retrieval_pct = (retrieved_hits / len(queries)) * 100.0 if queries else 0.0

    return EvaluationMetrics(
        case_id=case_id,
        scenario_id=scenario_id,
        ground_truth_available=True,
        entity_precision=round(precision, 4),
        entity_recall=round(recall, 4),
        entity_f1=round(f1, 4),
        relationship_precision=round(rel_precision, 4),
        relationship_recall=round(rel_recall, 4),
        relationship_f1=round(rel_f1, 4),
        relationship_accuracy=round(rel_accuracy, 4),
        event_ordering_accuracy=round(ordering_accuracy, 4),
        avg_processing_time_ms_per_file=avg_time_ms,
        total_processing_time_ms=round(total_processing_time_ms, 3),
        evidence_retrieval_pct=round(retrieval_pct, 2),
        report_traceability_pct=traceability_pct,
        sample_sizes=EvaluationSampleSizes(
            evidence_files=len(ingested_files),
            ground_truth_entities=len(expected_entity_set),
            extracted_entities=len(extracted_entity_set),
            ground_truth_relationships=len(expected_pairs),
            ground_truth_ordered_events=len(expected_order),
            retrieval_queries=len(queries),
            findings_and_claims=total_traceable,
        ),
        methodology={
            "entity_metrics": "Exact canonical (entity_type, value) set comparison against ground_truth.json.",
            "relationship_precision_recall_f1": "Exact undirected entity-pair comparison of predicted graph edges (P) against ground_truth expected_relationships (G): TP=|P∩G|, FP=|P−G|, FN=|G−P|.",
            "relationship_accuracy": "Binary classification accuracy (TP+TN)/(TP+FP+FN+TN) over the unordered entity-pair candidate universe C(N, 2) where N is the union of extracted and ground-truth entity labels.",
            "event_ordering_accuracy": "Pairwise chronological concordance of expected ground-truth events in the clock-corrected UTC timeline.",
            "processing_time": "Wall-clock execution measured via time.perf_counter_ns() across the full ingestion-to-detection pipeline divided by file count.",
            "evidence_retrieval": "Percentage of ground-truth keyword queries returning the exact expected (file_name, line_number).",
            "report_traceability": "Percentage of findings, evidence gaps, and graph edges where every SourceReference resolves to an existing ingested file with 1 <= line_number <= line_end <= file line_count.",
        },
        details={
            "true_positive_entities": len(true_positives),
            "false_positive_entities": sorted(f"{t}:{v}" for t, v in false_positives),
            "false_negative_entities": sorted(f"{t}:{v}" for t, v in false_negatives),
            "relationship_tp": len(rel_tp),
            "relationship_fp": len(rel_fp),
            "relationship_fn": len(rel_fn),
            "relationship_tn": rel_tn,
            "predicted_relationships": len(predicted_pairs),
            "candidate_relationship_universe": total_candidate_pairs,
            "concordant_event_pairs": concordant_pairs,
            "total_event_pairs": total_pairs,
            "retrieval_hits": retrieved_hits,
            "verified_traceable_items": verified_traceable,
            "total_traceable_items": total_traceable,
        },
    )
