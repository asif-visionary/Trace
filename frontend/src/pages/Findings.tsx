import {
  AlertTriangle,
  ChevronDown,
  ChevronUp,
  FileCode2,
  GlobeLock,
  Loader2,
  Search,
  ShieldCheck,
  Sparkles,
} from 'lucide-react';
import { useMemo, useState } from 'react';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { StatusBadge } from '../components/common/StatusBadge';
import { EvidencePreview } from '../components/evidence/EvidencePreview';
import { useInvestigation } from '../hooks/useInvestigation';
import { api } from '../services/api';
import type { AISummaryResponse, Finding, ThreatIntelResponse } from '../types';

const SEVERITY_ORDER: Record<string, number> = {
  critical: 0,
  high: 1,
  medium: 2,
  informational: 3,
  low: 4,
};

function normalizeSeverityBucket(severity: string): string {
  const s = severity.trim().toLowerCase();
  if (s === 'low' || s === 'info') return 'informational';
  return s;
}

export function Findings() {
  const { activeCaseId, findings, overview, loading } = useInvestigation();
  const [severityFilter, setSeverityFilter] = useState<string>('all');
  const [kindFilter, setKindFilter] = useState<'all' | 'findings' | 'gaps'>('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [expandedIds, setExpandedIds] = useState<Set<string>>(new Set());
  const [intelResult, setIntelResult] = useState<ThreatIntelResponse | null>(null);
  const [enriching, setEnriching] = useState(false);
  const [aiResult, setAiResult] = useState<AISummaryResponse | null>(null);
  const [draftingAi, setDraftingAi] = useState(false);
  const [previewTarget, setPreviewTarget] = useState<{
    fileName: string;
    lineNumber: number;
  } | null>(null);

  async function handleRunThreatIntel() {
    if (!activeCaseId) return;
    setEnriching(true);
    try {
      const res = await api.enrichCaseIndicators(activeCaseId);
      setIntelResult(res);
    } finally {
      setEnriching(false);
    }
  }

  async function handleDraftAiSummary() {
    if (!activeCaseId) return;
    setDraftingAi(true);
    try {
      const res = await api.draftAiSummary(activeCaseId);
      setAiResult(res);
    } finally {
      setDraftingAi(false);
    }
  }

  const combined = useMemo(() => {
    if (!findings) return [];
    const items: Finding[] = [...findings.findings, ...findings.evidence_gaps];
    return items.sort(
      (a, b) =>
        (SEVERITY_ORDER[normalizeSeverityBucket(a.severity)] ?? 9) -
        (SEVERITY_ORDER[normalizeSeverityBucket(b.severity)] ?? 9),
    );
  }, [findings]);

  const counts = useMemo(() => {
    const out = { critical: 0, high: 0, medium: 0, informational: 0, gaps: 0 };
    for (const item of combined) {
      const bucket = normalizeSeverityBucket(item.severity);
      if (bucket === 'critical') out.critical += 1;
      else if (bucket === 'high') out.high += 1;
      else if (bucket === 'medium') out.medium += 1;
      else out.informational += 1;
      if (item.is_gap) out.gaps += 1;
    }
    return out;
  }, [combined]);

  const filtered = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    return combined.filter((item) => {
      if (kindFilter === 'findings' && item.is_gap) return false;
      if (kindFilter === 'gaps' && !item.is_gap) return false;
      if (
        severityFilter !== 'all' &&
        normalizeSeverityBucket(item.severity) !== severityFilter
      ) {
        return false;
      }
      if (q) {
        const hay = [
          item.finding_id,
          item.title,
          item.description,
          item.rule_id,
          item.category,
          item.severity,
          `${item.risk_contribution} pts`,
          ...item.source_refs.map((r) => `${r.file_name}:${r.line_number} ${r.snippet}`),
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [combined, kindFilter, severityFilter, searchQuery]);

  function toggleExpand(id: string) {
    setExpandedIds((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  if (loading && !findings) {
    return <LoadingState title="Checking Case Findings" />;
  }

  if (!findings || combined.length === 0) {
    return (
      <div>
        <PageHeader
          title="Findings &amp; Evidence Gaps"
          subtitle="Suspicious patterns and missing records found in the evidence for review."
        />
        <EmptyState
          title="No Findings Generated"
          description="Load a scenario or upload evidence files to execute suspicious-pattern and gap detection."
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Findings & Evidence Gaps"
        badge={overview?.case_id}
        subtitle="Suspicious patterns and missing records found in this case, each linked to its original file lines."
        actions={
          <div className="flex flex-wrap items-center gap-2">
            <button
              type="button"
              disabled={!activeCaseId || enriching}
              onClick={() => void handleRunThreatIntel()}
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66] disabled:opacity-50"
            >
              {enriching ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <GlobeLock className="h-3.5 w-3.5 text-[#0F5C66]" />}
              Enrich Public IPs (Layer 3)
            </button>
            <button
              type="button"
              disabled={!activeCaseId || draftingAi}
              onClick={() => void handleDraftAiSummary()}
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#1E4E79] disabled:opacity-50"
            >
              {draftingAi ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Sparkles className="h-3.5 w-3.5 text-[#1E4E79]" />}
              Advisory AI Briefing (Layer 4)
            </button>
          </div>
        }
      />

      {intelResult && (
        <section className="rounded-md border border-[#E2DFD7] bg-white p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#EFECE5] pb-2">
            <span className="font-semibold text-[#1F2428]">
              Layer 3 Optional Threat Intelligence ({intelResult.providers_configured.join(', ') || 'Local RFC check'})
            </span>
            <span className="font-mono text-[11px] text-[#525960]">
              Public queried: {intelResult.public_queried} · Reserved/Offline skipped: {intelResult.reserved_skipped}
            </span>
          </div>
          <div className="mt-2 grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
            {intelResult.items.map((item) => (
              <div key={item.indicator} className="rounded border border-[#E2DFD7] bg-[#FAF9F6] p-2.5">
                <div className="flex items-center justify-between">
                  <code className="font-mono font-semibold text-[#1F2428]">{item.indicator}</code>
                  <StatusBadge label={item.status} tone={item.abuse_confidence_score && item.abuse_confidence_score >= 50 ? 'critical' : 'neutral'} />
                </div>
                <p className="mt-1 text-[11px] text-[#525960]">{item.notes}</p>
                {(item.asn || item.country || item.abuse_confidence_score !== null) && (
                  <p className="mt-1 font-mono text-[10px] text-[#0F5C66]">
                    {[item.country, item.asn, item.as_name, item.abuse_confidence_score !== null ? `Abuse ${item.abuse_confidence_score}%` : null]
                      .filter(Boolean)
                      .join(' · ')}
                  </p>
                )}
              </div>
            ))}
          </div>
        </section>
      )}

      {aiResult && (
        <section className="rounded-md border border-[#C9D8E8] bg-[#F8FAFC] p-4 text-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-[#D8E1EC] pb-2">
            <span className="font-semibold text-[#1E4E79]">
              Layer 4 {aiResult.provider} {aiResult.model ? `(${aiResult.model})` : ''}
            </span>
            <StatusBadge label={aiResult.available ? 'Advisory Generated' : 'Unavailable'} tone={aiResult.available ? 'teal' : 'neutral'} />
          </div>
          <pre className="mt-2 whitespace-pre-wrap font-sans text-xs leading-relaxed text-[#1F2428]">
            {aiResult.summary_markdown}
          </pre>
          <p className="mt-2 border-t border-[#D8E1EC] pt-2 text-[11px] text-[#525960]">
            {aiResult.disclaimer}
          </p>
        </section>
      )}

      <div className="rounded-md border border-[#C9D8E8] bg-[#F2F6FA] px-4 py-3 text-xs text-[#1E4E79]">
        <div className="flex items-start gap-2">
          <ShieldCheck className="mt-0.5 h-4 w-4 shrink-0" />
          <span>
            <strong>Review Note:</strong> Automated findings and missing-record alerts highlight unusual activity for human review. They are leads to investigate, not proof of wrongdoing.
          </span>
        </div>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5">
        {(
          [
            ['critical', 'Critical', counts.critical, 'border-l-[#9F2D2D]'],
            ['high', 'High', counts.high, 'border-l-[#4338CA]'],
            ['medium', 'Medium', counts.medium, 'border-l-[#1E4E79]'],
            ['informational', 'Informational', counts.informational, 'border-l-[#525960]'],
          ] as const
        ).map(([key, label, count, border]) => (
          <button
            key={key}
            type="button"
            onClick={() =>
              setSeverityFilter((prev) => (prev === key ? 'all' : key))
            }
            className={`rounded-md border border-[#E2DFD7] border-l-3 ${border} bg-white px-3.5 py-2.5 text-left transition ${
              severityFilter === key ? 'ring-2 ring-[#0F5C66]' : 'hover:bg-[#FAF9F6]'
            }`}
          >
            <div className="text-[11px] font-medium text-[#767D85] uppercase">
              {label}
            </div>
            <div className="mt-1 font-mono text-lg font-semibold text-[#1F2428]">
              {count}
            </div>
          </button>
        ))}

        <button
          type="button"
          onClick={() =>
            setKindFilter((prev) => (prev === 'gaps' ? 'all' : 'gaps'))
          }
          className={`rounded-md border border-[#E2DFD7] border-l-3 border-l-[#A86408] bg-white px-3.5 py-2.5 text-left transition ${
            kindFilter === 'gaps' ? 'ring-2 ring-[#0F5C66]' : 'hover:bg-[#FAF9F6]'
          }`}
        >
          <div className="text-[11px] font-medium text-[#767D85] uppercase">
            Evidence Gap Leads
          </div>
          <div className="mt-1 font-mono text-lg font-semibold text-[#A86408]">
            {counts.gaps}
          </div>
        </button>
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3 rounded-md border border-[#E2DFD7] bg-white px-4 py-3 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <div className="relative min-w-[220px]">
            <Search className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-[#767D85]" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search title, rule, entity, file, or score..."
              className="w-full rounded border border-[#D6D2C7] bg-[#FAF9F6] py-1.5 pr-3 pl-8 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
            />
          </div>
          <span className="font-medium text-[#525960]">Kind:</span>
          {(['all', 'findings', 'gaps'] as const).map((k) => (
            <button
              key={k}
              type="button"
              onClick={() => setKindFilter(k)}
              className={`rounded px-2.5 py-1 text-[11px] font-medium capitalize ${
                kindFilter === k
                  ? 'bg-[#0F5C66] text-white'
                  : 'bg-[#F6F5F1] text-[#525960] hover:text-[#1F2428]'
              }`}
            >
              {k === 'gaps' ? 'Evidence Gaps Only' : k === 'findings' ? 'Detections Only' : 'All Items'}
            </button>
          ))}
        </div>
        <div className="font-mono text-[11px] text-[#525960]">
          Showing {filtered.length} of {combined.length} · Overall Risk:{' '}
          <strong className="text-[#1F2428]">{findings.overall_risk_score}/100</strong>
        </div>
      </div>

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="min-w-0 space-y-3 xl:col-span-2">
          {filtered.map((item) => {
            const isExpanded = expandedIds.has(item.finding_id);
            const displaySeverity = normalizeSeverityBucket(item.severity);

            return (
              <article
                key={item.finding_id}
                className={`rounded-md border bg-white p-5 ${
                  item.is_gap
                    ? 'border-[#E7CFA6] border-l-3 border-l-[#A86408]'
                    : 'border-[#E2DFD7]'
                }`}
              >
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div className="min-w-0 flex-1 space-y-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <StatusBadge label={displaySeverity} />
                      <span className="rounded border border-[#DDD9CE] bg-[#F6F5F1] px-2 py-0.5 font-mono text-[11px] font-medium text-[#1E4E79]">
                        {item.rule_id}
                      </span>
                      <span className="text-[11px] font-medium text-[#767D85]">
                        {item.category}
                      </span>
                      {item.is_gap && (
                        <span className="inline-flex items-center gap-1 rounded border border-[#E7CFA6] bg-[#FEF8EC] px-2 py-0.5 text-[10px] font-semibold text-[#A86408] uppercase">
                          <AlertTriangle className="h-3 w-3" />
                          Investigative Lead (Evidence Gap)
                        </span>
                      )}
                    </div>
                    <h2 className="text-sm font-semibold text-[#1F2428]">
                      {item.title}
                    </h2>
                  </div>

                  <div className="flex shrink-0 items-center gap-3">
                    <div className="text-right">
                      <div className="text-[10px] text-[#767D85] uppercase">
                        Risk Weight
                      </div>
                      <div className="font-mono text-xs font-semibold text-[#9F2D2D]">
                        +{item.risk_contribution} pts
                      </div>
                    </div>
                    <button
                      type="button"
                      onClick={() => toggleExpand(item.finding_id)}
                      className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] bg-[#FAF9F6] px-2.5 py-1 text-[11px] font-medium text-[#1F2428] hover:border-[#0F5C66]"
                    >
                      {isExpanded ? (
                        <>
                          <ChevronUp className="h-3.5 w-3.5" />
                          Less
                        </>
                      ) : (
                        <>
                          <ChevronDown className="h-3.5 w-3.5" />
                          Details
                        </>
                      )}
                    </button>
                  </div>
                </div>

                <p className="mt-2.5 text-[13px] leading-relaxed text-[#3B4046]">
                  {item.description}
                </p>

                <div className="mt-3 flex flex-wrap items-center gap-2">
                  <span className="text-[11px] font-semibold text-[#767D85]">
                    Sources:
                  </span>
                  {item.source_refs.map((ref, idx) => (
                    <button
                      key={`${ref.file_name}:${ref.line_number}:${idx}`}
                      type="button"
                      onClick={() =>
                        setPreviewTarget({
                          fileName: ref.file_name,
                          lineNumber: ref.line_number,
                        })
                      }
                      className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 font-mono text-[11px] transition ${
                        previewTarget?.fileName === ref.file_name &&
                        previewTarget?.lineNumber === ref.line_number
                          ? 'border-[#0F5C66] bg-[#EFF7F8] font-semibold text-[#0F5C66]'
                          : 'border-[#C9D8E8] bg-[#F2F6FA] text-[#1E4E79] hover:border-[#0F5C66]'
                      }`}
                    >
                      <FileCode2 className="h-3 w-3" />
                      {ref.file_name}:{ref.line_number}
                    </button>
                  ))}
                </div>

                {isExpanded && (
                  <div className="mt-3 space-y-2.5 border-t border-[#EFECE5] pt-3 text-xs">
                    <div>
                      <span className="text-[11px] font-semibold text-[#767D85] uppercase">
                        Detection Rationale:{' '}
                      </span>
                      <span className="text-[#1F2428]">{item.rationale}</span>
                    </div>
                    <div className="flex flex-wrap items-center gap-4 text-[11px] text-[#525960]">
                      <span>
                        Confidence:{' '}
                        <strong className="font-mono text-[#0F5C66]">
                          {(item.confidence * 100).toFixed(0)}%
                        </strong>
                      </span>
                      {item.timestamp_ist && (
                        <span>
                          Primary Event Time:{' '}
                          <strong className="font-mono text-[#1F2428]">
                            {item.timestamp_ist}
                          </strong>
                        </span>
                      )}
                    </div>
                    <div>
                      <div className="text-[11px] font-semibold text-[#767D85] uppercase">
                        Supporting Entities
                      </div>
                      <div className="mt-1 flex flex-wrap gap-1.5">
                        {item.entities_involved.map((ent) => (
                          <span
                            key={ent}
                            className="rounded border border-[#DDD9CE] bg-[#F6F5F1] px-1.5 py-0.5 font-mono text-[10px] text-[#1F2428]"
                          >
                            {ent}
                          </span>
                        ))}
                      </div>
                    </div>
                  </div>
                )}
              </article>
            );
          })}
        </div>

        <div className="xl:sticky xl:top-20 xl:self-start">
          {activeCaseId && previewTarget ? (
            <EvidencePreview
              caseId={activeCaseId}
              fileName={previewTarget.fileName}
              highlightLine={previewTarget.lineNumber}
              onClose={() => setPreviewTarget(null)}
            />
          ) : (
            <div className="rounded-md border border-dashed border-[#D6D2C7] bg-white p-6 text-center text-xs text-[#767D85]">
              Click any <span className="font-mono text-[#1E4E79]">file:line</span> citation pill on a finding or evidence gap to inspect the exact supporting source line here.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
