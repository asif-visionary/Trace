import { AlertTriangle, Bell, Check, CheckCheck, ExternalLink, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useInvestigation } from '../../hooks/useInvestigation';
import { StatusBadge } from '../common/StatusBadge';

interface InvestigationAlert {
  id: string;
  severity: 'critical' | 'high' | 'medium' | 'info';
  title: string;
  detail: string;
  route: string;
  kind: string;
}

export function AlertsCenter() {
  const navigate = useNavigate();
  const { activeCaseId, overview, findings, communications } = useInvestigation();
  const [open, setOpen] = useState(false);
  const [acknowledgedIds, setAcknowledgedIds] = useState<Set<string>>(new Set());

  const alerts: InvestigationAlert[] = useMemo(() => {
    if (!activeCaseId) return [];
    const list: InvestigationAlert[] = [];

    for (const f of findings?.findings ?? []) {
      const sev = f.severity.toLowerCase();
      if (sev === 'critical' || sev === 'high') {
        const ref = f.source_refs[0];
        list.push({
          id: `${activeCaseId}:finding:${f.finding_id}`,
          severity: sev as 'critical' | 'high',
          title: f.title,
          detail: f.description,
          route: ref
            ? `/evidence?file=${encodeURIComponent(ref.file_name)}&line=${ref.line_number}`
            : '/findings',
          kind: `Finding · ${f.rule_id}`,
        });
      }
    }

    for (const gap of findings?.evidence_gaps ?? []) {
      const ref = gap.source_refs[0];
      list.push({
        id: `${activeCaseId}:gap:${gap.finding_id}`,
        severity: 'medium',
        title: `Evidence Gap Lead: ${gap.title}`,
        detail: gap.description,
        route: ref
          ? `/evidence?file=${encodeURIComponent(ref.file_name)}&line=${ref.line_number}`
          : '/findings',
        kind: 'Evidence Gap',
      });
    }

    for (const file of overview?.evidence_files ?? []) {
      if (file.parse_warnings.length > 0 || file.parse_status === 'error' || file.parse_status === 'partial') {
        list.push({
          id: `${activeCaseId}:file:${file.file_name}`,
          severity: file.parse_status === 'error' ? 'high' : 'info',
          title: `Evidence Notice: ${file.file_name}`,
          detail: file.parse_warnings[0] ?? `Parse status: ${file.parse_status}`,
          route: `/evidence?file=${encodeURIComponent(file.file_name)}`,
          kind: 'Ingestion Notice',
        });
      }
    }

    if ((communications?.flagged_count ?? 0) > 0) {
      list.push({
        id: `${activeCaseId}:comms:flagged`,
        severity: 'high',
        title: `${communications!.flagged_count} Flagged Communication Message(s)`,
        detail: 'Suspicious URLs, token sharing, or social engineering keywords identified.',
        route: '/communications',
        kind: 'Communications',
      });
    }

    return list;
  }, [activeCaseId, findings, overview, communications]);

  const unacknowledged = alerts.filter((a) => !acknowledgedIds.has(a.id));

  function acknowledgeAll() {
    setAcknowledgedIds(new Set(alerts.map((a) => a.id)));
  }

  return (
    <div className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="relative inline-flex items-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66] hover:text-[#0F5C66]"
        aria-label="Open investigation alerts"
        title="Verifiable Investigation Alerts & Leads"
      >
        <Bell className="h-3.5 w-3.5" />
        {unacknowledged.length > 0 && (
          <span className="rounded-full bg-[#9F2D2D] px-1.5 py-0.2 font-mono text-[10px] font-semibold text-white">
            {unacknowledged.length}
          </span>
        )}
      </button>

      {open && (
        <div className="absolute right-0 z-50 mt-2 w-80 rounded-md border border-[#D6D2C7] bg-white shadow-lg sm:w-96">
          <div className="flex items-center justify-between border-b border-[#EFECE5] px-3.5 py-2.5">
            <div>
              <h3 className="text-xs font-semibold text-[#1F2428]">
                Investigation Alerts ({alerts.length})
              </h3>
              <p className="text-[10px] text-[#525960]">
                Derived strictly from persisted findings, gaps, and ingestion warnings
              </p>
            </div>
            <div className="flex items-center gap-1.5">
              {unacknowledged.length > 0 && (
                <button
                  type="button"
                  onClick={acknowledgeAll}
                  className="inline-flex items-center gap-1 rounded border border-[#D6D2C7] px-2 py-0.5 text-[10px] font-medium text-[#0F5C66] hover:bg-[#EFF7F8]"
                >
                  <CheckCheck className="h-3 w-3" />
                  Ack all
                </button>
              )}
              <button
                type="button"
                onClick={() => setOpen(false)}
                className="rounded p-1 text-[#767D85] hover:bg-[#F6F5F1]"
                aria-label="Close alerts panel"
              >
                <X className="h-3.5 w-3.5" />
              </button>
            </div>
          </div>

          <div className="max-h-80 divide-y divide-[#EFECE5] overflow-y-auto">
            {alerts.length === 0 ? (
              <div className="px-4 py-6 text-center text-xs text-[#767D85]">
                No alerts triggered for the active investigation.
              </div>
            ) : (
              alerts.map((alert) => {
                const isAcked = acknowledgedIds.has(alert.id);
                return (
                  <div
                    key={alert.id}
                    className={`px-3.5 py-2.5 text-xs ${isAcked ? 'bg-[#FAF9F6] opacity-65' : 'bg-white'}`}
                  >
                    <div className="flex items-start justify-between gap-2">
                      <div className="flex items-center gap-1.5">
                        <AlertTriangle
                          className={`h-3.5 w-3.5 shrink-0 ${
                            alert.severity === 'critical' || alert.severity === 'high'
                              ? 'text-[#9F2D2D]'
                              : alert.severity === 'medium'
                                ? 'text-[#A86408]'
                                : 'text-[#0F5C66]'
                          }`}
                        />
                        <StatusBadge
                          label={alert.severity}
                          tone={
                            alert.severity === 'critical' || alert.severity === 'high'
                              ? 'critical'
                              : alert.severity === 'medium'
                                ? 'warning'
                                : 'teal'
                          }
                        />
                        <span className="font-mono text-[10px] text-[#767D85]">
                          {alert.kind}
                        </span>
                      </div>

                      {!isAcked && (
                        <button
                          type="button"
                          onClick={() =>
                            setAcknowledgedIds((prev) => new Set(prev).add(alert.id))
                          }
                          className="inline-flex items-center gap-0.5 text-[10px] text-[#525960] hover:text-[#0F5C66]"
                          title="Acknowledge alert"
                        >
                          <Check className="h-3 w-3" />
                          Ack
                        </button>
                      )}
                    </div>

                    <button
                      type="button"
                      onClick={() => {
                        setOpen(false);
                        navigate(alert.route);
                      }}
                      className="mt-1.5 block w-full text-left font-medium text-[#1F2428] hover:text-[#0F5C66]"
                    >
                      <span className="inline-flex items-center gap-1">
                        {alert.title}
                        <ExternalLink className="h-3 w-3 shrink-0" />
                      </span>
                    </button>
                    <p className="mt-0.5 line-clamp-2 text-[11px] text-[#525960]">
                      {alert.detail}
                    </p>
                  </div>
                );
              })
            )}
          </div>
        </div>
      )}
    </div>
  );
}
