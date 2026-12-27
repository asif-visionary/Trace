import { Handle, Position, type Node, type NodeProps } from '@xyflow/react';
import { ENTITY_NODE_STYLES } from './entityStyles';

export interface EntityNodeData extends Record<string, unknown> {
  label: string;
  entityType: string;
  isSuspect: boolean;
  riskScore: number;
  occurrenceCount: number;
  degree: number;
  selected?: boolean;
  focusState?: 'none' | 'selected' | 'neighbor' | 'dimmed';
}

export type EntityFlowNode = Node<EntityNodeData, 'entityNode'>;

const DEFAULT_STYLE = ENTITY_NODE_STYLES.url;

export function EntityNode({ data, selected }: NodeProps<EntityFlowNode>) {
  const style = ENTITY_NODE_STYLES[data.entityType] ?? DEFAULT_STYLE;
  const Icon = style.Icon;
  const focusState = data.focusState ?? 'none';

  // Highlight strictly true Suspect leads in red; only major high-severity indicators (>= 50) get subtle amber Flagged pill
  const isPrimarySuspect = Boolean(data.isSuspect);
  const isFlaggedIndicator = !isPrimarySuspect && data.riskScore >= 50;

  return (
    <div
      className={`min-w-[184px] max-w-[238px] rounded-md border-2 px-3 py-2.5 transition-all duration-200 ${
        isPrimarySuspect
          ? 'border-[#9F2D2D]'
          : isFlaggedIndicator
            ? 'border-[#C67D1A]'
            : style.border
      } ${style.bg} ${
        selected || focusState === 'selected'
          ? 'scale-[1.03] ring-2 ring-[#0F5C66] ring-offset-2 shadow-[0_8px_22px_rgba(15,92,102,0.22)]'
          : focusState === 'neighbor'
            ? 'ring-1 ring-[#0F5C66]/70 shadow-[0_4px_14px_rgba(24,28,32,0.14)]'
            : 'shadow-[0_2px_6px_rgba(24,28,32,0.06)] hover:shadow-[0_4px_10px_rgba(24,28,32,0.1)]'
      }`}
      style={{
        filter: focusState === 'dimmed' ? 'blur(4px) grayscale(75%)' : 'none',
        opacity: focusState === 'dimmed' ? 0.14 : 1,
        pointerEvents: focusState === 'dimmed' ? 'none' : 'auto',
      }}
    >
      <Handle
        type="target"
        position={Position.Left}
        className="!h-2 !w-2 !border-[#FFFFFF] !bg-[#767D85]"
      />
      <div className="flex items-center justify-between gap-1.5">
        <span
          className={`inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-[10px] font-semibold ${style.badgeBg} ${style.badgeText}`}
        >
          <Icon className="h-3 w-3" />
          {style.typeLabel}
        </span>
        <div className="flex items-center gap-1">
          {focusState === 'neighbor' && (
            <span className="rounded bg-[#EFF7F8] px-1.5 py-0.5 text-[10px] font-semibold text-[#0F5C66]">
              Linked
            </span>
          )}
          {isPrimarySuspect && (
            <span className="rounded bg-[#9F2D2D] px-1.5 py-0.5 text-[10px] font-semibold text-white">
              Suspect
            </span>
          )}
          {isFlaggedIndicator && (
            <span className="rounded bg-[#FEF4E4] px-1.5 py-0.5 text-[10px] font-semibold text-[#9A5B04]">
              Flagged
            </span>
          )}
        </div>
      </div>

      <div
        className={`mt-1.5 font-mono text-xs leading-snug font-semibold text-[#1F2428] ${
          focusState === 'selected' || focusState === 'neighbor' ? 'break-all' : 'truncate'
        }`}
        title={data.label}
      >
        {data.label}
      </div>

      <div className="mt-1 flex items-center justify-between text-[10px] text-[#525960]">
        <span>{data.occurrenceCount} hit(s)</span>
        <span>{data.degree} link(s)</span>
      </div>

      <Handle
        type="source"
        position={Position.Right}
        className="!h-2 !w-2 !border-[#FFFFFF] !bg-[#767D85]"
      />
    </div>
  );
}
