import { useMemo, useState } from 'react';
import { EmptyState } from '../components/common/EmptyState';
import { LoadingState } from '../components/common/LoadingState';
import { PageHeader } from '../components/common/PageHeader';
import { EvidencePreview } from '../components/evidence/EvidencePreview';
import { EvidenceGraph } from '../components/graph/EvidenceGraph';
import { RelationshipDetails } from '../components/graph/RelationshipDetails';
import { useInvestigation } from '../hooks/useInvestigation';
import type { GraphEdge, GraphNode } from '../types';

export function GraphView() {
  const { activeCaseId, graph, entities, timeline, overview, loading } = useInvestigation();
  const [selectedNode, setSelectedNode] = useState<GraphNode | null>(null);
  const [selectedEdge, setSelectedEdge] = useState<GraphEdge | null>(null);
  const [minConfidence, setMinConfidence] = useState<number>(0);
  const [sourceFilter, setSourceFilter] = useState<string>('');
  const [categoryFilter, setCategoryFilter] = useState<string>('');
  const [previewTarget, setPreviewTarget] = useState<{
    fileName: string;
    lineNumber: number;
  } | null>(null);

  const availableSources = useMemo(() => {
    if (!graph) return [];
    return Array.from(new Set(graph.nodes.flatMap((n) => n.source_files))).sort();
  }, [graph]);

  const availableCategories = useMemo(() => {
    if (!graph) return [];
    return Array.from(new Set(graph.nodes.map((n) => n.entity_type))).sort();
  }, [graph]);

  const filteredGraph = useMemo(() => {
    if (!graph) return { nodes: [], edges: [] };
    const matchedNodes = graph.nodes.filter((n) => {
      if (sourceFilter && !n.source_files.includes(sourceFilter)) return false;
      if (categoryFilter && n.entity_type !== categoryFilter) return false;
      return true;
    });
    const nodeIds = new Set(matchedNodes.map((n) => n.id));
    const matchedEdges = graph.edges.filter(
      (e) =>
        e.confidence >= minConfidence &&
        nodeIds.has(e.source) &&
        nodeIds.has(e.target),
    );
    return { nodes: matchedNodes, edges: matchedEdges };
  }, [graph, minConfidence, sourceFilter, categoryFilter]);

  const activeNode = useMemo(() => {
    if (!selectedNode || !graph) return null;
    return graph.nodes.find((n) => n.id === selectedNode.id) ?? null;
  }, [graph, selectedNode]);

  const activeEdge = useMemo(() => {
    if (!selectedEdge || !graph) return null;
    return graph.edges.find((e) => e.id === selectedEdge.id) ?? null;
  }, [graph, selectedEdge]);

  if (loading && !graph) {
    return <LoadingState title="Building Correlation Graph" />;
  }

  if (!graph || graph.node_count === 0) {
    return (
      <div>
        <PageHeader
          title="Correlation Graph"
          subtitle="Visual map showing how people, accounts, devices, and files connect across the evidence."
        />
        <EmptyState
          title="No Graph Data Available"
          description="Load a scenario or upload evidence files to generate entity relationships."
        />
      </div>
    );
  }

  return (
    <div className="space-y-5">
      <PageHeader
        title="Correlation Graph"
        badge={overview?.case_id}
        subtitle={`${filteredGraph.nodes.length} items and ${filteredGraph.edges.length} connections in this case. Click any item or link to focus on it and see the matching source lines.`}
      />

      <section className="flex flex-wrap items-center gap-3 rounded-md border border-[#E2DFD7] bg-white px-3.5 py-2.5 text-xs">
        <div>
          <label className="mr-2 text-[11px] font-medium text-[#525960]">Confidence:</label>
          <select
            value={String(minConfidence)}
            onChange={(e) => setMinConfidence(Number(e.target.value))}
            className="rounded border border-[#D6D2C7] bg-[#FAF9F6] px-2 py-1 text-xs"
          >
            <option value="0">All Edges (&ge; 0%)</option>
            <option value="0.65">Contextual+ (&ge; 65%)</option>
            <option value="0.8">Corroborated+ (&ge; 80%)</option>
            <option value="0.9">Direct Field (&ge; 90%)</option>
          </select>
        </div>
        <div>
          <label className="mr-2 text-[11px] font-medium text-[#525960]">Category:</label>
          <select
            value={categoryFilter}
            onChange={(e) => setCategoryFilter(e.target.value)}
            className="rounded border border-[#D6D2C7] bg-[#FAF9F6] px-2 py-1 text-xs"
          >
            <option value="">All Categories</option>
            {availableCategories.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>
        <div>
          <label className="mr-2 text-[11px] font-medium text-[#525960]">Evidence Source:</label>
          <select
            value={sourceFilter}
            onChange={(e) => setSourceFilter(e.target.value)}
            className="rounded border border-[#D6D2C7] bg-[#FAF9F6] px-2 py-1 font-mono text-xs"
          >
            <option value="">All Files</option>
            {availableSources.map((s) => (
              <option key={s} value={s}>
                {s}
              </option>
            ))}
          </select>
        </div>
      </section>

      <div className="grid gap-5 xl:grid-cols-3">
        <div className="min-w-0 space-y-5 xl:col-span-2">
          <EvidenceGraph
            nodes={filteredGraph.nodes}
            edges={filteredGraph.edges}
            timelineEvents={timeline?.events ?? []}
            selectedNodeId={activeNode?.id ?? null}
            selectedEdgeId={activeEdge?.id ?? null}
            onSelectNode={(node) => {
              setSelectedNode(node);
              setPreviewTarget(null);
            }}
            onSelectEdge={(edge) => {
              setSelectedEdge(edge);
              setPreviewTarget(null);
            }}
            onInspectSource={(fileName, lineNumber) =>
              setPreviewTarget({ fileName, lineNumber })
            }
          />

          {activeCaseId && previewTarget && (
            <EvidencePreview
              caseId={activeCaseId}
              fileName={previewTarget.fileName}
              highlightLine={previewTarget.lineNumber}
              onClose={() => setPreviewTarget(null)}
            />
          )}
        </div>

        <div className="min-w-0 xl:sticky xl:top-20 xl:self-start">
          <RelationshipDetails
            selectedNode={activeNode}
            selectedEdge={activeEdge}
            allNodes={graph.nodes}
            allEdges={graph.edges}
            entities={entities}
            timelineEvents={timeline?.events ?? []}
            onSelectNodeId={(nodeId) => {
              const target = graph.nodes.find((n) => n.id === nodeId) ?? null;
              setSelectedEdge(null);
              setSelectedNode(target);
            }}
            onInspectSource={(fileName, lineNumber) =>
              setPreviewTarget({ fileName, lineNumber })
            }
          />
        </div>
      </div>
    </div>
  );
}
