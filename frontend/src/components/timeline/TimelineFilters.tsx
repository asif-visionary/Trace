import { ArrowDownUp, Filter, Search } from 'lucide-react';

interface TimelineFiltersProps {
  sources: string[];
  eventTypes: string[];
  entities: string[];
  searchQuery: string;
  selectedSource: string;
  selectedEventType: string;
  selectedEntity: string;
  suspiciousOnly: boolean;
  descending: boolean;
  onSearchQueryChange: (value: string) => void;
  onSourceChange: (value: string) => void;
  onEventTypeChange: (value: string) => void;
  onEntityChange: (value: string) => void;
  onSuspiciousOnlyChange: (value: boolean) => void;
  onToggleOrder: () => void;
  onReset: () => void;
}

export function TimelineFilters({
  sources,
  eventTypes,
  entities,
  searchQuery,
  selectedSource,
  selectedEventType,
  selectedEntity,
  suspiciousOnly,
  descending,
  onSearchQueryChange,
  onSourceChange,
  onEventTypeChange,
  onEntityChange,
  onSuspiciousOnlyChange,
  onToggleOrder,
  onReset,
}: TimelineFiltersProps) {
  return (
    <section className="rounded-lg border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
      <div className="flex flex-wrap items-center justify-between gap-2 pb-3">
        <div className="flex items-center gap-1.5 text-xs font-semibold text-[#1F2428]">
          <Filter className="h-3.5 w-3.5 text-[#0F5C66]" />
          <span>Timeline Filters</span>
        </div>
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={onToggleOrder}
            className="inline-flex items-center gap-1.5 rounded-md border border-[#D6D2C7] bg-[#F6F5F1] px-2.5 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]"
          >
            <ArrowDownUp className="h-3.5 w-3.5" />
            {descending ? 'Newest First' : 'Oldest First'}
          </button>
          <button
            type="button"
            onClick={onReset}
            className="rounded px-2 py-1 text-xs font-medium text-[#0F5C66] hover:bg-[#EFF7F8]"
          >
            Reset
          </button>
        </div>
      </div>

      <div className="mb-3">
        <div className="relative">
          <Search className="pointer-events-none absolute top-2.5 left-2.5 h-3.5 w-3.5 text-[#767D85]" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchQueryChange(e.target.value)}
            placeholder="Search summary, timestamp, source file, event type, tag, or entity..."
            className="w-full rounded-md border border-[#D6D2C7] bg-[#FAF9F6] py-2 pr-3 pl-8 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          />
        </div>
      </div>

      <div className="grid gap-3.5 sm:grid-cols-2 lg:grid-cols-4">
        <div>
          <label className="block text-xs font-medium text-[#525960]">
            Evidence Source
          </label>
          <select
            value={selectedSource}
            onChange={(e) => onSourceChange(e.target.value)}
            className="mt-1.5 w-full rounded-md border border-[#D6D2C7] bg-white px-2.5 py-2 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          >
            <option value="">All Sources</option>
            {sources.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-[#525960]">
            Event Type
          </label>
          <select
            value={selectedEventType}
            onChange={(e) => onEventTypeChange(e.target.value)}
            className="mt-1.5 w-full rounded-md border border-[#D6D2C7] bg-white px-2.5 py-2 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          >
            <option value="">All Event Types</option>
            {eventTypes.map((et) => (
              <option key={et} value={et}>
                {et.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-[#525960]">
            Involved Item
          </label>
          <select
            value={selectedEntity}
            onChange={(e) => onEntityChange(e.target.value)}
            className="mt-1.5 w-full rounded-md border border-[#D6D2C7] bg-white px-2.5 py-2 font-mono text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
          >
            <option value="">All Items</option>
            {entities.map((ent) => (
              <option key={ent} value={ent}>
                {ent}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-end">
          <label className="flex w-full cursor-pointer items-center gap-2 rounded-md border border-[#D6D2C7] bg-[#FAF9F6] px-3 py-2 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66]">
            <input
              type="checkbox"
              checked={suspiciousOnly}
              onChange={(e) => onSuspiciousOnlyChange(e.target.checked)}
              className="h-3.5 w-3.5 accent-[#9F2D2D]"
            />
            <span>Highlight / Filter Suspicious Only</span>
          </label>
        </div>
      </div>
    </section>
  );
}
