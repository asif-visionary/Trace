import {
  Background,
  Controls,
  MiniMap,
  ReactFlow,
  type Edge,
  type NodeMouseHandler,
  type EdgeMouseHandler,
} from '@xyflow/react';
import { Eye, Focus, ShieldAlert, X } from 'lucide-react';
import { useMemo, useState } from 'react';
import type { GraphEdge, GraphNode, TimelineEvent } from '../../types';
import { ENTITY_NODE_STYLES } from './entityStyles';
import {
  EntityNode,
  type EntityFlowNode,
  type EntityNodeData,
} from './EntityNode';

interface EvidenceGraphProps {
  nodes: GraphNode[];
  edges: GraphEdge[];
  timelineEvents?: TimelineEvent[];
  selectedNodeId: string | null;
  selectedEdgeId: string | null;
  onSelectNode: (node: GraphNode | null) => void;
  onSelectEdge: (edge: GraphEdge | null) => void;
  onInspectSource?: (fileName: string, lineNumber: number) => void;
}

const NODE_TYPES = {
  entityNode: EntityNode,
};

function computeLayeredPositions(
  nodes: GraphNode[],
): Map<string, { x: number; y: number }> {
  const positions = new Map<string, { x: number; y: number }>();
  if (nodes.length === 0) return positions;

  // Deterministic radial / ring layout: suspect & high-degree pivots inner, peripheral entities outer
  const sorted = [...nodes].sort((a, b) => {
    if (a.is_suspect !== b.is_suspect) return a.is_suspect ? -1 : 1;
    const degA = Number(a.metadata?.degree ?? 0);
    const degB = Number(b.metadata?.degree ?? 0);
    if (degA !== degB) return degB - degA;
    return a.id.localeCompare(b.id);
  });

  const innerCount = Math.min(3, sorted.length);
  const innerNodes = sorted.slice(0, innerCount);
  const middleCount = Math.min(8, Math.max(0, sorted.length - innerCount));
  const middleNodes = sorted.slice(innerCount, innerCount + middleCount);
  const outerNodes = sorted.slice(innerCount + middleCount);

  const cx = 480;
  const cy = 340;

  innerNodes.forEach((node, idx) => {
    if (innerNodes.length === 1) {
      positions.set(node.id, { x: cx - 90, y: cy - 35 });
    } else {
      const angle = (2 * Math.PI * idx) / innerNodes.length - Math.PI / 2;
      positions.set(node.id, {
        x: cx + Math.cos(angle) * 165 - 90,
        y: cy + Math.sin(angle) * 125 - 35,
      });
    }
  });

  middleNodes.forEach((node, idx) => {
    const angle = (2 * Math.PI * idx) / middleNodes.length - Math.PI / 4;
    positions.set(node.id, {
      x: cx + Math.cos(angle) * 340 - 90,
      y: cy + Math.sin(angle) * 255 - 35,
    });
  });

  outerNodes.forEach((node, idx) => {
    const angle = (2 * Math.PI * idx) / Math.max(1, outerNodes.length);
    positions.set(node.id, {
      x: cx + Math.cos(angle) * 535 - 90,
      y: cy + Math.sin(angle) * 380 - 35,
    });
  });

  return positions;
}

