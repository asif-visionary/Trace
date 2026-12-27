import type { EvaluationMetrics, ScenarioSummary } from '../types';

/**
 * Resolve which retry handler should execute when recovering from an error state.
 * Refreshes the active case when one exists; otherwise falls back to loading the demo scenario.
 */
export async function executeRetryAction(
  activeCaseId: string | null,
  refreshActiveCase: () => Promise<void>,
  loadDemoEvidence: () => Promise<void>,
): Promise<void> {
  if (activeCaseId) {
    await refreshActiveCase();
  } else {
    await loadDemoEvidence();
  }
}

/**
 * Fetch evaluation metrics for each scenario independently without triggering
 * loadDemoScenario(), preserving any custom clock-offset overrides or active uploads.
 */
export async function fetchComparisonMetricsMap(
  scenarios: Pick<ScenarioSummary, 'scenario_id'>[],
  getEvaluation: (scenarioId: string) => Promise<EvaluationMetrics>,
): Promise<Record<string, EvaluationMetrics>> {
  const entries = await Promise.all(
    scenarios.map(async (s) => {
      const metrics = await getEvaluation(s.scenario_id);
      return [s.scenario_id, metrics] as const;
    }),
  );
  return Object.fromEntries(entries);
}
