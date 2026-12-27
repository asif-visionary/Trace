import assert from 'node:assert/strict';
import test from 'node:test';
import {
  executeRetryAction,
  fetchComparisonMetricsMap,
} from '../src/hooks/investigationHelpers.ts';

test('executeRetryAction refreshes active case when activeCaseId is set', async () => {
  let refreshed = 0;
  let loadedDemo = 0;

  await executeRetryAction(
    'scenario_b',
    async () => {
      refreshed += 1;
    },
    async () => {
      loadedDemo += 1;
    },
  );

  assert.equal(refreshed, 1);
  assert.equal(loadedDemo, 0);
});

test('executeRetryAction falls back to loadDemoEvidence when activeCaseId is null', async () => {
  let refreshed = 0;
  let loadedDemo = 0;

  await executeRetryAction(
    null,
    async () => {
      refreshed += 1;
    },
    async () => {
      loadedDemo += 1;
    },
  );

  assert.equal(refreshed, 0);
  assert.equal(loadedDemo, 1);
});

test('fetchComparisonMetricsMap fetches evaluations independently without reloading demo data', async () => {
  const called: string[] = [];
  const result = await fetchComparisonMetricsMap(
    [{ scenario_id: 'scenario_a' }, { scenario_id: 'scenario_b' }],
    async (id) => {
      called.push(id);
      return {
        case_id: id,
        scenario_id: id,
        ground_truth_available: true,
        entity_precision: 1,
        entity_recall: 1,
        entity_f1: 1,
        relationship_precision: 0.4,
        relationship_recall: 1,
        relationship_f1: 0.57,
        relationship_accuracy: 0.85,
        event_ordering_accuracy: 1,
        avg_processing_time_ms_per_file: 1.2,
        total_processing_time_ms: 6.0,
        evidence_retrieval_pct: 100,
        report_traceability_pct: 100,
        sample_sizes: {
          evidence_files: 5,
          ground_truth_entities: 10,
          extracted_entities: 10,
          ground_truth_relationships: 10,
          ground_truth_ordered_events: 8,
          retrieval_queries: 5,
          findings_and_claims: 32,
        },
        methodology: {},
        details: {},
      };
    },
  );

  assert.deepEqual(called, ['scenario_a', 'scenario_b']);
  assert.equal(result.scenario_a.case_id, 'scenario_a');
  assert.equal(result.scenario_b.case_id, 'scenario_b');
});
