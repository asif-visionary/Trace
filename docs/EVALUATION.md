# Trace Evaluation Methodology & Observed Results

## 1. Measurement Methodology
All evaluation metrics are calculated dynamically at runtime in `backend/app/services/evaluation.py` against each scenario's `ground_truth.json`—never hardcoded:
- **Entity Precision, Recall, F1**: Exact set comparison of `(entity_type, canonical_value)` tuples produced by `normalisation.py` against `expected_entities`.
- **Relationship Precision, Recall, F1**: Exact undirected entity-pair comparison of predicted graph edges `P` against `expected_relationships` `G` (`TP = |P ∩ G|`, `FP = |P − G|`, `FN = |G − P|`).
- **Relationship Accuracy (Candidate Universe)**: Binary classification accuracy `(TP + TN) / C(N, 2)` over all unordered distinct entity pairs `C(N, 2)` where `N` is the union of extracted and ground-truth entity labels.
- **Event Ordering Accuracy**: Pairwise chronological concordance across all ordered pairs in `expected_event_order` inside the drift-corrected UTC timeline.
- **Average Processing Time per File**: Wall-clock pipeline duration measured with `time.perf_counter_ns()` divided by the number of ingested evidence files.
- **Evidence Retrieval Percentage**: Percentage of `retrieval_queries` where `retrieval.search_evidence()` returns the expected `(file_name, line_number)`.
- **Report Traceability Percentage**: Percentage of findings, evidence gaps, and graph edges where every `SourceReference` resolves to an existing ingested file with `1 <= line_number <= line_end <= file line_count`.

## 2. Observed Results (Measured via `pipeline.analyze_scenario`)

### Scenario A: Phishing and UPI Fraud (`scenario_a`)
- **Sample Sizes**: 5 evidence files (19 parsed records), 27 ground-truth entities, 10 expected focal relationships (33 structured edges predicted across 351 candidate pairs), 8 ordered ground-truth events, 5 retrieval queries, 38 traceable claims (4 findings + 1 gap + 33 edges).
- **Entity Precision / Recall / F1**: `1.0000` / `1.0000` / `1.0000` (27/27)
- **Relationship Precision / Recall / F1**: `0.3030` (`10/33`) / `1.0000` (`10/10`) / `0.4651` (`TP=10, FP=23, FN=0`)
- **Relationship Accuracy (Candidate Universe)**: `0.9345` (`(10 + 318) / 351`)
- **Event Ordering Accuracy**: `1.0000` (28/28 concordant pairs)
- **Evidence Retrieval**: `100.00%` (5/5)
- **Report Traceability**: `100.00%` (38/38)
- **Measured Processing Speed**: `8.729 ms` total (`1.746 ms/file`; varies slightly with host load).

### Scenario B: After-Hours Insider Data Theft & Account Takeover (`scenario_b`)
- **Sample Sizes**: 5 evidence files (14 parsed records), 10 ground-truth entities, 10 expected focal relationships (11 structured edges predicted across 45 candidate pairs), 8 ordered ground-truth events, 5 retrieval queries, 17 traceable claims (5 findings + 1 gap + 11 edges).
- **Entity Precision / Recall / F1**: `1.0000` / `1.0000` / `1.0000` (10/10)
- **Relationship Precision / Recall / F1**: `0.9091` (`10/11`) / `1.0000` (`10/10`) / `0.9524` (`TP=10, FP=1, FN=0`)
- **Relationship Accuracy (Candidate Universe)**: `0.9778` (`(10 + 34) / 45`)
- **Event Ordering Accuracy**: `1.0000` (28/28 concordant pairs, confirming `-120s` VPN drift correction; drops to `0.9286` without `-120s` offset)
- **Evidence Retrieval**: `100.00%` (5/5)
- **Report Traceability**: `100.00%` (17/17)
- **Measured Processing Speed**: `4.152 ms` total (`0.830 ms/file`; varies slightly with host load).
