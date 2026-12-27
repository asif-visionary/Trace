import { Bookmark, Clock, Info } from 'lucide-react';
import { useMemo, useState } from 'react';
import { useSearchParams } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { EvidencePreview } from '../components/evidence/EvidencePreview';
import { EventTimeline } from '../components/timeline/EventTimeline';
import { TimelineFilters } from '../components/timeline/TimelineFilters';
import { useInvestigation } from '../hooks/useInvestigation';
import type { TimelineEvent } from '../types';
import { TIMELINE_PRESETS } from '../utils/evidenceGrading';

function matchesPreset(
  ev: TimelineEvent,
  presetId: string,
  suspiciousKeys: Set<string>,
): boolean {
  if (presetId === 'all') return true;
  if (presetId === 'suspicious-all') {
    return (
      suspiciousKeys.has(`${ev.source_file}:${ev.line_number}`) ||
      ev.severity_grade === 'critical' ||
      ev.severity_grade === 'high' ||
      (ev.preset_flags ?? []).includes('suspicious-all')
    );
  }
  return (ev.preset_flags ?? []).includes(presetId);
}

export function TimelineView() {
  const { activeCaseId, timeline, findings, overview, loading } = useInvestigation();
  const [searchParams, setSearchParams] = useSearchParams();
  const activePreset = searchParams.get('preset') ?? 'all';

  const [searchQuery, setSearchQuery] = useState('');
  const [selectedSource, setSelectedSource] = useState('');
  const [selectedEventType, setSelectedEventType] = useState('');
  const [selectedEntity, setSelectedEntity] = useState('');
  const [suspiciousOnly, setSuspiciousOnly] = useState(false);
  const [descending, setDescending] = useState(false);
  const [timelineLayout, setTimelineLayout] = useState<'chronological' | 'by_source'>('chronological');
  const [selectedEvent, setSelectedEvent] = useState<TimelineEvent | null>(null);

  const suspiciousEventKeys = useMemo(() => {
    const keys = new Set<string>();
    if (!findings) return keys;
    for (const f of [...findings.findings, ...findings.evidence_gaps]) {
      for (const ref of f.source_refs) {
        keys.add(`${ref.file_name}:${ref.line_number}`);
      }
    }
    return keys;
  }, [findings]);

  const sources = useMemo(
    () =>
      timeline
        ? Array.from(new Set(timeline.events.map((e) => e.source_file))).sort()
        : [],
    [timeline],
  );
  const eventTypes = useMemo(
    () =>
      timeline
        ? Array.from(new Set(timeline.events.map((e) => e.event_type))).sort()
        : [],
    [timeline],
  );
  const allEntities = useMemo(
    () =>
      timeline
        ? Array.from(new Set(timeline.events.flatMap((e) => e.entities))).sort()
        : [],
    [timeline],
  );

  const presetCounts = useMemo(() => {
    const counts: Record<string, number> = {};
    if (!timeline) return counts;
    for (const preset of TIMELINE_PRESETS) {
      counts[preset.id] = timeline.events.filter((ev) =>
        matchesPreset(ev, preset.id, suspiciousEventKeys),
      ).length;
    }
    return counts;
  }, [timeline, suspiciousEventKeys]);

  const filteredEvents = useMemo(() => {
    if (!timeline) return [];
    const q = searchQuery.trim().toLowerCase();
    const list = timeline.events.filter((ev) => {
      if (!matchesPreset(ev, activePreset, suspiciousEventKeys)) return false;
      if (selectedSource && ev.source_file !== selectedSource) return false;
      if (selectedEventType && ev.event_type !== selectedEventType) return false;
      if (selectedEntity && !ev.entities.includes(selectedEntity)) return false;
      if (
        suspiciousOnly &&
        !suspiciousEventKeys.has(`${ev.source_file}:${ev.line_number}`) &&
        ev.severity_grade !== 'critical' &&
        ev.severity_grade !== 'high'
      ) {
        return false;
      }
      if (q) {
        const hay = [
          ev.summary,
          ev.event_type,
          ev.source_file,
          String(ev.line_number),
          ev.display_timestamp_ist,
          ev.raw_timestamp,
          ev.severity_grade ?? '',
          ev.evidence_category ?? '',
          ...(ev.tags ?? []),
          ...ev.entities,
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
    return descending ? [...list].reverse() : list;
  }, [
    timeline,
    activePreset,
    searchQuery,
    selectedSource,
    selectedEventType,
    selectedEntity,
    suspiciousOnly,
    suspiciousEventKeys,
    descending,
  ]);

  const activeEvent = useMemo(() => {
    if (!selectedEvent || !timeline) return null;
    return (
      timeline.events.find((e) => e.event_id === selectedEvent.event_id) ?? null
    );
  }, [selectedEvent, timeline]);

  const eventsBySource = useMemo(() => {
    const groups = new Map<string, TimelineEvent[]>();
    for (const ev of filteredEvents) {
      const list = groups.get(ev.source_file) ?? [];
      list.push(ev);
      groups.set(ev.source_file, list);
    }
    return Array.from(groups.entries());
  }, [filteredEvents]);

  if (loading && !timeline) {
    return <LoadingState title="Reconstructing Chronological Timeline" />;
  }

  if (!timeline || timeline.events.length === 0) {
    return (
      <div>
        <PageHeader
          title="Event Timeline"
          subtitle="Events ordered by time and shown in India Standard Time (IST)."
        />
        <EmptyState
          title="No Timeline Events"
          description="Load a scenario or upload timestamped evidence files to construct a chronological sequence."
        />
      </div>
    );
  }

  const correctedSources = Object.entries(timeline.clock_offsets_applied).filter(
    ([, offset]) => offset !== 0,
  );
  const vpnOffset = timeline.clock_offsets_applied['vpn_auth.csv'];

  return (
    <div className="space-y-5">
      <PageHeader
        title="Event Timeline"
        badge={overview?.case_id}
        subtitle={`${timeline.total_events} events ordered by time for this case, shown in ${timeline.display_timezone} (IST).`}
        actions={
          <div className="inline-flex rounded border border-[#D6D2C7] bg-white p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setTimelineLayout('chronological')}
              className={`rounded-sm px-2.5 py-1 font-medium transition ${
                timelineLayout === 'chronological'
                  ? 'bg-[#0F5C66] text-white'
                  : 'text-[#525960] hover:text-[#1F2428]'
              }`}
            >
              Chronological Flow
            </button>
            <button
              type="button"
              onClick={() => setTimelineLayout('by_source')}
              className={`rounded-sm px-2.5 py-1 font-medium transition ${
                timelineLayout === 'by_source'
                  ? 'bg-[#0F5C66] text-white'
                  : 'text-[#525960] hover:text-[#1F2428]'
              }`}
            >
              Separated by Source
            </button>
          </div>
        }
      />

      {correctedSources.length > 0 && (
        <div className="rounded-xl border border-[#C7D2FE] bg-[#EEF2FF]/70 p-4">
          <div className="flex items-start gap-3">
            <Clock className="mt-0.5 h-5 w-5 shrink-0 text-[#4338CA]" />
            <div className="space-y-1 text-xs text-[#312E81]">
              {vpnOffset !== undefined && vpnOffset !== 0 ? (
                <div className="flex flex-wrap items-center gap-3 font-mono font-semibold text-[#4338CA]">
                  <span>
                    VPN SOURCE CLOCK OFFSET: {vpnOffset < 0 ? `+${Math.abs(vpnOffset)}` : `-${vpnOffset}`} SECONDS
                  </span>
                  <span>|</span>
                  <span>
                    CORRECTION APPLIED: {vpnOffset > 0 ? `+${vpnOffset}` : vpnOffset} SECONDS
                  </span>
                </div>
              ) : (
                <div className="font-mono font-semibold text-[#4338CA]">
                  SOURCE-SPECIFIC CLOCK DRIFT CORRECTION ACTIVE
                </div>
              )}
              <p className="leading-relaxed">
                Clock-drift correction applies{' '}
                <strong>
                  only to{' '}
                  {correctedSources.map(([name, off]) => `${name} (${off}s)`).join(', ')}
                </strong>
                . All other sources (cloud audit, Active Directory, firewall, and chat logs) retain their original timestamps with 0s offset. Original raw timestamps are preserved verbatim alongside corrected UTC and Asia/Kolkata times.
              </p>
            </div>
          </div>
        </div>
      )}

      <section className="rounded-md border border-[#E2DFD7] bg-white p-3.5 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
        <div className="flex flex-wrap items-center justify-between gap-2 pb-2.5">
          <div className="flex items-center gap-1.5 text-xs font-semibold text-[#1F2428]">
            <Bookmark className="h-3.5 w-3.5 text-[#0F5C66]" />
            <span>Preset Flagged Timelines</span>
          </div>
          <span className="text-[11px] text-[#525960]">
            One-click Views across WhatsApp, SMS, Email, Auth &amp; Financial Logs
          </span>
        </div>
        <div className="flex flex-wrap gap-2">
          {TIMELINE_PRESETS.map((preset) => {
            const count = presetCounts[preset.id] ?? 0;
            const isSelected = activePreset === preset.id;
            return (
              <button
                key={preset.id}
                type="button"
                title={preset.description}
                onClick={() => {
                  if (preset.id === 'all') {
                    setSearchParams({});
                  } else {
                    setSearchParams({ preset: preset.id });
                  }
                }}
                className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-xs font-medium transition-colors ${
                  isSelected
                    ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                    : count === 0
                      ? 'border-[#EAE7DF] bg-[#FAF9F6] text-[#767D85] hover:border-[#CFC9BC]'
                      : 'border-[#D6D2C7] bg-white text-[#1F2428] hover:border-[#0F5C66]'
                }`}
              >
                <span>{preset.label}</span>
                <span
                  className={`rounded px-1.5 py-0.2 font-mono text-[10px] ${
                    isSelected
                      ? 'bg-white text-[#0B4A52]'
                      : 'bg-[#F4F2EC] text-[#525960]'
                  }`}
                >
                  {count}
                </span>
              </button>
            );
          })}
        </div>
      </section>

      <TimelineFilters
        sources={sources}
        eventTypes={eventTypes}
        entities={allEntities}
        searchQuery={searchQuery}
        selectedSource={selectedSource}
        selectedEventType={selectedEventType}
        selectedEntity={selectedEntity}
        suspiciousOnly={suspiciousOnly}
        descending={descending}
        onSearchQueryChange={setSearchQuery}
        onSourceChange={setSelectedSource}
        onEventTypeChange={setSelectedEventType}
        onEntityChange={setSelectedEntity}
        onSuspiciousOnlyChange={setSuspiciousOnly}
        onToggleOrder={() => setDescending((d) => !d)}
        onReset={() => {
          setSearchParams({});
          setSearchQuery('');
          setSelectedSource('');
          setSelectedEventType('');
          setSelectedEntity('');
          setSuspiciousOnly(false);
          setDescending(false);
        }}
      />

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="min-w-0 xl:col-span-2">
          {filteredEvents.length === 0 ? (
            <EmptyState
              title="No Events Match Filters"
              description="Clear or adjust timeline filters to view reconstructed events."
            />
          ) : timelineLayout === 'by_source' ? (
            <div className="space-y-6">
              {eventsBySource.map(([sourceFile, sourceEvents]) => (
                <section
                  key={sourceFile}
                  className="rounded-md border border-[#E2DFD7] bg-white p-4"
                >
                  <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-[#EFECE5] pb-2.5">
                    <div className="flex items-center gap-2">
                      <span className="rounded bg-[#EFF7F8] px-2 py-0.5 font-mono text-xs font-semibold text-[#0B4A52]">
                        {sourceFile}
                      </span>
                      <span className="text-xs text-[#525960]">
                        {sourceEvents.length} event{sourceEvents.length === 1 ? '' : 's'}
                      </span>
                    </div>
                    <span className="text-[11px] text-[#767D85]">
                      Case {overview?.case_id ?? activeCaseId}
                    </span>
                  </div>
                  <EventTimeline
                    events={sourceEvents}
                    suspiciousEventKeys={suspiciousEventKeys}
                    selectedEventId={activeEvent?.event_id ?? null}
                    onSelectEvent={setSelectedEvent}
                  />
                </section>
              ))}
            </div>
          ) : (
            <EventTimeline
              events={filteredEvents}
              suspiciousEventKeys={suspiciousEventKeys}
              selectedEventId={activeEvent?.event_id ?? null}
              onSelectEvent={setSelectedEvent}
            />
          )}
        </div>

        <div className="space-y-4 xl:sticky xl:top-20 xl:self-start">
          {activeEvent && activeCaseId ? (
            <>
              <section className="rounded-md border border-[#E2DFD7] bg-white p-4 text-xs">
                <h2 className="border-b border-[#EFECE5] pb-2 text-sm font-semibold text-[#1F2428]">
                  Inspected Event Metadata
                </h2>
                <dl className="mt-3 space-y-2 text-[11px]">
                  <div>
                    <dt className="text-[#767D85]">Display Time (Asia/Kolkata)</dt>
                    <dd className="font-mono font-semibold text-[#0F5C66]">
                      {activeEvent.display_timestamp_ist}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#767D85]">Original Raw Timestamp</dt>
                    <dd className="font-mono text-[#1F2428]">
                      {activeEvent.raw_timestamp}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#767D85]">Normalized UTC (Pre-Correction)</dt>
                    <dd className="font-mono text-[#1F2428]">
                      {activeEvent.utc_timestamp}
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#767D85]">Corrected UTC</dt>
                    <dd className="font-mono font-semibold text-[#1F2428]">
                      {activeEvent.corrected_utc_timestamp} ({activeEvent.clock_offset_seconds >= 0 ? `+${activeEvent.clock_offset_seconds}` : activeEvent.clock_offset_seconds}s)
                    </dd>
                  </div>
                  <div>
                    <dt className="text-[#767D85]">Source Provenance</dt>
                    <dd className="font-mono text-[#1E4E79]">
                      {activeEvent.source_file}:{activeEvent.line_number}
                    </dd>
                  </div>
                </dl>
              </section>
              <EvidencePreview
                caseId={activeCaseId}
                fileName={activeEvent.source_file}
                highlightLine={activeEvent.line_number}
                onClose={() => setSelectedEvent(null)}
              />
            </>
          ) : (
            <div className="rounded-md border border-dashed border-[#D6D2C7] bg-white p-6 text-center text-xs text-[#767D85]">
              <Info className="mx-auto mb-2 h-5 w-5" />
              Click any event card to inspect its raw vs. corrected timestamps and jump directly to the supporting evidence line.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
