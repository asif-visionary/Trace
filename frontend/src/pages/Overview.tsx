import {
  Activity,
  AlertOctagon,
  ArrowRight,
  Clock,
  FileCheck2,
  FileText,
  FolderOpen,
  MessagesSquare,
  Network,
  Play,
  Search,
  ShieldAlert,
} from 'lucide-react';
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
import { Link } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { StatusBadge } from '../components/common/StatusBadge';
import { RiskPanel } from '../components/dashboard/RiskPanel';
import { StatCard } from '../components/dashboard/StatCard';
import { useInvestigation } from '../hooks/useInvestigation';
import { getCategoryStyle, getSeverityStyle } from '../utils/evidenceGrading';

export function Overview() {
  const {
    scenarios,
    selectedScenarioId,
    scenarioDetail,
    overview,
    entities,
    timeline,
    findings,
    evaluation,
    communications,
    loading,
    processingStatus,
    loadDemoEvidence,
    processEvidence,
  } = useInvestigation();

  const activeScenario = scenarios.find(
    (s) => s.scenario_id === (overview?.scenario_id ?? selectedScenarioId),
  );

  if (loading && !overview) {
    return (
      <LoadingState
        title="Loading Investigation Overview"
        description="Fetching scenario metadata and analyzed case summary..."
      />
    );
  }

  if (!overview) {
    return (
      <div>
        <PageHeader
          title="Investigation Overview"
          subtitle="Select a scenario and load demo evidence or upload custom files."
          actions={
            <button
              type="button"
              onClick={() => void loadDemoEvidence()}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-3.5 py-1.5 text-xs font-medium text-white hover:bg-[#0B4951]"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Load Demo Evidence
            </button>
          }
        />
        <EmptyState
          title="No Investigation Loaded"
          description="Use Load Demo Evidence to ingest the selected synthetic scenario, or upload evidence in the Evidence Vault."
        />
      </div>
    );
  }

  const eventsBySource = overview.evidence_files.map((ef) => {
    const evCount =
      timeline?.events.filter((e) => e.source_file === ef.file_name).length ?? 0;
    return {
      source: ef.file_name,
      records: ef.record_count,
      timelineEvents: evCount,
    };
  });

  const recentEvents = timeline ? timeline.events.slice(-5).reverse() : [];
  const flaggedTimelineCount = timeline
    ? timeline.events.filter(
        (e) =>
          e.severity_grade === 'critical' ||
          e.severity_grade === 'high' ||
          (e.preset_flags ?? []).includes('suspicious-all'),
      ).length
    : 0;
  const topEntities = entities.slice(0, 8);
  const busy =
    processingStatus === 'loading_demo' || processingStatus === 'processing';

  const workflowSteps = [
    {
      step: '1',
      title: 'Check Files',
      metric: `${overview.total_files} file(s)`,
      detail: 'File check passed · CSV, JSON, Email, XML, WhatsApp',
      to: '/evidence',
      icon: FileCheck2,
    },
    {
      step: '2',
      title: 'Communications & Entities',
      metric: `${overview.total_entities} entities`,
      detail: `${communications?.total_messages ?? 0} comms msgs (${communications?.flagged_count ?? 0} flagged)`,
      to: '/communications',
      icon: MessagesSquare,
    },
    {
      step: '3',
      title: 'Correlate Network',
      metric: `${overview.total_relationships} links`,
      detail: 'Click any node to isolate & blur unrelated background',
      to: '/graph',
      icon: Network,
    },
    {
      step: '4',
      title: 'Flagged Timeline',
      metric: `${overview.total_timeline_events} events`,
      detail: `${flaggedTimelineCount} flagged · IST normalized`,
      to: '/timeline?preset=suspicious-all',
      icon: Clock,
    },
    {
      step: '5',
      title: 'Leads & PDF Dossier',
      metric: `${overview.total_findings} findings`,
      detail: `Risk ${overview.overall_risk_score.toFixed(1)}/100 · ${overview.total_evidence_gaps} gap lead(s)`,
      to: '/reports',
      icon: FileText,
    },
  ];

  return (
    <div className="space-y-5">
      <PageHeader
        title={overview.title}
        badge={overview.case_id}
        subtitle={
          activeScenario?.description ??
          scenarioDetail?.description ??
          'Correlated multi-source digital forensics investigation.'
        }
        actions={
          <>
            <Link
              to="/evidence"
              className="inline-flex items-center gap-1.5 rounded border border-[#0F5C66] bg-[#EFF7F8] px-3.5 py-1.5 text-xs font-medium text-[#0B4A52] transition hover:bg-[#E1F1F3]"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Create Custom Investigation
            </Link>
            <button
              type="button"
              disabled={busy}
              onClick={() => void loadDemoEvidence()}
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3.5 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66] hover:text-[#0F5C66] disabled:opacity-50"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Load Demo Evidence
            </button>
            <button
              type="button"
              disabled={busy}
              onClick={() => void processEvidence()}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-3.5 py-1.5 text-xs font-medium text-white transition hover:bg-[#0B4951] disabled:opacity-50"
            >
              <Play className="h-3.5 w-3.5" />
              Process Evidence
            </button>
          </>
        }
      />

      {(overview.total_findings > 0 || overview.total_evidence_gaps > 0) && (
        <section className="rounded-lg border border-[#E5B5B5] border-l-4 border-l-[#9F2D2D] bg-[#FFFDFD] p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded bg-[#FDF2F2] px-2 py-0.5 text-[11px] font-semibold text-[#9F2D2D] uppercase">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Needs Security Attention
                </span>
                <span className="font-mono text-xs font-semibold text-[#1F2428]">
                  Risk Score: {overview.overall_risk_score}/100 ({overview.risk_level})
                </span>
                {overview.primary_suspect && (
                  <span className="rounded-full border border-[#C7D2FE] bg-[#EEF2FF] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#4338CA]">
                    Primary Lead: {overview.primary_suspect.suspect_id}
                  </span>
                )}
              </div>
              <p className="text-[13px] leading-relaxed text-[#3B4046]">
                <strong>{overview.total_findings}</strong> suspicious pattern(s),{' '}
                <strong>{flaggedTimelineCount}</strong> flagged timeline event(s), and{' '}
                <strong>{overview.total_evidence_gaps}</strong> missing record gap(s) need review.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/findings"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#9F2D2D] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#822323]"
              >
                <AlertOctagon className="h-3.5 w-3.5" />
                Review Findings
              </Link>
              <Link
                to="/timeline?preset=suspicious-all"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                Flagged Timeline
              </Link>
              <Link
                to="/graph"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Network className="h-3.5 w-3.5 text-[#0F5C66]" />
                Suspect Graph
              </Link>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="text-sm font-semibold text-[#1F2428]">
              Sequential Investigation Flow
            </h2>
            <p className="text-[11px] text-[#525960]">
              Step-by-step triage path from raw file preservation to court-ready PDF dossier
            </p>
          </div>
          <div className="flex flex-wrap items-center gap-1.5 text-[11px]">
            <Link
              to="/timeline?preset=whatsapp-flagged"
              className="rounded border border-[#B5DFCA] bg-[#ECF8F1] px-2 py-0.5 font-medium text-[#15623E] hover:bg-[#DEF3E8]"
            >
              WhatsApp Flagged
            </Link>
            <Link
              to="/timeline?preset=sms-all"
              className="rounded border border-[#D3C4E8] bg-[#F5F1FA] px-2 py-0.5 font-medium text-[#5B3B8C] hover:bg-[#EBE3F6]"
            >
              SMS History
            </Link>
            <Link
              to="/timeline?preset=email-all"
              className="rounded border border-[#BFCFE8] bg-[#EFF4FB] px-2 py-0.5 font-medium text-[#1D4678] hover:bg-[#E1EBF8]"
            >
              Email Logs
            </Link>
            <Link
              to="/timeline?preset=suspicious-all"
              className="rounded border border-[#E5B5B5] bg-[#FDF1F1] px-2 py-0.5 font-medium text-[#9F2D2D] hover:bg-[#FAE3E3]"
            >
              All Flagged Events ({flaggedTimelineCount})
            </Link>
          </div>
        </div>

        <div className="grid gap-2.5 sm:grid-cols-2 lg:grid-cols-5">
          {workflowSteps.map((item) => {
            const StepIcon = item.icon;
            return (
              <Link
                key={item.step}
                to={item.to}
                className="group flex flex-col justify-between rounded-lg border border-[#E2DFD7] bg-[#FAF9F6] p-3.5 shadow-[0_1px_2px_rgba(15,23,42,0.03)] transition-all duration-150 hover:-translate-y-0.5 hover:border-[#0F5C66] hover:bg-[#EFF7F8]/60 hover:shadow-sm"
              >
                <div>
                  <div className="flex items-center justify-between gap-1.5">
                    <span className="inline-flex h-5 w-5 items-center justify-center rounded-full bg-[#0F5C66] font-mono text-[10px] font-semibold text-white">
                      {item.step}
                    </span>
                    <StepIcon className="h-3.5 w-3.5 text-[#0F5C66]" />
                  </div>
                  <div className="mt-2 text-xs font-semibold text-[#1F2428] group-hover:text-[#0B4A52]">
                    {item.title}
                  </div>
                  <div className="mt-0.5 font-mono text-sm font-semibold text-[#0F5C66]">
                    {item.metric}
                  </div>
                  <p className="mt-1 text-[11px] leading-snug text-[#525960]">
                    {item.detail}
                  </p>
                </div>
                <div className="mt-2 flex items-center gap-1 text-[11px] font-medium text-[#1E4E79]">
                  <span>Open stage</span>
                  <ArrowRight className="h-3 w-3 transition-transform group-hover:translate-x-0.5" />
                </div>
              </Link>
            );
          })}
        </div>
      </section>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        <StatCard
          label="Evidence Files"
          value={overview.total_files}
          detail={`${overview.total_records} parsed records`}
          icon={FileCheck2}
          tone="teal"
        />
        <StatCard
          label="Extracted Entities"
          value={overview.total_entities}
          detail="Normalised & deduplicated"
          icon={Search}
        />
        <StatCard
          label="Relationships"
          value={overview.total_relationships}
          detail="Source-cited edges"
          icon={Network}
        />
        <StatCard
          label="Suspicious Findings"
          value={overview.total_findings}
          detail={`${overview.total_evidence_gaps} evidence gap lead(s)`}
          icon={AlertOctagon}
          tone="red"
        />
        <StatCard
          label="Overall Risk Score"
          value={`${overview.overall_risk_score.toFixed(1)}/100`}
          detail={overview.risk_level}
          icon={ShieldAlert}
          tone={overview.overall_risk_score >= 75 ? 'red' : 'amber'}
        />
        <StatCard
          label="Processing Time"
          value={
            evaluation
              ? `${evaluation.total_processing_time_ms.toFixed(2)} ms`
              : '—'
          }
          detail={
            evaluation
              ? `${evaluation.avg_processing_time_ms_per_file.toFixed(2)} ms/file`
              : 'Measured pipeline latency'
          }
          icon={Activity}
          tone="teal"
        />
      </div>

      <div className="grid gap-5 lg:grid-cols-3">
        <div className="min-w-0 space-y-5 lg:col-span-2">
          {(overview.total_findings > 0 || overview.total_evidence_gaps > 0) && (
        <section className="rounded-lg border border-[#E5B5B5] border-l-4 border-l-[#9F2D2D] bg-[#FFFDFD] p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded bg-[#FDF2F2] px-2 py-0.5 text-[11px] font-semibold text-[#9F2D2D] uppercase">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Needs Security Attention
                </span>
                <span className="font-mono text-xs font-semibold text-[#1F2428]">
                  Risk Score: {overview.overall_risk_score}/100 ({overview.risk_level})
                </span>
                {overview.primary_suspect && (
                  <span className="rounded-full border border-[#C7D2FE] bg-[#EEF2FF] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#4338CA]">
                    Primary Lead: {overview.primary_suspect.suspect_id}
                  </span>
                )}
              </div>
              <p className="text-[13px] leading-relaxed text-[#3B4046]">
                <strong>{overview.total_findings}</strong> suspicious pattern(s),{' '}
                <strong>{flaggedTimelineCount}</strong> flagged timeline event(s), and{' '}
                <strong>{overview.total_evidence_gaps}</strong> missing record gap(s) need review.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/findings"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#9F2D2D] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#822323]"
              >
                <AlertOctagon className="h-3.5 w-3.5" />
                Review Findings
              </Link>
              <Link
                to="/timeline?preset=suspicious-all"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                Flagged Timeline
              </Link>
              <Link
                to="/graph"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Network className="h-3.5 w-3.5 text-[#0F5C66]" />
                Suspect Graph
              </Link>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFECE5] pb-3">
              <div>
                <h2 className="text-sm font-semibold text-[#1F2428]">
                  Event Activity & Record Distribution
                </h2>
                <p className="text-[11px] text-[#525960]">
                  Parsed records vs. timestamped timeline events per ingested evidence source
                </p>
              </div>
              <StatusBadge label={`Status: ${overview.status}`} tone="success" />
            </div>

            <div className="mt-4 h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart
                  data={eventsBySource}
                  margin={{ top: 8, right: 12, left: -12, bottom: 16 }}
                >
                  <CartesianGrid strokeDasharray="3 3" stroke="#EFECE5" />
                  <XAxis
                    dataKey="source"
                    tick={{ fontSize: 10, fill: '#525960' }}
                    interval={0}
                    angle={-15}
                    textAnchor="end"
                    height={46}
                  />
                  <YAxis tick={{ fontSize: 10, fill: '#525960' }} allowDecimals={false} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: '#FFFFFF',
                      borderColor: '#E2DFD7',
                      fontSize: '12px',
                    }}
                  />
                  <Legend wrapperStyle={{ fontSize: '11px' }} />
                  <Bar
                    dataKey="records"
                    name="Parsed Records"
                    fill="#1E4E79"
                    radius={[3, 3, 0, 0]}
                  />
                  <Bar
                    dataKey="timelineEvents"
                    name="Timeline Events"
                    fill="#0F5C66"
                    radius={[3, 3, 0, 0]}
                  />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </section>

          <div className="grid gap-5 md:grid-cols-2">
            {(overview.total_findings > 0 || overview.total_evidence_gaps > 0) && (
        <section className="rounded-lg border border-[#E5B5B5] border-l-4 border-l-[#9F2D2D] bg-[#FFFDFD] p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded bg-[#FDF2F2] px-2 py-0.5 text-[11px] font-semibold text-[#9F2D2D] uppercase">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Needs Security Attention
                </span>
                <span className="font-mono text-xs font-semibold text-[#1F2428]">
                  Risk Score: {overview.overall_risk_score}/100 ({overview.risk_level})
                </span>
                {overview.primary_suspect && (
                  <span className="rounded-full border border-[#C7D2FE] bg-[#EEF2FF] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#4338CA]">
                    Primary Lead: {overview.primary_suspect.suspect_id}
                  </span>
                )}
              </div>
              <p className="text-[13px] leading-relaxed text-[#3B4046]">
                <strong>{overview.total_findings}</strong> suspicious pattern(s),{' '}
                <strong>{flaggedTimelineCount}</strong> flagged timeline event(s), and{' '}
                <strong>{overview.total_evidence_gaps}</strong> missing record gap(s) need review.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/findings"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#9F2D2D] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#822323]"
              >
                <AlertOctagon className="h-3.5 w-3.5" />
                Review Findings
              </Link>
              <Link
                to="/timeline?preset=suspicious-all"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                Flagged Timeline
              </Link>
              <Link
                to="/graph"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Network className="h-3.5 w-3.5 text-[#0F5C66]" />
                Suspect Graph
              </Link>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
              <div className="flex items-center justify-between border-b border-[#EFECE5] pb-2.5">
                <h2 className="text-sm font-semibold text-[#1F2428]">
                  Evidence Source Summary
                </h2>
                <Link
                  to="/evidence"
                  className="text-[11px] font-medium text-[#0F5C66] hover:underline"
                >
                  Open Vault
                </Link>
              </div>
              <div className="mt-3 space-y-2">
                {overview.evidence_files.map((ef) => {
                  const cat = getCategoryStyle(ef.evidence_category);
                  const sev = getSeverityStyle(ef.severity_grade);
                  return (
                    <div
                      key={ef.file_name}
                      className={`flex items-center justify-between rounded border border-[#EFECE5] border-l-3 ${sev.borderLeftClass} bg-[#FAF9F6] px-3 py-2 text-xs`}
                    >
                      <div className="min-w-0">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="truncate font-mono font-medium text-[#1F2428]">
                            {ef.file_name}
                          </span>
                          <span
                            className={`rounded-sm border px-1.5 py-0.2 text-[9px] font-medium ${cat.badgeClass}`}
                          >
                            {cat.shortLabel}
                          </span>
                        </div>
                        <div className="text-[11px] text-[#767D85]">
                          {ef.line_count} lines · {ef.record_count} records ·{' '}
                          {ef.processing_time_ms.toFixed(2)} ms
                        </div>
                      </div>
                      <div className="flex items-center gap-1.5">
                        {ef.clock_offset_seconds !== 0 && (
                          <StatusBadge
                            label={`${ef.clock_offset_seconds}s`}
                            tone="warning"
                          />
                        )}
                        <span
                          className={`rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold uppercase ${sev.badgeClass}`}
                        >
                          {sev.label}
                        </span>
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            {(overview.total_findings > 0 || overview.total_evidence_gaps > 0) && (
        <section className="rounded-lg border border-[#E5B5B5] border-l-4 border-l-[#9F2D2D] bg-[#FFFDFD] p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded bg-[#FDF2F2] px-2 py-0.5 text-[11px] font-semibold text-[#9F2D2D] uppercase">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Needs Security Attention
                </span>
                <span className="font-mono text-xs font-semibold text-[#1F2428]">
                  Risk Score: {overview.overall_risk_score}/100 ({overview.risk_level})
                </span>
                {overview.primary_suspect && (
                  <span className="rounded-full border border-[#C7D2FE] bg-[#EEF2FF] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#4338CA]">
                    Primary Lead: {overview.primary_suspect.suspect_id}
                  </span>
                )}
              </div>
              <p className="text-[13px] leading-relaxed text-[#3B4046]">
                <strong>{overview.total_findings}</strong> suspicious pattern(s),{' '}
                <strong>{flaggedTimelineCount}</strong> flagged timeline event(s), and{' '}
                <strong>{overview.total_evidence_gaps}</strong> missing record gap(s) need review.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/findings"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#9F2D2D] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#822323]"
              >
                <AlertOctagon className="h-3.5 w-3.5" />
                Review Findings
              </Link>
              <Link
                to="/timeline?preset=suspicious-all"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                Flagged Timeline
              </Link>
              <Link
                to="/graph"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Network className="h-3.5 w-3.5 text-[#0F5C66]" />
                Suspect Graph
              </Link>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
              <div className="flex items-center justify-between border-b border-[#EFECE5] pb-2.5">
                <h2 className="text-sm font-semibold text-[#1F2428]">
                  Recent Reconstructed Activity
                </h2>
                <Link
                  to="/timeline"
                  className="text-[11px] font-medium text-[#0F5C66] hover:underline"
                >
                  Full Timeline
                </Link>
              </div>
              <div className="mt-3 space-y-2">
                {recentEvents.map((ev) => {
                  const cat = getCategoryStyle(ev.evidence_category);
                  const sev = getSeverityStyle(ev.severity_grade);
                  return (
                    <div
                      key={ev.event_id}
                      className={`rounded border border-[#EFECE5] border-l-3 ${sev.borderLeftClass} bg-[#FAF9F6] px-3 py-2 text-xs`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <div className="flex flex-wrap items-center gap-1.5">
                          <span className="inline-flex items-center gap-1 font-mono text-[11px] text-[#0F5C66]">
                            <Clock className="h-3 w-3" />
                            {ev.display_timestamp_ist}
                          </span>
                          <span
                            className={`rounded-sm border px-1.5 py-0.2 text-[9px] font-medium ${cat.badgeClass}`}
                          >
                            {cat.shortLabel}
                          </span>
                        </div>
                        <span className="font-mono text-[10px] text-[#767D85]">
                          {ev.source_file}:{ev.line_number}
                        </span>
                      </div>
                      <p className="mt-1 line-clamp-2 text-[11px] text-[#1F2428]">
                        {ev.summary}
                      </p>
                    </div>
                  );
                })}
              </div>
            </section>
          </div>

          {(overview.total_findings > 0 || overview.total_evidence_gaps > 0) && (
        <section className="rounded-lg border border-[#E5B5B5] border-l-4 border-l-[#9F2D2D] bg-[#FFFDFD] p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
          <div className="flex flex-col gap-3 lg:flex-row lg:items-center lg:justify-between">
            <div className="space-y-1">
              <div className="flex flex-wrap items-center gap-2">
                <span className="inline-flex items-center gap-1.5 rounded bg-[#FDF2F2] px-2 py-0.5 text-[11px] font-semibold text-[#9F2D2D] uppercase">
                  <ShieldAlert className="h-3.5 w-3.5" />
                  Needs Security Attention
                </span>
                <span className="font-mono text-xs font-semibold text-[#1F2428]">
                  Risk Score: {overview.overall_risk_score}/100 ({overview.risk_level})
                </span>
                {overview.primary_suspect && (
                  <span className="rounded-full border border-[#C7D2FE] bg-[#EEF2FF] px-2.5 py-0.5 font-mono text-[11px] font-semibold text-[#4338CA]">
                    Primary Lead: {overview.primary_suspect.suspect_id}
                  </span>
                )}
              </div>
              <p className="text-[13px] leading-relaxed text-[#3B4046]">
                <strong>{overview.total_findings}</strong> suspicious pattern(s),{' '}
                <strong>{flaggedTimelineCount}</strong> flagged timeline event(s), and{' '}
                <strong>{overview.total_evidence_gaps}</strong> missing record gap(s) need review.
              </p>
            </div>
            <div className="flex flex-wrap items-center gap-2">
              <Link
                to="/findings"
                className="inline-flex items-center gap-1.5 rounded-md bg-[#9F2D2D] px-3 py-1.5 text-xs font-medium text-white transition hover:bg-[#822323]"
              >
                <AlertOctagon className="h-3.5 w-3.5" />
                Review Findings
              </Link>
              <Link
                to="/timeline?preset=suspicious-all"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                Flagged Timeline
              </Link>
              <Link
                to="/graph"
                className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
              >
                <Network className="h-3.5 w-3.5 text-[#0F5C66]" />
                Suspect Graph
              </Link>
            </div>
          </div>
        </section>
      )}

      <section className="rounded-lg border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
            <div className="flex items-center justify-between border-b border-[#EFECE5] pb-2.5">
              <h2 className="text-sm font-semibold text-[#1F2428]">
                Key Investigation Indicators
              </h2>
              <Link
                to="/entities"
                className="text-[11px] font-medium text-[#0F5C66] hover:underline"
              >
                Explore All ({overview.total_entities})
              </Link>
            </div>
            <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-4">
              {topEntities.map((ent) => (
                <div
                  key={ent.entity_id}
                  className="min-w-0 rounded border border-[#E2DFD7] bg-[#FAF9F6] px-3 py-2 text-xs transition-colors hover:border-[#B8D7DA] hover:bg-[#F5FAFA]"
                >
                  <span className="text-[10px] font-semibold text-[#525960] uppercase">
                    {ent.entity_type}
                  </span>
                  <div
                    className="mt-0.5 truncate font-mono text-xs font-semibold text-[#1F2428]"
                    title={ent.canonical_value}
                  >
                    {ent.canonical_value}
                  </div>
                  <div className="mt-0.5 font-mono text-[10px] text-[#525960]">
                    {ent.occurrences} ref(s) · {ent.source_files.length} file(s)
                  </div>
                </div>
              ))}
            </div>
          </section>
        </div>

        <div className="space-y-4 lg:sticky lg:top-20 lg:self-start">
          {findings && (
            <RiskPanel
              overallRiskScore={findings.overall_risk_score}
              riskLevel={findings.risk_level}
              breakdown={findings.score_breakdown}
              primarySuspect={overview.primary_suspect}
              disclaimer={overview.disclaimer}
            />
          )}

          <section className="rounded-md border border-[#E2DFD7] bg-white p-4 text-xs shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
            <h3 className="font-semibold text-[#1F2428]">Investigation Metadata</h3>
            <dl className="mt-2.5 space-y-1.5 text-[11px]">
              <div className="flex justify-between gap-2">
                <dt className="text-[#767D85]">Case Identifier</dt>
                <dd className="font-mono font-medium text-[#1F2428]">{overview.case_id}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#767D85]">Analyzed (IST)</dt>
                <dd className="font-mono text-[#1F2428]">{overview.created_at_ist}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#767D85]">Analyzed (UTC)</dt>
                <dd className="font-mono text-[#1F2428]">{overview.created_at_utc}</dd>
              </div>
              <div className="flex justify-between gap-2">
                <dt className="text-[#767D85]">Clock Offsets</dt>
                <dd className="font-mono text-[#1F2428]">
                  {Object.entries(overview.clock_offsets_applied)
                    .filter(([, v]) => v !== 0)
                    .map(([k, v]) => `${k}: ${v}s`)
                    .join(', ') || 'None (0s)'}
                </dd>
              </div>
            </dl>
          </section>
        </div>
      </div>
    </div>
  );
}
