import { Clock, FileCode2, GitCommitHorizontal, Info, Maximize2, Minimize2 } from 'lucide-react';
import { useState } from 'react';
import { Link } from 'react-router-dom';
import type { ExtractedEntity, GraphEdge, GraphNode, TimelineEvent } from '../../types';
import { StatusBadge } from '../common/StatusBadge';
import { ENTITY_NODE_STYLES } from './entityStyles';

function classifyEdgeConfidence(confidence: number): string {
  if (confidence >= 0.9) return 'Direct observation';
  if (confidence >= 0.8) return 'Corroborated relationship';
  if (confidence >= 0.65) return 'Contextual association';
  return 'Weak association';
}

interface RelationshipDetailsProps {
  selectedNode: GraphNode | null;
  selectedEdge: GraphEdge | null;
  allNodes: GraphNode[];
  allEdges: GraphEdge[];
  entities: ExtractedEntity[];
  timelineEvents?: TimelineEvent[];
  onSelectNodeId: (nodeId: string) => void;
  onInspectSource?: (fileName: string, lineNumber: number) => void;
}

export function RelationshipDetails({
  selectedNode,
  selectedEdge,
  allNodes,
  allEdges,
  entities,
  timelineEvents = [],
  onSelectNodeId,
  onInspectSource,
}: RelationshipDetailsProps) {
  const [expanded, setExpanded] = useState(false);
  const [nodeTab, setNodeTab] = useState<'connections' | 'logs' | 'sources'>('connections');
  const nodeMap = new Map(allNodes.map((n) => [n.id, n]));

  const drawerWrapperClass = expanded
    ? 'fixed inset-4 z-50 overflow-y-auto rounded-md border border-[#CFCAC0] bg-white p-6 shadow-2xl'
    : 'rounded-md border border-[#E2DFD7] bg-white p-4';

  if (selectedEdge) {
    const src = nodeMap.get(selectedEdge.source);
    const dst = nodeMap.get(selectedEdge.target);
    const classification = classifyEdgeConfidence(selectedEdge.confidence);

    return (
      <aside className={drawerWrapperClass}>
        <div className="flex items-center justify-between gap-2 border-b border-[#EFECE5] pb-3">
          <div className="flex items-center gap-2">
            <GitCommitHorizontal className="h-4 w-4 text-[#0F5C66]" />
            <h3 className="text-sm font-semibold text-[#1F2428]">
              Relationship Explanation
            </h3>
          </div>
          <button
            type="button"
            onClick={() => setExpanded((v) => !v)}
            className="rounded border border-[#D6D2C7] p-1 text-[#525960] hover:text-[#0F5C66]"
            title={expanded ? 'Exit full-screen detail view' : 'Expand detail drawer'}
          >
            {expanded ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
          </button>
        </div>

        <div className="mt-3 space-y-3 text-xs">
          <div className="rounded border border-[#E2DFD7] bg-[#F6F5F1] p-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="font-mono text-[11px] font-semibold text-[#0F5C66]">
                {selectedEdge.relationship_type}
              </div>
              <StatusBadge label={classification} tone="teal" />
            </div>
            <div className="mt-1.5 flex flex-wrap items-center gap-1.5 font-mono text-[11px] text-[#1F2428]">
              <button
                type="button"
                onClick={() => onSelectNodeId(selectedEdge.source)}
                className="max-w-full break-all rounded border border-[#D6D2C7] bg-white px-2 py-0.5 text-left hover:border-[#0F5C66]"
              >
                {src?.label ?? selectedEdge.source}
              </button>
              <span className="text-[#767D85]">↔</span>
              <button
                type="button"
                onClick={() => onSelectNodeId(selectedEdge.target)}
                className="max-w-full break-all rounded border border-[#D6D2C7] bg-white px-2 py-0.5 text-left hover:border-[#0F5C66]"
              >
                {dst?.label ?? selectedEdge.target}
              </button>
            </div>
          </div>

          <div>
            <div className="text-[11px] font-semibold text-[#767D85] uppercase">
              Why Correlation Was Established
            </div>
            <p className="mt-1 leading-relaxed text-[#1F2428]">
              {selectedEdge.reason}
            </p>
          </div>

          <div className="flex items-center justify-between border-y border-[#EFECE5] py-2">
            <span className="text-[11px] font-medium text-[#525960]">
              Confidence Score
            </span>
            <span className="font-mono text-xs font-semibold text-[#0F5C66]">
              {(selectedEdge.confidence * 100).toFixed(0)}%
            </span>
          </div>

          <div>
            <div className="text-[11px] font-semibold text-[#767D85] uppercase">
              Supporting Evidence References ({selectedEdge.source_refs.length})
            </div>
            <div className="mt-1.5 space-y-2">
              {selectedEdge.source_refs.map((ref, idx) => (
                <div
                  key={`${ref.file_name}:${ref.line_number}:${idx}`}
                  className="rounded border border-[#E2DFD7] bg-[#FAF9F6] p-2"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-medium text-[#1E4E79]">
                      {ref.file_name}:{ref.line_number}
                    </span>
                    {onInspectSource && (
                      <div className="flex items-center gap-2">
                        <button
                          type="button"
                          onClick={() =>
                            onInspectSource(ref.file_name, ref.line_number)
                          }
                          className="text-[11px] font-medium text-[#0F5C66] hover:underline"
                        >
                          View Line
                        </button>
                        <Link
                          to={`/evidence?file=${encodeURIComponent(ref.file_name)}&line=${ref.line_number}`}
                          className="text-[11px] font-medium text-[#1E4E79] hover:underline"
                        >
                          Vault
                        </Link>
                      </div>
                    )}
                  </div>
                  {ref.snippet && (
                    <p className="mt-1 break-all font-mono text-[10px] text-[#525960]">
                      {ref.snippet}
                    </p>
                  )}
                </div>
              ))}
            </div>
          </div>
        </div>
      </aside>
    );
  }

  if (selectedNode) {
    const entityDetail = entities.find((e) => e.entity_id === selectedNode.id);
    const connectedEdges = allEdges.filter(
      (e) => e.source === selectedNode.id || e.target === selectedNode.id,
    );
    const typeLabel =
      ENTITY_NODE_STYLES[selectedNode.entity_type]?.typeLabel ??
      selectedNode.entity_type;

    return (
      <aside className={drawerWrapperClass}>
        <div className="flex items-center justify-between gap-2 border-b border-[#EFECE5] pb-3">
          <div className="min-w-0">
            <div className="text-[10px] font-semibold tracking-wider text-[#767D85] uppercase">
              {typeLabel}
            </div>
            <h3 className="truncate font-mono text-sm font-semibold text-[#1F2428]">
              {selectedNode.label}
            </h3>
          </div>
          <div className="flex items-center gap-1.5">
            {selectedNode.is_suspect && <StatusBadge label="Suspect Lead" tone="critical" />}
            <button
              type="button"
              onClick={() => setExpanded((v) => !v)}
              className="rounded border border-[#D6D2C7] p-1 text-[#525960] hover:text-[#0F5C66]"
              title={expanded ? 'Exit full-screen detail view' : 'Expand detail drawer'}
            >
              {expanded ? <Minimize2 className="h-3.5 w-3.5" /> : <Maximize2 className="h-3.5 w-3.5" />}
            </button>
          </div>
        </div>

        <div className="mt-3 grid grid-cols-3 gap-2 rounded border border-[#E2DFD7] bg-[#F6F5F1] p-2.5 text-center">
          <div>
            <div className="text-[10px] text-[#767D85]">Occurrences</div>
            <div className="font-mono text-xs font-semibold text-[#1F2428]">
              {selectedNode.occurrence_count}
            </div>
          </div>
          <div>
            <div className="text-[10px] text-[#767D85]">Connections</div>
            <div className="font-mono text-xs font-semibold text-[#1F2428]">
              {connectedEdges.length}
            </div>
          </div>
          <div>
            <div className="text-[10px] text-[#767D85]">Confidence</div>
            <div className="font-mono text-xs font-semibold text-[#0F5C66]">
              {entityDetail ? `${(entityDetail.confidence * 100).toFixed(0)}%` : '—'}
            </div>
          </div>
        </div>

        {(() => {
          const matchingEvents = timelineEvents.filter((ev) =>
            ev.entities.includes(selectedNode.label),
          );
          const sourceCount = entityDetail?.source_refs.length ?? 0;

          return (
            <div className="mt-4 space-y-3">
              <div className="grid grid-cols-3 gap-1 rounded border border-[#E2DFD7] bg-[#F6F5F1] p-1 text-[11px] font-medium">
                <button
                  type="button"
                  onClick={() => setNodeTab('connections')}
                  className={`rounded px-2 py-1.5 transition ${
                    nodeTab === 'connections'
                      ? 'bg-white font-semibold text-[#0F5C66] shadow-xs'
                      : 'text-[#525960] hover:text-[#1F2428]'
                  }`}
                >
                  Links ({connectedEdges.length})
                </button>
                <button
                  type="button"
                  onClick={() => setNodeTab('logs')}
                  className={`rounded px-2 py-1.5 transition ${
                    nodeTab === 'logs'
                      ? 'bg-white font-semibold text-[#0F5C66] shadow-xs'
                      : 'text-[#525960] hover:text-[#1F2428]'
                  }`}
                >
                  Logs ({matchingEvents.length})
                </button>
                <button
                  type="button"
                  onClick={() => setNodeTab('sources')}
                  className={`rounded px-2 py-1.5 transition ${
                    nodeTab === 'sources'
                      ? 'bg-white font-semibold text-[#0F5C66] shadow-xs'
                      : 'text-[#525960] hover:text-[#1F2428]'
                  }`}
                >
                  Lines ({sourceCount})
                </button>
              </div>

              {nodeTab === 'connections' && (
                <div className="max-h-[380px] space-y-2 overflow-y-auto pr-1">
                  {connectedEdges.map((edge) => {
                    const peerId =
                      edge.source === selectedNode.id ? edge.target : edge.source;
                    const peer = nodeMap.get(peerId);
                    return (
                      <div
                        key={edge.id}
                        className="rounded border border-[#EFECE5] bg-[#FAF9F6] p-2.5 text-xs"
                      >
                        <div className="flex items-start justify-between gap-2">
                          <button
                            type="button"
                            onClick={() => onSelectNodeId(peerId)}
                            className="min-w-0 break-all text-left font-mono text-[11px] font-semibold text-[#1E4E79] hover:underline"
                          >
                            {peer?.label ?? peerId}
                          </button>
                          <span className="shrink-0 font-mono text-[10px] font-semibold text-[#0F5C66]">
                            {(edge.confidence * 100).toFixed(0)}%
                          </span>
                        </div>
                        <div className="mt-1 text-[11px] font-semibold text-[#334155]">
                          {edge.relationship_type.replace(/_/g, ' ').replace(/\b\w/g, (c) => c.toUpperCase())}
                        </div>
                        <p className="mt-1 text-xs leading-relaxed text-[#475569]">
                          {edge.reason}
                        </p>
                        {edge.source_refs.length > 0 && (
                          <div className="mt-2 flex flex-wrap items-center gap-2 border-t border-[#E2E8F0] pt-1.5">
                            {edge.source_refs.slice(0, 2).map((ref, rIdx) => (
                              <span
                                key={`${ref.file_name}:${ref.line_number}:${rIdx}`}
                                className="inline-flex items-center gap-1.5 font-mono text-[10px]"
                              >
                                {onInspectSource && (
                                  <button
                                    type="button"
                                    onClick={() => onInspectSource(ref.file_name, ref.line_number)}
                                    className="rounded bg-[#F1F5F9] px-1.5 py-0.5 font-medium text-[#1F2428] hover:bg-[#EFF7F8] hover:text-[#0F5C66]"
                                  >
                                    {ref.file_name}:{ref.line_number}
                                  </button>
                                )}
                                <Link
                                  to={`/evidence?file=${encodeURIComponent(ref.file_name)}&line=${ref.line_number}`}
                                  className="rounded bg-[#EFF7F8] px-1.5 py-0.5 font-medium text-[#0F5C66] hover:bg-[#E1F1F3]"
                                >
                                  Vault
                                </Link>
                              </span>
                            ))}
                          </div>
                        )}
                      </div>
                    );
                  })}
                </div>
              )}

              {nodeTab === 'logs' && (
                <div className="max-h-[380px] space-y-2 overflow-y-auto pr-1">
                  {matchingEvents.length === 0 ? (
                    <p className="rounded border border-dashed border-[#D6D2C7] p-4 text-center text-xs text-[#767D85]">
                      No timeline events reference this item directly.
                    </p>
                  ) : (
                    matchingEvents.map((ev, idx) => (
                      <div
                        key={ev.event_id}
                        className={`rounded border p-2.5 text-xs ${
                          ev.severity_grade === 'critical' || ev.severity_grade === 'high'
                            ? 'border-[#E5B5B5] bg-[#FDF5F5]'
                            : 'border-[#E2DFD7] bg-[#FAF9F6]'
                        }`}
                      >
                        <div className="flex flex-wrap items-center justify-between gap-1.5">
                          <span className="inline-flex items-center gap-1 font-mono text-[11px] font-semibold text-[#0F5C66]">
                            <Clock className="h-3 w-3" />#{idx + 1} · {ev.display_timestamp_ist}
                          </span>
                          <div className="flex items-center gap-2">
                            {onInspectSource && (
                              <button
                                type="button"
                                onClick={() => onInspectSource(ev.source_file, ev.line_number)}
                                className="rounded bg-[#F1F5F9] px-1.5 py-0.5 font-mono text-[10px] font-medium text-[#1F2428] hover:bg-[#EFF7F8] hover:text-[#0F5C66]"
                              >
                                {ev.source_file}:{ev.line_number}
                              </button>
                            )}
                            <Link
                              to={`/evidence?file=${encodeURIComponent(ev.source_file)}&line=${ev.line_number}`}
                              className="rounded bg-[#EFF7F8] px-1.5 py-0.5 text-[10px] font-medium text-[#0F5C66] hover:bg-[#E1F1F3]"
                            >
                              Vault
                            </Link>
                          </div>
                        </div>
                        <p className="mt-1.5 text-xs leading-relaxed text-[#1F2428]">
                          {ev.summary}
                        </p>
                      </div>
                    ))
                  )}
                </div>
              )}

              {nodeTab === 'sources' && (
                <div className="max-h-[380px] space-y-2 overflow-y-auto pr-1">
                  {!entityDetail || entityDetail.source_refs.length === 0 ? (
                    <p className="rounded border border-dashed border-[#D6D2C7] p-4 text-center text-xs text-[#767D85]">
                      No source line citations available.
                    </p>
                  ) : (
                    entityDetail.source_refs.map((ref, idx) => (
                      <div
                        key={`${ref.file_name}:${ref.line_number}:${idx}`}
                        className="rounded border border-[#E2DFD7] bg-[#FCFBF9] p-2.5"
                      >
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <span className="inline-flex items-center gap-1 font-mono text-[11px] font-medium text-[#1E4E79]">
                            <FileCode2 className="h-3 w-3" />
                            {ref.file_name}:{ref.line_number}
                          </span>
                          {onInspectSource && (
                            <div className="flex items-center gap-2">
                              <button
                                type="button"
                                onClick={() =>
                                  onInspectSource(ref.file_name, ref.line_number)
                                }
                                className="text-[11px] font-medium text-[#0F5C66] hover:underline"
                              >
                                View Line
                              </button>
                              <Link
                                to={`/evidence?file=${encodeURIComponent(ref.file_name)}&line=${ref.line_number}`}
                                className="text-[11px] font-medium text-[#1E4E79] hover:underline"
                              >
                                Vault
                              </Link>
                            </div>
                          )}
                        </div>
                        {ref.snippet && (
                          <p className="mt-1.5 break-all font-mono text-[11px] leading-relaxed text-[#525960]">
                            {ref.snippet}
                          </p>
                        )}
                      </div>
                    ))
                  )}
                </div>
              )}
            </div>
          );
        })()}
      </aside>
    );
  }

  return (
    <aside className="rounded-md border border-[#E2DFD7] bg-white p-5 text-center">
      <Info className="mx-auto h-5 w-5 text-[#767D85]" />
      <p className="mt-2 text-xs font-medium text-[#1F2428]">
        Select a Node or Edge
      </p>
      <p className="mt-1 text-[11px] leading-relaxed text-[#525960]">
        Click any entity node to inspect its connected entities and source lines, or click an edge to review why the correlation was established.
      </p>
    </aside>
  );
}