export function EvidenceGraph({
  nodes,
  edges,
  selectedNodeId,
  selectedEdgeId,
  onSelectNode,
  onSelectEdge,
}: EvidenceGraphProps) {
  const [blurSurrounding, setBlurSurrounding] = useState(true);
  const [suspiciousFocus, setSuspiciousFocus] = useState(false);

  const selectedEdge = useMemo(
    () => edges.find((e) => e.id === selectedEdgeId) ?? null,
    [edges, selectedEdgeId],
  );

  const focusContext = useMemo(() => {
    const focusedNodeIds = new Set<string>();
    const focusedEdgeIds = new Set<string>();
    let active = false;

    if (selectedNodeId) {
      active = true;
      focusedNodeIds.add(selectedNodeId);
      for (const e of edges) {
        if (e.source === selectedNodeId || e.target === selectedNodeId) {
          focusedEdgeIds.add(e.id);
          focusedNodeIds.add(e.source);
          focusedNodeIds.add(e.target);
        }
      }
    } else if (selectedEdge) {
      active = true;
      focusedNodeIds.add(selectedEdge.source);
      focusedNodeIds.add(selectedEdge.target);
      focusedEdgeIds.add(selectedEdge.id);
    } else if (suspiciousFocus) {
      active = true;
      const explicitSuspects = nodes.filter((n) => n.is_suspect);
      if (explicitSuspects.length > 0) {
        for (const n of explicitSuspects) {
          focusedNodeIds.add(n.id);
        }
      } else {
        for (const n of nodes) {
          if (n.risk_score >= 50) {
            focusedNodeIds.add(n.id);
          }
        }
      }
      for (const e of edges) {
        if (focusedNodeIds.has(e.source) || focusedNodeIds.has(e.target)) {
          focusedEdgeIds.add(e.id);
          focusedNodeIds.add(e.source);
          focusedNodeIds.add(e.target);
        }
      }
    }

    return { active, focusedNodeIds, focusedEdgeIds };
  }, [selectedNodeId, selectedEdge, suspiciousFocus, nodes, edges]);

  const flowNodes: EntityFlowNode[] = useMemo(() => {
    const posMap = computeLayeredPositions(nodes);
    return nodes.map((n) => {
      let focusState: EntityNodeData['focusState'] = 'none';
      if (focusContext.active) {
        if (n.id === selectedNodeId) {
          focusState = 'selected';
        } else if (focusContext.focusedNodeIds.has(n.id)) {
          focusState = 'neighbor';
        } else if (blurSurrounding) {
          focusState = 'dimmed';
        }
      }

      return {
        id: n.id,
        type: 'entityNode',
        position: posMap.get(n.id) ?? { x: 0, y: 0 },
        selected: n.id === selectedNodeId,
        data: {
          label: n.label,
          entityType: n.entity_type,
          isSuspect: n.is_suspect,
          riskScore: n.risk_score,
          occurrenceCount: n.occurrence_count,
          degree: Number(n.metadata?.degree ?? 0),
          selected: n.id === selectedNodeId,
          focusState,
        },
      };
    });
  }, [nodes, selectedNodeId, focusContext, blurSurrounding]);

  const nodeById = useMemo(() => new Map(nodes.map((n) => [n.id, n])), [nodes]);

  const flowEdges: Edge[] = useMemo(() => {
    return edges.map((e) => {
      const isSelected = e.id === selectedEdgeId;
      const isFocusedEdge = focusContext.focusedEdgeIds.has(e.id);
      const dimmed = focusContext.active && blurSurrounding && !isFocusedEdge;

      const srcNode = nodeById.get(e.source);
      const dstNode = nodeById.get(e.target);
      const touchesSuspect = Boolean(
        srcNode?.is_suspect ||
          dstNode?.is_suspect ||
          (srcNode?.risk_score ?? 0) >= 25 ||
          (dstNode?.risk_score ?? 0) >= 25,
      );

      const strokeColor = isSelected
        ? '#9F2D2D'
        : isFocusedEdge && touchesSuspect
          ? '#9F2D2D'
          : isFocusedEdge
            ? '#0F5C66'
            : e.confidence >= 0.85
              ? '#1E4E79'
              : e.confidence >= 0.7
                ? '#0F5C66'
                : '#A86408';

      return {
        id: e.id,
        source: e.source,
        target: e.target,
        label: dimmed ? undefined : `${e.relationship_type} (${(e.confidence * 100).toFixed(0)}%)`,
        animated: isSelected || (focusContext.active && isFocusedEdge),
        style: {
          stroke: strokeColor,
          strokeWidth: isSelected ? 3 : isFocusedEdge ? 2.5 : 1.35,
          opacity: dimmed ? 0.08 : focusContext.active ? 0.96 : 0.82,
          filter: dimmed ? 'blur(2px)' : 'none',
          transition: 'opacity 200ms ease, filter 200ms ease',
        },
        labelStyle: {
          fontSize: isFocusedEdge ? 10.5 : 9,
          fontWeight: isFocusedEdge ? 600 : 500,
          fill: isSelected ? '#9F2D2D' : isFocusedEdge ? '#0B4A52' : '#525960',
          fontFamily: '"JetBrains Mono", ui-monospace, monospace',
        },
        labelBgPadding: [5, 3] as [number, number],
        labelBgBorderRadius: 4,
        labelBgStyle: {
          fill: '#FFFFFF',
          fillOpacity: dimmed ? 0 : 0.96,
        },
      };
    });
  }, [edges, selectedEdgeId, focusContext, blurSurrounding, nodeById]);

  const presentTypes = useMemo(() => {
    return Array.from(new Set(nodes.map((n) => n.entity_type))).sort();
  }, [nodes]);

  const selectedLabel = selectedNodeId
    ? nodeById.get(selectedNodeId)?.label
    : selectedEdge
      ? `${nodeById.get(selectedEdge.source)?.label ?? selectedEdge.source} ↔ ${nodeById.get(selectedEdge.target)?.label ?? selectedEdge.target}`
      : suspiciousFocus
        ? 'Suspicious Entities'
        : null;
  const focusedCount = focusContext.focusedNodeIds.size;
  const blurredCount = focusContext.active && blurSurrounding ? Math.max(0, nodes.length - focusedCount) : 0;

  const handleNodeClick: NodeMouseHandler<EntityFlowNode> = (_event, node) => {
    const matched = nodes.find((n) => n.id === node.id) ?? null;
    onSelectEdge(null);
    onSelectNode(matched);
  };

  const handleEdgeClick: EdgeMouseHandler = (_event, edge) => {
    const matched = edges.find((e) => e.id === edge.id) ?? null;
    onSelectNode(null);
    onSelectEdge(matched);
  };

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-md border border-[#E2DFD7] bg-white px-3.5 py-2.5 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
        <div className="flex flex-wrap items-center gap-1.5">
          <span className="mr-1 text-xs font-semibold text-[#525960]">
            Item Types:
          </span>
          {presentTypes.map((type) => {
            const style = ENTITY_NODE_STYLES[type] ?? ENTITY_NODE_STYLES.url;
            return (
              <span
                key={type}
                className={`inline-flex items-center gap-1 rounded border px-2 py-0.5 text-[10px] font-medium ${style.border} ${style.badgeBg} ${style.badgeText}`}
              >
                {style.typeLabel}
              </span>
            );
          })}
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={() => setBlurSurrounding((b) => !b)}
            className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-[11px] font-medium transition-colors ${
              blurSurrounding
                ? 'border-[#0F5C66] bg-[#EFF7F8] text-[#0B4A52]'
                : 'border-[#D6D2C7] bg-white text-[#525960] hover:border-[#0F5C66]'
            }`}
          >
            <Focus className="h-3.5 w-3.5" />
            Blur Unrelated: {blurSurrounding ? 'On' : 'Off'}
          </button>

          <button
            type="button"
            onClick={() => {
              onSelectNode(null);
              onSelectEdge(null);
              setSuspiciousFocus((s) => !s);
            }}
            className={`inline-flex items-center gap-1.5 rounded border px-2.5 py-1 text-[11px] font-medium transition-colors ${
              suspiciousFocus
                ? 'border-[#9F2D2D] bg-[#FDF2F2] text-[#9F2D2D]'
                : 'border-[#D6D2C7] bg-white text-[#525960] hover:border-[#9F2D2D] hover:text-[#9F2D2D]'
            }`}
          >
            <ShieldAlert className="h-3.5 w-3.5" />
            Highlight Suspicious
          </button>
        </div>
      </div>

      <div className="relative h-[600px] w-full overflow-hidden rounded-md border border-[#E2DFD7] bg-white shadow-[0_1px_3px_rgba(15,23,42,0.05)]">
        {focusContext.active && selectedLabel && (
          <div className="pointer-events-auto absolute top-3 left-3 z-10 flex max-w-[calc(100%-24px)] flex-wrap items-center gap-2 rounded-md border border-[#B8D7DA] bg-white/95 px-3 py-1.5 text-xs text-[#0B4A52] shadow-sm backdrop-blur-xs">
            <Eye className="h-3.5 w-3.5 shrink-0 text-[#0F5C66]" />
            <span className="truncate font-medium">
              Focus: <strong className="font-mono">{selectedLabel}</strong>
            </span>
            <span className="font-mono text-[11px] text-[#0F5C66]">
              · {focusedCount} connected
              {blurSurrounding ? ` · ${blurredCount} faded` : ''}
            </span>
            <button
              type="button"
              onClick={() => {
                setSuspiciousFocus(false);
                onSelectNode(null);
                onSelectEdge(null);
              }}
              className="ml-1 inline-flex items-center gap-1 rounded border border-[#96C6CB] bg-[#EFF7F8] px-2 py-0.5 text-[11px] font-medium text-[#0B4A52] hover:bg-[#E1F1F3]"
            >
              <X className="h-3 w-3" />
              Clear
            </button>
          </div>
        )}

        <ReactFlow
          nodes={flowNodes}
          edges={flowEdges}
          nodeTypes={NODE_TYPES}
          style={{ backgroundColor: '#FFFFFF' }}
          onNodeClick={handleNodeClick}
          onEdgeClick={handleEdgeClick}
          onPaneClick={() => {
            setSuspiciousFocus(false);
            onSelectNode(null);
            onSelectEdge(null);
          }}
          fitView
          fitViewOptions={{ padding: 0.18 }}
          minZoom={0.25}
          maxZoom={2.0}
        >
          <Background bgColor="#FFFFFF" color="#CBD5E1" gap={20} size={1} />
          <Controls showInteractive={false} />
          <MiniMap
            pannable
            zoomable
            nodeColor={(n) => {
              const t = (n.data as EntityNodeData | undefined)?.entityType;
              if (t === 'suspect_id') return '#9F2D2D';
              if (t === 'employee_id') return '#0F5C66';
              if (t === 'transaction_id') return '#A86408';
              return '#1E4E79';
            }}
          />
        </ReactFlow>
      </div>
    </div>
  );
}
