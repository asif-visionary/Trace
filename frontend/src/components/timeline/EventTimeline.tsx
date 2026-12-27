import { AlertCircle, Clock, FileCode2 } from 'lucide-react';
import type { TimelineEvent } from '../../types';
import { getCategoryStyle, getSeverityStyle } from '../../utils/evidenceGrading';
import { StatusBadge } from '../common/StatusBadge';

interface EventTimelineProps {
  events: TimelineEvent[];
  suspiciousEventKeys: Set<string>;
  selectedEventId: string | null;
  onSelectEvent: (event: TimelineEvent) => void;
}

export function EventTimeline({
  events,
  suspiciousEventKeys,
  selectedEventId,
  onSelectEvent,
}: EventTimelineProps) {
  return (
    <div className="relative space-y-3 pl-5 before:absolute before:top-2 before:bottom-2 before:left-1.75 before:w-px before:bg-[#DEDAD0]">
      {events.map((ev, index) => {
        const key = `${ev.source_file}:${ev.line_number}`;
        const isSuspicious =
          suspiciousEventKeys.has(key) ||
          ev.severity_grade === 'critical' ||
          ev.severity_grade === 'high';
        const isSelected = ev.event_id === selectedEventId;
        const [istDate, istTime] = ev.display_timestamp_ist.split(' ');
        const cat = getCategoryStyle(ev.evidence_category);
        const sev = getSeverityStyle(
          isSuspicious && (!ev.severity_grade || ev.severity_grade === 'info')
            ? 'high'
            : ev.severity_grade,
        );

        return (
          <div key={ev.event_id} className="relative">
            <span
              className={`absolute top-4.5 -left-4.5 h-2.5 w-2.5 rounded-full border-2 border-[#F6F5F1] ${
                isSelected ? 'bg-[#0F5C66]' : sev.dotClass
              }`}
              aria-hidden="true"
            />
            <button
              type="button"
              onClick={() => onSelectEvent(ev)}
              className={`w-full rounded-md border border-l-3 text-left shadow-[0_1px_2px_rgba(24,28,32,0.03)] transition-colors duration-150 ${
                isSelected
                  ? 'border-[#0F5C66] border-l-[#0F5C66] bg-[#EFF7F8]/70 ring-1 ring-[#0F5C66]'
                  : `${sev.borderLeftClass} ${
                      isSuspicious
                        ? 'border-[#E7BDBD] bg-[#FFFDFD] hover:bg-[#FDF6F6]'
                        : `border-[#E2DFD7] ${sev.cardBgClass} hover:border-[#CFC9BC] hover:bg-[#FAF9F6]`
                    }`
              } p-4`}
            >
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded bg-[#F6F5F1] px-2 py-0.5 font-mono text-[11px] font-semibold text-[#525960]">
                    #{index + 1}
                  </span>
                  <span className="inline-flex items-center gap-1.5 font-mono text-[13px] font-semibold text-[#1F2428]">
                    <Clock className="h-3.5 w-3.5 text-[#0F5C66]" />
                    {istDate} {istTime} IST
                  </span>
                </div>

                <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#1E4E79]">
                  <FileCode2 className="h-3.5 w-3.5" />
                  {ev.source_file}:{ev.line_number}
                </span>
              </div>

              <div className="mt-2 flex flex-wrap items-center gap-1.5">
                <span
                  className={`inline-flex items-center gap-1 rounded-sm border px-1.5 py-0.5 text-[10px] font-medium ${cat.badgeClass}`}
                >
                  <span className={`h-1.5 w-1.5 rounded-full ${cat.dotClass}`} />
                  {cat.shortLabel}
                </span>
                <span
                  className={`inline-flex items-center rounded-sm border px-1.5 py-0.5 text-[10px] font-semibold ${sev.badgeClass}`}
                >
                  {sev.label}
                </span>
                <StatusBadge label={ev.event_type} tone={isSuspicious ? 'critical' : 'teal'} />
                {ev.clock_corrected && (
                  <StatusBadge
                    label={`Drift Corrected ${ev.clock_offset_seconds}s`}
                    tone="warning"
                  />
                )}
                {isSuspicious && (
                  <span className="inline-flex items-center gap-1 text-[11px] font-semibold text-[#9F2D2D]">
                    <AlertCircle className="h-3.5 w-3.5" />
                    Flagged
                  </span>
                )}
              </div>

              <p className="mt-2.5 text-[13px] leading-relaxed font-medium text-[#1F2428]">
                {ev.summary}
              </p>

              {isSelected && (
                <div className="mt-3 space-y-2.5 border-t border-[#EFECE5] pt-3">
                  {(ev.tags ?? []).length > 0 && (
                    <div className="flex flex-wrap gap-1">
                      {(ev.tags ?? []).map((tag) => (
                        <span
                          key={tag}
                          className="rounded bg-[#F4F2EC] px-1.5 py-0.5 font-mono text-[10px] text-[#525960]"
                        >
                          #{tag}
                        </span>
                      ))}
                    </div>
                  )}

                  <div className="grid gap-2 rounded border border-[#EFECE5] bg-[#FAF9F6] px-2.5 py-2 font-mono text-[11px] text-[#525960] sm:grid-cols-2">
                    <div>
                      <span className="font-sans text-[11px] font-medium text-[#767D85]">
                        Original Timestamp:{' '}
                      </span>
                      <span className="text-[#1F2428]">{ev.raw_timestamp}</span>
                    </div>
                    <div>
                      <span className="font-sans text-[11px] font-medium text-[#767D85]">
                        Adjusted Time (UTC):{' '}
                      </span>
                      <span
                        className={
                          ev.clock_corrected
                            ? 'font-semibold text-[#A86408]'
                            : 'text-[#1F2428]'
                        }
                      >
                        {ev.corrected_utc_timestamp}
                      </span>
                    </div>
                  </div>

                  {ev.entities.length > 0 && (
                    <div className="flex flex-wrap items-center gap-1.5">
                      {ev.entities.map((ent) => (
                        <span
                          key={ent}
                          className="rounded border border-[#DDD9CE] bg-[#F6F5F1] px-1.5 py-0.5 font-mono text-[10px] text-[#1F2428]"
                        >
                          {ent}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </button>
          </div>
        );
      })}
    </div>
  );
}
