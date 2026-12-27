import { Download, FileCheck2, FolderOpen, RefreshCw } from 'lucide-react';
import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { ErrorState } from '../components/common/ErrorState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { StatusBadge } from '../components/common/StatusBadge';
import { useInvestigation } from '../hooks/useInvestigation';
import { api } from '../services/api';
import type { ReportMetadata } from '../types';
import { getCategoryStyle, getSeverityStyle } from '../utils/evidenceGrading';

export function Reports() {
  const {
    activeCaseId,
    overview,
    entities,
    graph,
    timeline,
    findings,
    communications,
    loading,
  } = useInvestigation();

  const [reportMeta, setReportMeta] = useState<ReportMetadata | null>(null);
  const [reportHistory, setReportHistory] = useState<ReportMetadata[]>([]);
  const [metaError, setMetaError] = useState<string | null>(null);
  const [downloading, setDownloading] = useState(false);
  const [downloadError, setDownloadError] = useState<string | null>(null);

  async function fetchMetadata(caseId: string) {
    setMetaError(null);
    try {
      const meta = await api.getReportMetadata(caseId);
      setReportMeta(meta);
      const history = await api.listCaseReports(caseId).catch(() => [meta]);
      setReportHistory(history);
    } catch (err) {
      setMetaError(
        err instanceof Error ? err.message : 'Unable to generate report metadata',
      );
    }
  }

  useEffect(() => {
    if (!activeCaseId) return;
    let active = true;
    Promise.all([
      api.getReportMetadata(activeCaseId),
      api.listCaseReports(activeCaseId).catch(() => []),
    ])
      .then(([meta, history]) => {
        if (active) {
          setReportMeta(meta);
          setReportHistory(history.length > 0 ? history : [meta]);
          setMetaError(null);
        }
      })
      .catch((err) => {
        if (active) {
          setMetaError(
            err instanceof Error ? err.message : 'Unable to generate report metadata',
          );
        }
      });
    return () => {
      active = false;
    };
  }, [activeCaseId]);

  async function handleDownloadPdf() {
    if (!activeCaseId) return;
    setDownloading(true);
    setDownloadError(null);
    try {
      const blob = await api.downloadReportBlob(activeCaseId);
      const url = URL.createObjectURL(blob);
      const link = document.createElement('a');
      link.href = url;
      link.download = `${activeCaseId}_report.pdf`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setDownloadError(
        err instanceof Error ? err.message : 'Failed to download PDF report',
      );
    } finally {
      setDownloading(false);
    }
  }

  if (loading && !overview) {
    return <LoadingState title="Preparing Investigation Report Preview" />;
  }

  if (!overview || !activeCaseId) {
    return (
      <div>
        <PageHeader
          title="Investigation Reports"
          subtitle="Preview and download a PDF summary of the case."
        />
        <EmptyState
          title="No Case Available for Reporting"
          description="Load a scenario or upload evidence files first to generate a forensic PDF report."
        />
      </div>
    );
  }

  const nodeLabels = new Map(graph?.nodes.map((n) => [n.id, n.label]) ?? []);

  return (
    <div className="space-y-5">
      <PageHeader
        title="Investigation Reports"
        badge={overview.case_id}
        subtitle="Preview the full case report and download it as a PDF with exact file and line references."
        actions={
          <>
            <Link
              to="/evidence"
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
            >
              <FolderOpen className="h-3.5 w-3.5" />
              Evidence Inventory
            </Link>
            <button
              type="button"
              onClick={() => void fetchMetadata(activeCaseId)}
              className="inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-3 py-1.5 text-xs font-medium text-[#1F2428] hover:border-[#0F5C66]"
            >
              <RefreshCw className="h-3.5 w-3.5" />
              Refresh Metadata
            </button>
            <button
              type="button"
              disabled={downloading}
              onClick={() => void handleDownloadPdf()}
              className="inline-flex items-center gap-1.5 rounded bg-[#0F5C66] px-4 py-1.5 text-xs font-medium text-white transition hover:bg-[#0B4951] disabled:opacity-50"
            >
              <Download className="h-3.5 w-3.5" />
              {downloading ? 'Generating PDF...' : 'Download PDF Report'}
            </button>
          </>
        }
      />

      {downloadError && <ErrorState message={downloadError} />}
      {metaError && <ErrorState message={metaError} />}

      {reportMeta && (
        <section className="grid gap-3 rounded-md border border-[#E2DFD7] bg-white p-4 text-xs sm:grid-cols-4">
          <div>
            <div className="text-[10px] font-semibold text-[#767D85] uppercase">
              PDF File Name
            </div>
            <div className="mt-1 font-mono font-semibold text-[#1F2428]">
              {reportMeta.report_file_name}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold text-[#767D85] uppercase">
              Generated (IST)
            </div>
            <div className="mt-1 font-mono text-[#1F2428]">
              {reportMeta.generated_at_ist}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold text-[#767D85] uppercase">
              Cited Items Verified
            </div>
            <div className="mt-1 font-mono font-semibold text-[#0F5C66]">
              {reportMeta.verified_cited_items} / {reportMeta.total_cited_items}
            </div>
          </div>
          <div>
            <div className="text-[10px] font-semibold text-[#767D85] uppercase">
              Report Traceability ({reportHistory.length} saved run{reportHistory.length === 1 ? '' : 's'})
            </div>
            <div className="mt-1 font-mono font-semibold text-[#1B653E]">
              {reportMeta.traceability_pct.toFixed(2)}%
            </div>
          </div>
        </section>
      )}

      {/* Full structured report preview */}
      <div className="space-y-6 rounded-md border border-[#E2DFD7] bg-white p-7 text-[#1F2428] shadow-xs">
        <div className="pb-2">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2.5">
              <img
                src="/trace-logo.png"
                alt="Trace Logo"
                className="h-7 w-7 shrink-0 object-contain"
              />
              <h2 className="text-base font-bold tracking-tight text-[#111827]">
                Incident &amp; Digital Evidence Report: {overview.title}
              </h2>
            </div>
            <StatusBadge label={`Risk ${overview.overall_risk_score}/100 (${overview.risk_level})`} />
          </div>
          <p className="mt-2 text-xs leading-relaxed text-[#475569]">
            Case Reference: <code className="font-mono font-semibold text-[#111827]">{overview.case_id}</code> · Generated:{' '}
            <code className="font-mono">{overview.created_at_ist}</code> · Timezone: Asia/Kolkata
          </p>
          <p className="mt-3 rounded border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 text-xs leading-relaxed text-[#334155]">
            {overview.disclaimer}
          </p>
        </div>

        <section className="space-y-2.5">
          <h3 className="text-sm font-bold text-[#111827]">
            1. Executive Brief &amp; Standards Alignment
          </h3>
          <div className="grid gap-2 rounded border border-[#E2E8F0] bg-[#F8FAFC] p-3 text-xs sm:grid-cols-4">
            <div>
              <div className="text-[11px] font-medium text-[#64748B]">Forensic Standard</div>
              <div className="mt-0.5 font-semibold text-[#111827]">NIST SP 800-86</div>
            </div>
            <div>
              <div className="text-[11px] font-medium text-[#64748B]">Evidence Handling</div>
              <div className="mt-0.5 font-semibold text-[#111827]">ISO/IEC 27037</div>
            </div>
            <div>
              <div className="text-[11px] font-medium text-[#64748B]">National Policy</div>
              <div className="mt-0.5 font-semibold text-[#111827]">CERT-In · Sec. 65B Ready</div>
            </div>
            <div>
              <div className="text-[11px] font-medium text-[#64748B]">Threat Taxonomy</div>
              <div className="mt-0.5 font-semibold text-[#111827]">MITRE ATT&amp;CK · NIST CSF 2.0</div>
            </div>
          </div>
          <p className="text-[13px] leading-relaxed text-[#1F2428]">
            Case summary for <code className="font-mono font-semibold">{overview.case_id}</code> ({overview.title}):
          </p>
          <ul className="grid gap-1.5 pl-4 text-[13px] leading-relaxed text-[#1F2428] list-disc sm:grid-cols-2">
            <li>
              <strong>{overview.total_files}</strong> evidence file(s) reviewed ({overview.total_records} records)
            </li>
            <li>
              <strong>{overview.total_entities}</strong> people, accounts &amp; indicators · <strong>{overview.total_relationships}</strong> connections
            </li>
            <li>
              <strong>{overview.total_timeline_events}</strong> chronological events reconstructed in IST
            </li>
            <li>
              <strong>{overview.total_findings}</strong> suspicious pattern finding(s) &amp; <strong>{overview.total_evidence_gaps}</strong> evidence gap lead(s)
            </li>
            {overview.primary_suspect && (
              <li className="sm:col-span-2">
                Primary investigative lead: <strong className="font-mono text-[#9F2D2D]">{overview.primary_suspect.suspect_id}</strong> (risk score {overview.primary_suspect.risk_score}/100)
              </li>
            )}
          </ul>
        </section>

        <section className="space-y-2">
          <h3 className="text-sm font-bold text-[#111827]">
            2. Evidence Files &amp; Integrity Checksums
          </h3>
          <div className="overflow-x-auto">
            <table className="w-full border-collapse text-left text-xs">
              <thead>
                <tr className="bg-[#F8FAFC] text-[11px] font-semibold text-[#334155]">
                  <th className="px-3 py-2">File</th>
                  <th className="px-3 py-2">Lines / Records</th>
                  <th className="px-3 py-2">Clock Offset</th>
                  <th className="px-3 py-2">Integrity Checksum (SHA-256)</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0] font-mono text-[11px]">
                {overview.evidence_files.map((ef) => (
                  <tr key={ef.file_name} className="hover:bg-[#F8FAFC]">
                    <td className="px-3 py-2 font-medium text-[#111827]">{ef.file_name}</td>
                    <td className="px-3 py-2 text-[#475569]">
                      {ef.line_count} / {ef.record_count}
                    </td>
                    <td className="px-3 py-2 text-[#475569]">
                      {ef.clock_offset_seconds}s
                    </td>
                    <td className="break-all px-3 py-2 text-[#475569]">{ef.sha256}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>

        <section className="space-y-2">
          <h3 className="text-sm font-bold text-[#111827]">
            3. Key People, Accounts &amp; Items ({entities.length})
          </h3>
          <div className="flex flex-wrap gap-1.5">
            {entities.map((ent) => (
              <span
                key={ent.entity_id}
                className="inline-flex items-center gap-1.5 rounded border border-[#E2E8F0] bg-[#F8FAFC] px-2.5 py-1 text-xs"
              >
                <span className="text-[11px] font-medium text-[#64748B]">
                  {ent.entity_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}:
                </span>
                <span className="font-mono font-semibold text-[#111827]">{ent.canonical_value}</span>
                <span className="font-mono text-[11px] text-[#1E3A8A]">({ent.occurrences})</span>
              </span>
            ))}
          </div>
        </section>

        <section className="space-y-2">
          <h3 className="text-sm font-bold text-[#111827]">
            4. Key Connections Between Items
          </h3>
          <div className="space-y-1.5 text-xs">
            {(graph?.edges ?? []).slice(0, 10).map((edge) => (
              <div
                key={edge.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2"
              >
                <div className="text-xs text-[#111827]">
                  <strong className="font-mono">{nodeLabels.get(edge.source) ?? edge.source}</strong>{' '}
                  <span className="text-[#475569]">
                    ({edge.relationship_type.replace(/_/g, ' ').toLowerCase()})
                  </span>{' '}
                  <strong className="font-mono">{nodeLabels.get(edge.target) ?? edge.target}</strong>
                </div>
                <div className="font-mono text-[11px] text-[#475569]">
                  Confidence {(edge.confidence * 100).toFixed(0)}% ·{' '}
                  {edge.source_refs.map((r) => `${r.file_name}:${r.line_number}`).join(', ')}
                </div>
              </div>
            ))}
          </div>
        </section>

        <section className="space-y-2">
          <h3 className="text-sm font-bold text-[#111827]">
            5. Chronological Incident Timeline ({timeline?.events.length ?? 0} Events, IST)
          </h3>
          <div className="max-h-72 overflow-auto rounded border border-[#E2E8F0]">
            <table className="w-full border-collapse text-left text-xs">
              <thead className="sticky top-0 bg-[#F8FAFC] text-[11px] font-semibold text-[#334155]">
                <tr>
                  <th className="px-3 py-2">Time (IST)</th>
                  <th className="px-3 py-2">Category &amp; Severity</th>
                  <th className="px-3 py-2">Event Summary</th>
                  <th className="px-3 py-2 text-right">Source Line</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E2E8F0]">
                {(timeline?.events ?? []).map((ev) => {
                  const cat = getCategoryStyle(ev.evidence_category);
                  const sev = getSeverityStyle(ev.severity_grade);
                  return (
                    <tr key={ev.event_id} className="hover:bg-[#F8FAFC]">
                      <td className="whitespace-nowrap px-3 py-2 font-mono text-[11px] text-[#1E3A8A]">
                        {ev.display_timestamp_ist}
                      </td>
                      <td className="whitespace-nowrap px-3 py-2">
                        <span
                          className={`mr-1 rounded-sm border px-1.5 py-0.5 text-[10px] font-medium ${cat.badgeClass}`}
                        >
                          {cat.shortLabel}
                        </span>
                        <span
                          className={`rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold ${sev.badgeClass}`}
                        >
                          {sev.label}
                        </span>
                      </td>
                      <td className="px-3 py-2 text-[#111827]">{ev.summary}</td>
                      <td className="whitespace-nowrap px-3 py-2 text-right font-mono text-[11px] text-[#475569]">
                        {ev.source_file}:{ev.line_number}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </section>

        {communications && communications.total_messages > 0 && (
          <section className="space-y-2">
            <h3 className="text-xs font-semibold tracking-wide text-[#1E4E79] uppercase">
              5b. Communication Artifacts ({communications.total_messages} Messages · {communications.flagged_count} Flagged)
            </h3>
            <div className="space-y-1.5 text-xs">
              {communications.messages.map((msg) => {
                const sev = getSeverityStyle(msg.severity_grade);
                return (
                  <div
                    key={msg.message_id}
                    className={`rounded border border-[#EFECE5] border-l-3 ${sev.borderLeftClass} bg-[#FAF9F6] px-3 py-2`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-2 text-[11px]">
                      <span className="font-mono font-semibold text-[#1F2428]">
                        [{msg.channel.toUpperCase()}] {msg.sender}
                        {msg.recipient ? ` → ${msg.recipient}` : ''}
                      </span>
                      <span className="font-mono text-[#525960]">
                        {msg.display_timestamp_ist} · {msg.source_file}:{msg.line_number}
                      </span>
                    </div>
                    {msg.subject && (
                      <div className="mt-0.5 text-[11px] font-medium text-[#1E4E79]">
                        Subject: {msg.subject}
                      </div>
                    )}
                    <p className="mt-0.5 text-[11px] text-[#31373D]">{msg.body}</p>
                  </div>
                );
              })}
            </div>
          </section>
        )}

        <section className="space-y-2.5">
          <h3 className="text-sm font-bold text-[#111827]">
            6. Findings, Evidence Gaps &amp; Recommended Response
          </h3>
          <div className="space-y-2">
            {[...(findings?.findings ?? []), ...(findings?.evidence_gaps ?? [])].map(
              (item) => (
                <div
                  key={item.finding_id}
                  className="rounded border border-[#E2DFD7] bg-[#FAF9F6] p-3.5 text-xs"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="text-[13px] font-semibold text-[#1F2428]">
                      [{item.rule_id}] {item.title}
                    </span>
                    <StatusBadge
                      label={item.is_gap ? 'Missing Evidence Lead' : item.severity}
                      tone={item.is_gap ? 'warning' : undefined}
                    />
                  </div>
                  <p className="mt-1.5 text-[13px] leading-relaxed text-[#3B4046]">
                    {item.description}
                  </p>
                  <div className="mt-2 flex flex-wrap items-center gap-1 font-mono text-[11px] text-[#1E4E79]">
                    <FileCheck2 className="h-3.5 w-3.5 shrink-0" />
                    <span className="break-all">
                      Source Lines:{' '}
                      {item.source_refs.map((r) => `${r.file_name}:${r.line_number}`).join(', ')}
                    </span>
                  </div>
                </div>
              ),
            )}
          </div>

          <div className="rounded-md border border-[#D6D2C7] bg-[#FAF9F6] p-4">
            <h4 className="text-xs font-semibold text-[#1F2428]">
              Recommended Response Actions (NIST CSF 2.0 and CERT-In Guidelines)
            </h4>
            <ul className="mt-2 list-disc space-y-1.5 pl-5 text-[13px] leading-relaxed text-[#1F2428]">
              {overview.total_findings > 0 && (
                <li>
                  Review and contain affected accounts or leads ({overview.primary_suspect?.suspect_id ?? 'identified suspects'}) and block suspicious external addresses pending verification.
                </li>
              )}
              {overview.total_evidence_gaps > 0 && (
                <li>
                  Request the {overview.total_evidence_gaps} missing corroborating record(s) listed above, such as telecom OTP logs, device fingerprints, or perimeter firewall logs.
                </li>
              )}
              <li>
                Retain original unaltered source files along with their SHA-256 checksums and this time-ordered report for audit or legal review.
              </li>
            </ul>
          </div>
        </section>

        <section className="space-y-1.5 pt-2 text-xs text-[#525960]">
          <h3 className="text-sm font-bold text-[#111827]">
            7. Scope &amp; Limitations
          </h3>
          <ul className="list-disc space-y-1 pl-5 text-[11px]">
            <li>
              These links and risk scores are investigative leads to guide review and do not prove guilt.
            </li>
            <li>
              Built-in scenarios use synthetic logs with RFC 5737 test IP ranges and masked phone identifiers.
            </li>
            <li>
              Clock-drift offsets are explicitly configured per source file and original raw timestamps are preserved verbatim.
            </li>
          </ul>
        </section>
      </div>
    </div>
  );
}
