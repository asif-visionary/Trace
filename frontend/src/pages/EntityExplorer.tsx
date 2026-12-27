import { Clock, FileCode2, Network, Search, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { StatusBadge } from '../components/common/StatusBadge';
import { EvidencePreview } from '../components/evidence/EvidencePreview';
import { useInvestigation } from '../hooks/useInvestigation';
import type { ExtractedEntity } from '../types';

const ENTITY_TYPE_LABELS: Record<string, string> = {
  ip: 'IP Address',
  ip_address: 'IP Address',
  mac: 'Device MAC',
  mac_address: 'Device MAC',
  email: 'Email Address',
  phone: 'Phone Number',
  url: 'Website / URL',
  account_id: 'Bank / Account ID',
  transaction_id: 'Transaction ID',
  employee_id: 'Employee ID',
  suspect_id: 'Suspect / Lead',
  api_token: 'API Token',
  file: 'File Name',
  file_name: 'File Name',
};

function formatEntityTypeLabel(rawType: string): string {
  return (
    ENTITY_TYPE_LABELS[rawType.toLowerCase()] ??
    rawType.replace(/_/g, ' ').replace(/\b\w/g, (ch) => ch.toUpperCase())
  );
}

export function EntityExplorer() {
  const { activeCaseId, entities, graph, overview, loading } = useInvestigation();
  const [searchParams] = useSearchParams();
  const [searchText, setSearchText] = useState(() => searchParams.get('q') ?? '');
  const [typeFilter, setTypeFilter] = useState(() => searchParams.get('type') ?? '');
  const [sourceFilter, setSourceFilter] = useState(() => searchParams.get('source') ?? '');
  const [viewMode, setViewMode] = useState<'grouped' | 'table'>('grouped');
  const [selectedEntity, setSelectedEntity] = useState<ExtractedEntity | null>(null);
  const [previewTarget, setPreviewTarget] = useState<{
    fileName: string;
    lineNumber: number;
  } | null>(null);

  const entityTypes = useMemo(
    () => Array.from(new Set(entities.map((e) => e.entity_type))).sort(),
    [entities],
  );
  const sourceFiles = useMemo(
    () => Array.from(new Set(entities.flatMap((e) => e.source_files))).sort(),
    [entities],
  );

  // Build map of related entity labels from actual backend correlation graph edges
  const relatedMap = useMemo(() => {
    const map = new Map<string, string[]>();
    if (!graph) return map;
    const labelById = new Map(graph.nodes.map((n) => [n.id, n.label]));
    for (const edge of graph.edges) {
      const sLabel = labelById.get(edge.source) ?? edge.source;
      const tLabel = labelById.get(edge.target) ?? edge.target;
      const sList = map.get(edge.source) ?? [];
      if (!sList.includes(tLabel)) sList.push(tLabel);
      map.set(edge.source, sList);

      const tList = map.get(edge.target) ?? [];
      if (!tList.includes(sLabel)) tList.push(sLabel);
      map.set(edge.target, tList);
    }
    return map;
  }, [graph]);

  const filtered = useMemo(() => {
    const q = searchText.trim().toLowerCase();
    return entities.filter((ent) => {
      if (typeFilter && ent.entity_type !== typeFilter) return false;
      if (sourceFilter && !ent.source_files.includes(sourceFilter)) return false;
      if (q) {
        const related = relatedMap.get(ent.entity_id) ?? [];
        const hay = [
          ent.canonical_value,
          ent.entity_type,
          ...ent.source_files,
          ...related,
          `${ent.occurrences} hits`,
          `${Math.round(ent.confidence * 100)}%`,
          ...ent.source_refs.map((r) => `${r.file_name}:${r.line_number} ${r.snippet}`),
        ]
          .join(' ')
          .toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [entities, searchText, typeFilter, sourceFilter, relatedMap]);

  const activeSelection = useMemo(() => {
    if (!selectedEntity) return null;
    return entities.find((e) => e.entity_id === selectedEntity.entity_id) ?? null;
  }, [entities, selectedEntity]);

  const typeCounts = useMemo(() => {
    const counts = new Map<string, number>();
    for (const ent of entities) {
      counts.set(ent.entity_type, (counts.get(ent.entity_type) ?? 0) + 1);
    }
    return counts;
  }, [entities]);

  const groupedEntities = useMemo(() => {
    const groups = new Map<string, ExtractedEntity[]>();
    for (const ent of filtered) {
      const list = groups.get(ent.entity_type) ?? [];
      list.push(ent);
      groups.set(ent.entity_type, list);
    }
    return Array.from(groups.entries()).sort(([a], [b]) => a.localeCompare(b));
  }, [filtered]);

  if (loading && entities.length === 0) {
    return <LoadingState title="Loading Extracted Entities" />;
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Entity Explorer"
        badge={overview?.case_id}
        subtitle="All people, accounts, IP addresses, phone numbers, and files found in this case, grouped by type with exact source line links."
        actions={
          <div className="inline-flex rounded border border-[#D6D2C7] bg-white p-0.5 text-xs">
            <button
              type="button"
              onClick={() => setViewMode('grouped')}
              className={`rounded-sm px-2.5 py-1 font-medium transition ${
                viewMode === 'grouped'
                  ? 'bg-[#0F5C66] text-white'
                  : 'text-[#525960] hover:text-[#1F2428]'
              }`}
            >
              Separated by Type
            </button>
            <button
              type="button"
              onClick={() => setViewMode('table')}
              className={`rounded-sm px-2.5 py-1 font-medium transition ${
                viewMode === 'table'
                  ? 'bg-[#0F5C66] text-white'
                  : 'text-[#525960] hover:text-[#1F2428]'
              }`}
            >
              Unified Table
            </button>
          </div>
        }
      />

      <section className="space-y-3 rounded-md border border-[#E2DFD7] bg-white p-3.5">
        <div className="grid gap-3 md:grid-cols-4">
          <div className="md:col-span-2">
            <label className="block text-[11px] font-medium text-[#525960]">
              Search Entity or Indicator
            </label>
            <div className="relative mt-1">
              <Search className="pointer-events-none absolute top-2 left-2.5 h-3.5 w-3.5 text-[#767D85]" />
              <input
                type="text"
                value={searchText}
                onChange={(e) => setSearchText(e.target.value)}
                placeholder="Filter by IP, MAC, email, phone, URL, account, token..."
                className="w-full rounded border border-[#D6D2C7] bg-[#FAF9F6] py-1.5 pr-3 pl-8 text-xs text-[#1F2428] focus:border-[#0F5C66] focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="block text-[11px] font-medium text-[#525960]">
              Entity Type
            </label>
            <select
              value={typeFilter}
              onChange={(e) => setTypeFilter(e.target.value)}
              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
            >
              <option value="">All types ({entities.length})</option>
              {entityTypes.map((t) => (
                <option key={t} value={t}>
                  {formatEntityTypeLabel(t)}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] font-medium text-[#525960]">
              Evidence Source
            </label>
            <select
              value={sourceFilter}
              onChange={(e) => setSourceFilter(e.target.value)}
              className="mt-1 w-full rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs text-[#1F2428]"
            >
              <option value="">All sources</option>
              {sourceFiles.map((s) => (
                <option key={s} value={s}>
                  {s}
                </option>
              ))}
            </select>
          </div>
        </div>

        {entityTypes.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-[#EFECE5] pt-3">
            <span className="mr-1 text-[11px] font-semibold text-[#525960] uppercase">
              Separate Type:
            </span>
            <button
              type="button"
              onClick={() => setTypeFilter('')}
              className={`rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition ${
                typeFilter === ''
                  ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                  : 'border-[#E2DFD7] bg-[#FAF9F6] text-[#525960] hover:border-[#0F5C66]'
              }`}
            >
              All ({entities.length})
            </button>
            {entityTypes.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => setTypeFilter(t === typeFilter ? '' : t)}
                className={`rounded-full border px-2.5 py-0.5 font-mono text-[11px] font-medium transition ${
                  typeFilter === t
                    ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                    : 'border-[#E2DFD7] bg-[#FAF9F6] text-[#525960] hover:border-[#0F5C66]'
                }`}
              >
                {formatEntityTypeLabel(t)} ({typeCounts.get(t) ?? 0})
              </button>
            ))}
          </div>
        )}
      </section>

      {filtered.length === 0 ? (
        <EmptyState
          title="No Matching Entities"
          description="Adjust your search query or filters to view extracted forensic identifiers."
        />
      ) : (
        <div className="grid gap-5 lg:grid-cols-3">
          <div className="min-w-0 space-y-5 lg:col-span-2">
            {viewMode === 'grouped' ? (
              <div className="space-y-4">
                {groupedEntities.map(([entityType, items]) => (
                  <section
                    key={entityType}
                    className="overflow-hidden rounded-md border border-[#E2DFD7] bg-white"
                  >
                    <div className="flex items-center justify-between border-b border-[#E2DFD7] bg-[#F6F5F1] px-4 py-2.5">
                      <div className="flex items-center gap-2">
                        <StatusBadge label={formatEntityTypeLabel(entityType)} tone="teal" />
                        <span className="text-xs font-semibold text-[#1F2428]">
                          {items.length} item{items.length === 1 ? '' : 's'}
                        </span>
                      </div>
                      <span className="text-[11px] text-[#767D85]">
                        Case {overview?.case_id ?? activeCaseId}
                      </span>
                    </div>
                    <div className="divide-y divide-[#EFECE5]">
                      {items.map((ent) => {
                        const related = relatedMap.get(ent.entity_id) ?? [];
                        const isSelected = activeSelection?.entity_id === ent.entity_id;
                        return (
                          <button
                            key={ent.entity_id}
                            type="button"
                            onClick={() => {
                              setSelectedEntity(ent);
                              setPreviewTarget(null);
                            }}
                            className={`flex w-full flex-col gap-1.5 px-4 py-3 text-left transition sm:flex-row sm:items-center sm:justify-between ${
                              isSelected ? 'bg-[#EFF7F8]' : 'hover:bg-[#FAF9F6]'
                            }`}
                          >
                            <div className="min-w-0 space-y-1">
                              <div className="truncate font-mono text-[13px] font-semibold text-[#1F2428]">
                                {ent.canonical_value}
                              </div>
                              <div className="flex flex-wrap items-center gap-2 text-[11px] text-[#525960]">
                                <span>Sources: {ent.source_files.join(', ')}</span>
                                {related.length > 0 && (
                                  <span className="text-[#767D85]">
                                    · Linked: {related.slice(0, 3).join(', ')}
                                    {related.length > 3 ? ` +${related.length - 3}` : ''}
                                  </span>
                                )}
                              </div>
                            </div>
                            <div className="flex shrink-0 items-center gap-3 font-mono text-xs">
                              <span className="rounded bg-[#F6F5F1] px-2 py-0.5 text-[#1F2428]">
                                {ent.occurrences} hit{ent.occurrences === 1 ? '' : 's'}
                              </span>
                              <span className="font-semibold text-[#0F5C66]">
                                {(ent.confidence * 100).toFixed(0)}%
                              </span>
                            </div>
                          </button>
                        );
                      })}
                    </div>
                  </section>
                ))}
              </div>
            ) : (
              <div className="overflow-x-auto rounded-md border border-[#E2DFD7] bg-white">
                <table className="w-full border-collapse text-left text-xs">
                  <thead>
                    <tr className="border-b border-[#E2DFD7] bg-[#F6F5F1] text-[11px] font-semibold tracking-wide text-[#525960] uppercase">
                      <th className="px-4 py-2.5">Entity</th>
                      <th className="px-3 py-2.5">Type</th>
                      <th className="px-3 py-2.5 text-right">Hits</th>
                      <th className="px-3 py-2.5">Sources</th>
                      <th className="px-3 py-2.5">Related Entities</th>
                      <th className="px-4 py-2.5 text-right">Conf.</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-[#EFECE5]">
                    {filtered.map((ent) => {
                      const related = relatedMap.get(ent.entity_id) ?? [];
                      const isSelected = activeSelection?.entity_id === ent.entity_id;
                      return (
                        <tr
                          key={ent.entity_id}
                          onClick={() => {
                            setSelectedEntity(ent);
                            setPreviewTarget(null);
                          }}
                          className={`cursor-pointer transition ${
                            isSelected ? 'bg-[#EFF7F8]' : 'hover:bg-[#FAF9F6]'
                          }`}
                        >
                          <td className="max-w-[200px] truncate px-4 py-2.5 font-mono font-medium text-[#1F2428]" title={ent.canonical_value}>
                            {ent.canonical_value}
                          </td>
                          <td className="px-3 py-2.5">
                            <StatusBadge label={ent.entity_type} tone="teal" />
                          </td>
                          <td className="px-3 py-2.5 text-right font-mono text-[#1F2428]">
                            {ent.occurrences}
                          </td>
                          <td
                            className="max-w-[160px] truncate px-3 py-2.5 font-mono text-[11px] text-[#525960]"
                            title={ent.source_files.join(', ')}
                          >
                            {ent.source_files.length > 1
                              ? `${ent.source_files[0]} +${ent.source_files.length - 1}`
                              : ent.source_files[0] ?? '—'}
                          </td>
                          <td
                            className="max-w-[180px] truncate px-3 py-2.5 font-mono text-[11px] text-[#525960]"
                            title={related.join(', ')}
                          >
                            {related.length > 0 ? `${related.slice(0, 2).join(', ')}${related.length > 2 ? ` +${related.length - 2}` : ''}` : '—'}
                          </td>
                          <td className="px-4 py-2.5 text-right font-mono font-semibold text-[#0F5C66]">
                            {(ent.confidence * 100).toFixed(0)}%
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}

            {activeCaseId && previewTarget && (
              <EvidencePreview
                caseId={activeCaseId}
                fileName={previewTarget.fileName}
                highlightLine={previewTarget.lineNumber}
                onClose={() => setPreviewTarget(null)}
              />
            )}
          </div>

          <div className="space-y-4 lg:sticky lg:top-20 lg:self-start">
            {activeSelection ? (
              <aside className="rounded-md border border-[#E2DFD7] bg-white p-4">
                <div className="flex items-start justify-between gap-2 border-b border-[#EFECE5] pb-3">
                  <div className="min-w-0">
                    <StatusBadge label={formatEntityTypeLabel(activeSelection.entity_type)} tone="teal" />
                    <h2 className="mt-1.5 break-all font-mono text-sm font-semibold text-[#1F2428]">
                      {activeSelection.canonical_value}
                    </h2>
                  </div>
                  <button
                    type="button"
                    onClick={() => setSelectedEntity(null)}
                    className="rounded p-1 text-[#767D85] hover:bg-[#F6F5F1]"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2">
                  <Link
                    to="/graph"
                    className="inline-flex items-center justify-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66] hover:text-[#0F5C66]"
                  >
                    <Network className="h-3.5 w-3.5" />
                    View in Graph
                  </Link>
                  <Link
                    to="/timeline"
                    className="inline-flex items-center justify-center gap-1.5 rounded border border-[#D6D2C7] bg-white px-2.5 py-1.5 text-xs font-medium text-[#1F2428] transition hover:border-[#0F5C66] hover:text-[#0F5C66]"
                  >
                    <Clock className="h-3.5 w-3.5" />
                    View in Timeline
                  </Link>
                </div>

                <div className="mt-3 grid grid-cols-2 gap-2 rounded border border-[#E2DFD7] bg-[#F6F5F1] p-2.5 text-xs">
                  <div>
                    <div className="text-[10px] text-[#767D85] uppercase">Occurrences</div>
                    <div className="font-mono font-semibold text-[#1F2428]">
                      {activeSelection.occurrences}
                    </div>
                  </div>
                  <div>
                    <div className="text-[10px] text-[#767D85] uppercase">Confidence</div>
                    <div className="font-mono font-semibold text-[#0F5C66]">
                      {(activeSelection.confidence * 100).toFixed(0)}%
                    </div>
                  </div>
                </div>

                <div className="mt-3">
                  <div className="text-[11px] font-semibold text-[#767D85] uppercase">
                    Related Entities ({(relatedMap.get(activeSelection.entity_id) ?? []).length})
                  </div>
                  <div className="mt-1.5 flex flex-wrap gap-1">
                    {(relatedMap.get(activeSelection.entity_id) ?? []).map((rel) => (
                      <span
                        key={rel}
                        className="rounded border border-[#DDD9CE] bg-[#FAF9F6] px-1.5 py-0.5 font-mono text-[10px] text-[#1F2428]"
                      >
                        {rel}
                      </span>
                    ))}
                  </div>
                </div>

                <div className="mt-4">
                  <div className="text-[11px] font-semibold text-[#767D85] uppercase">
                    Verified Occurrences ({activeSelection.source_refs.length})
                  </div>
                  <div className="mt-1.5 max-h-64 space-y-2 overflow-y-auto pr-1">
                    {activeSelection.source_refs.map((ref, idx) => (
                      <div
                        key={`${ref.file_name}:${ref.line_number}:${idx}`}
                        className="rounded border border-[#E2DFD7] bg-[#FAF9F6] p-2 text-xs"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-[#1E4E79]">
                            <FileCode2 className="h-3 w-3" />
                            {ref.file_name}:{ref.line_number}
                          </span>
                          <div className="flex items-center gap-2">
                            <button
                              type="button"
                              onClick={() =>
                                setPreviewTarget({
                                  fileName: ref.file_name,
                                  lineNumber: ref.line_number,
                                })
                              }
                              className="text-[11px] font-medium text-[#0F5C66] hover:underline"
                            >
                              Inspect Line
                            </button>
                            <Link
                              to={`/evidence?file=${encodeURIComponent(ref.file_name)}&line=${ref.line_number}`}
                              className="text-[11px] font-medium text-[#1E4E79] hover:underline"
                            >
                              Vault
                            </Link>
                          </div>
                        </div>
                        <p className="mt-1 break-all font-mono text-[10px] text-[#525960]">
                          {ref.snippet}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </aside>
            ) : (
              <div className="rounded-md border border-dashed border-[#D6D2C7] bg-white p-6 text-center text-xs text-[#767D85]">
                Select any row from the entity table to inspect occurrences, related indicators, and source lines.
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
