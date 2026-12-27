import { Activity, Info, RefreshCw } from 'lucide-react';
import { useEffect, useRef } from 'react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { StatusBadge } from '../components/common/StatusBadge';
import { StatCard } from '../components/dashboard/StatCard';
import { useInvestigation } from '../hooks/useInvestigation';

export function Evaluation() {
  const {
    evaluation,
    scenarioComparison,
    overview,
    loading,
    loadComparisonMetrics,
  } = useInvestigation();

  const requestedComparisonRef = useRef(false);

  useEffect(() => {
    if (
      !requestedComparisonRef.current &&
      Object.keys(scenarioComparison).length < 2
    ) {
      requestedComparisonRef.current = true;
      void loadComparisonMetrics();
    }
  }, [scenarioComparison, loadComparisonMetrics]);

  if (loading && !evaluation) {
    return <LoadingState title="Calculating Ground-Truth Evaluation Metrics" />;
  }

  if (!evaluation) {
    return (
      <div>
        <PageHeader
          title="Performance Evaluation"
          subtitle="Accuracy and speed scores measured from the current case run."
        />
        <EmptyState
          title="No Evaluation Available"
          description="Load a scenario or upload evidence files to inspect runtime performance and traceability."
        />
      </div>
    );
  }

  const evalA = scenarioComparison.scenario_a;
  const evalB = scenarioComparison.scenario_b;

  const comparativeAccuracyData = [
    {
      metric: 'Precision (%)',
      scenarioA: evalA ? Number((evalA.entity_precision * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.entity_precision * 100).toFixed(2)) : 0,
    },
    {
      metric: 'Recall (%)',
      scenarioA: evalA ? Number((evalA.entity_recall * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.entity_recall * 100).toFixed(2)) : 0,
    },
    {
      metric: 'F1-Score (%)',
      scenarioA: evalA ? Number((evalA.entity_f1 * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.entity_f1 * 100).toFixed(2)) : 0,
    },
    {
      metric: 'Rel. Prec (%)',
      scenarioA: evalA ? Number((evalA.relationship_precision * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.relationship_precision * 100).toFixed(2)) : 0,
    },
    {
      metric: 'Rel. Rec (%)',
      scenarioA: evalA ? Number((evalA.relationship_recall * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.relationship_recall * 100).toFixed(2)) : 0,
    },
    {
      metric: 'Rel. Acc (%)',
      scenarioA: evalA ? Number((evalA.relationship_accuracy * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.relationship_accuracy * 100).toFixed(2)) : 0,
    },
    {
      metric: 'Order Acc (%)',
      scenarioA: evalA ? Number((evalA.event_ordering_accuracy * 100).toFixed(2)) : 0,
      scenarioB: evalB ? Number((evalB.event_ordering_accuracy * 100).toFixed(2)) : 0,
    },
    {
      metric: 'Retrieval (%)',
      scenarioA: evalA ? Number(evalA.evidence_retrieval_pct.toFixed(2)) : 0,
      scenarioB: evalB ? Number(evalB.evidence_retrieval_pct.toFixed(2)) : 0,
    },
    {
      metric: 'Traceability (%)',
      scenarioA: evalA ? Number(evalA.report_traceability_pct.toFixed(2)) : 0,
      scenarioB: evalB ? Number(evalB.report_traceability_pct.toFixed(2)) : 0,
    },
  ];

  const latencyComparisonData = [
    {
      scenario: 'Scenario A',
      avgMsPerFile: evalA ? Number(evalA.avg_processing_time_ms_per_file.toFixed(3)) : 0,
      totalMs: evalA ? Number(evalA.total_processing_time_ms.toFixed(3)) : 0,
    },
    {
      scenario: 'Scenario B',
      avgMsPerFile: evalB ? Number(evalB.avg_processing_time_ms_per_file.toFixed(3)) : 0,
      totalMs: evalB ? Number(evalB.total_processing_time_ms.toFixed(3)) : 0,
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Performance Evaluation"
        badge={overview?.case_id}
        subtitle="Live accuracy and speed numbers measured against the expected case answers."
        actions={
          <button
            type="button"
            onClick={() => void loadComparisonMetrics()}
            className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3.5 py-1.5 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Re-measure Scenario A &amp; B
          </button>
        }
      />

      <div className="rounded-xl border border-[#BAE6FD] bg-[#F0F9FF] px-4 py-3 text-xs leading-relaxed text-[#0C4A6E]">
        <div className="flex items-start gap-2.5">
          <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#0369A1]" />
          <span>
            <strong>Synthetic Benchmark Distinction:</strong> Metrics shown below are computed directly by the backend from the active case’s labelled synthetic <code>ground_truth.json</code> and actual <code>perf_counter_ns()</code> timings. Real-world forensic accuracy depends on unstandardized log diversity, noise, and missing telemetry.
          </span>
        </div>
      </div>

      {!evaluation.ground_truth_available && (
        <div className="rounded-md border border-[#C9D8E8] bg-[#F2F6FA] px-4 py-2.5 text-xs text-[#1E4E79]">
          Active case <code className="font-mono">{evaluation.case_id}</code> is an uploaded ad-hoc case without a <code>ground_truth.json</code> file. Operational latency and source traceability are measured below; comparative Scenario A &amp; B charts reflect the built-in synthetic benchmarks.
        </div>
      )}

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
        <StatCard
          label="Entity Precision"
          value={
            evaluation.ground_truth_available
              ? `${(evaluation.entity_precision * 100).toFixed(2)}%`
              : 'N/A'
          }
          detail={`Ratio: ${evaluation.entity_precision.toFixed(4)}`}
          tone="teal"
        />
        <StatCard
          label="Entity Recall"
          value={
            evaluation.ground_truth_available
              ? `${(evaluation.entity_recall * 100).toFixed(2)}%`
              : 'N/A'
          }
          detail={`Ratio: ${evaluation.entity_recall.toFixed(4)}`}
          tone="teal"
        />
        <StatCard
          label="Entity F1-Score"
          value={
            evaluation.ground_truth_available
              ? `${(evaluation.entity_f1 * 100).toFixed(2)}%`
              : 'N/A'
          }
          detail={`Ratio: ${evaluation.entity_f1.toFixed(4)}`}
          tone="teal"
        />
        <StatCard
          label="Relationship Accuracy"
          value={
            evaluation.ground_truth_available
              ? `${(evaluation.relationship_accuracy * 100).toFixed(2)}%`
              : 'N/A'
          }
          detail={
            evaluation.ground_truth_available
              ? `P ${(evaluation.relationship_precision * 100).toFixed(1)}% · R ${(evaluation.relationship_recall * 100).toFixed(1)}% · F1 ${(evaluation.relationship_f1 * 100).toFixed(1)}%`
              : `${evaluation.sample_sizes.ground_truth_relationships} expected edges`
          }
        />
        <StatCard
          label="Timeline Ordering Accuracy"
          value={
            evaluation.ground_truth_available
              ? `${(evaluation.event_ordering_accuracy * 100).toFixed(2)}%`
              : 'N/A'
          }
          detail={`${evaluation.sample_sizes.ground_truth_ordered_events} ordered events`}
        />
        <StatCard
          label="Avg Time / File"
          value={`${evaluation.avg_processing_time_ms_per_file.toFixed(3)} ms`}
          detail={`Total: ${evaluation.total_processing_time_ms.toFixed(3)} ms`}
          icon={Activity}
          tone="amber"
        />
        <StatCard
          label="Evidence Retrieval"
          value={
            evaluation.ground_truth_available
              ? `${evaluation.evidence_retrieval_pct.toFixed(2)}%`
              : 'N/A'
          }
          detail={`${evaluation.sample_sizes.retrieval_queries} benchmark queries`}
        />
        <StatCard
          label="Report Traceability"
          value={`${evaluation.report_traceability_pct.toFixed(2)}%`}
          detail={`${evaluation.sample_sizes.findings_and_claims} cited claims/edges`}
          tone="teal"
        />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <section className="min-w-0 rounded-md border border-[#E2DFD7] bg-white p-4 lg:col-span-2">
          <div className="flex items-center justify-between border-b border-[#EFECE5] pb-3">
            <div>
              <h2 className="text-sm font-semibold text-[#1F2428]">
                Comparative Accuracy: Scenario A vs. Scenario B
              </h2>
              <p className="text-[11px] text-[#525960]">
                Live backend metrics comparing Phishing &amp; UPI Fraud vs. Insider Data Theft
              </p>
            </div>
            <StatusBadge label="Measured Live" tone="teal" />
          </div>

          <div className="mt-4 h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={comparativeAccuracyData}
                margin={{ top: 10, right: 16, left: -8, bottom: 18 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" />
                <XAxis
                  dataKey="metric"
                  tick={{ fontSize: 10, fill: '#525960' }}
                  interval={0}
                  angle={-18}
                  textAnchor="end"
                  height={50}
                />
                <YAxis domain={[0, 105]} tick={{ fontSize: 10, fill: '#525960' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#E2DFD7',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar
                  dataKey="scenarioA"
                  name="Scenario A (Phishing & UPI)"
                  fill="#0F5C66"
                  radius={[3, 3, 0, 0]}
                />
                <Bar
                  dataKey="scenarioB"
                  name="Scenario B (Insider Theft)"
                  fill="#1E4E79"
                  radius={[3, 3, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>

        <section className="rounded-md border border-[#E2DFD7] bg-white p-4">
          <div className="border-b border-[#EFECE5] pb-3">
            <h2 className="text-sm font-semibold text-[#1F2428]">
              Measured Processing Latency (ms)
            </h2>
            <p className="text-[11px] text-[#525960]">
              Wall-clock execution time measured via perf_counter_ns()
            </p>
          </div>

          <div className="mt-4 h-80 w-full">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart
                data={latencyComparisonData}
                margin={{ top: 10, right: 12, left: -10, bottom: 8 }}
              >
                <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" />
                <XAxis dataKey="scenario" tick={{ fontSize: 11, fill: '#525960' }} />
                <YAxis tick={{ fontSize: 10, fill: '#525960' }} />
                <Tooltip
                  contentStyle={{
                    backgroundColor: '#FFFFFF',
                    borderColor: '#E2DFD7',
                    fontSize: '12px',
                  }}
                />
                <Legend wrapperStyle={{ fontSize: '11px' }} />
                <Bar
                  dataKey="avgMsPerFile"
                  name="Avg ms / file"
                  fill="#A86408"
                  radius={[3, 3, 0, 0]}
                />
                <Bar
                  dataKey="totalMs"
                  name="Total ms"
                  fill="#525960"
                  radius={[3, 3, 0, 0]}
                />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </section>
      </div>

      <div className="grid gap-5 lg:grid-cols-2">
        <section className="rounded-md border border-[#E2DFD7] bg-white p-4">
          <h2 className="border-b border-[#EFECE5] pb-2.5 text-sm font-semibold text-[#1F2428]">
            Dataset Sample Sizes ({evaluation.case_id})
          </h2>
          <dl className="mt-3 grid grid-cols-2 gap-3 text-xs">
            <div className="rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5">
              <dt className="text-[10px] text-[#767D85] uppercase">Evidence Files</dt>
              <dd className="mt-0.5 font-mono text-sm font-semibold text-[#1F2428]">
                {evaluation.sample_sizes.evidence_files}
              </dd>
            </div>
            <div className="rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5">
              <dt className="text-[10px] text-[#767D85] uppercase">
                Ground-Truth / Extracted Entities
              </dt>
              <dd className="mt-0.5 font-mono text-sm font-semibold text-[#1F2428]">
                {evaluation.sample_sizes.ground_truth_entities} /{' '}
                {evaluation.sample_sizes.extracted_entities}
              </dd>
            </div>
            <div className="rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5">
              <dt className="text-[10px] text-[#767D85] uppercase">
                Expected Relationships
              </dt>
              <dd className="mt-0.5 font-mono text-sm font-semibold text-[#1F2428]">
                {evaluation.sample_sizes.ground_truth_relationships}
              </dd>
            </div>
            <div className="rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5">
              <dt className="text-[10px] text-[#767D85] uppercase">
                Ordered Events / Retrieval Queries
              </dt>
              <dd className="mt-0.5 font-mono text-sm font-semibold text-[#1F2428]">
                {evaluation.sample_sizes.ground_truth_ordered_events} /{' '}
                {evaluation.sample_sizes.retrieval_queries}
              </dd>
            </div>
            <div className="col-span-2 rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5">
              <dt className="text-[10px] text-[#767D85] uppercase">
                Verified Findings &amp; Graph Claims
              </dt>
              <dd className="mt-0.5 font-mono text-sm font-semibold text-[#0F5C66]">
                {evaluation.sample_sizes.findings_and_claims}
              </dd>
            </div>
          </dl>
        </section>

        <section className="rounded-md border border-[#E2DFD7] bg-white p-4">
          <h2 className="border-b border-[#EFECE5] pb-2.5 text-sm font-semibold text-[#1F2428]">
            Metric Definitions &amp; Measurement Methodology
          </h2>
          <dl className="mt-3 space-y-2.5 text-xs">
            {Object.entries(evaluation.methodology).map(([key, desc]) => (
              <div key={key} className="border-b border-[#F2EFE8] pb-2 last:border-b-0">
                <dt className="font-mono text-[11px] font-semibold text-[#1E4E79]">
                  {key}
                </dt>
                <dd className="mt-0.5 text-[11px] leading-relaxed text-[#525960]">
                  {desc}
                </dd>
              </div>
            ))}
          </dl>
        </section>
      </div>
    </div>
  );
}
