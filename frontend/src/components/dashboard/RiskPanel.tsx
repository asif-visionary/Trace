import { ShieldAlert, UserCheck } from 'lucide-react';
import type {
  RiskScoreBreakdownItem,
  SuspectProfile,
} from '../../types';
import { StatusBadge } from '../common/StatusBadge';

interface RiskPanelProps {
  overallRiskScore: number;
  riskLevel: string;
  breakdown: RiskScoreBreakdownItem[];
  primarySuspect: SuspectProfile | null;
  disclaimer: string;
}

export function RiskPanel({
  overallRiskScore,
  riskLevel,
  breakdown,
  primarySuspect,
  disclaimer,
}: RiskPanelProps) {
  const barColor =
    overallRiskScore >= 75
      ? 'bg-[#9F2D2D]'
      : overallRiskScore >= 50
        ? 'bg-[#A86408]'
        : 'bg-[#0F5C66]';

  return (
    <section className="rounded-md border border-[#E2DFD7] bg-white p-4 shadow-[0_1px_2px_rgba(24,28,32,0.03)]">
      <div className="flex items-center justify-between border-b border-[#EFECE5] pb-3">
        <div className="flex items-center gap-2">
          <ShieldAlert className="h-4 w-4 text-[#9F2D2D]" />
          <h2 className="text-sm font-semibold text-[#1F2428]">
            Explainable Risk Assessment
          </h2>
        </div>
        <StatusBadge label={riskLevel} />
      </div>

      <div className="mt-3 flex items-baseline justify-between">
        <div>
          <span className="font-mono text-2xl font-semibold text-[#1F2428] tabular-nums">
            {overallRiskScore.toFixed(1)}
          </span>
          <span className="ml-1 text-xs text-[#525960]">/ 100</span>
        </div>
        <span className="text-[11px] font-medium text-[#525960]">
          {breakdown.length} triggered rule(s)
        </span>
      </div>

      <div className="mt-2 h-2.5 w-full overflow-hidden rounded-full bg-[#EFECE5]">
        <div
          className={`h-full transition-all duration-300 ${barColor}`}
          style={{ width: `${Math.min(100, Math.max(0, overallRiskScore))}%` }}
        />
      </div>
      <div className="mt-1 flex justify-between font-mono text-[10px] text-[#767D85]">
        <span>0</span>
        <span>25</span>
        <span>50</span>
        <span>75</span>
        <span>100</span>
      </div>

      {primarySuspect && (
        <div className="mt-3.5 rounded border border-[#E2DFD7] border-l-3 border-l-[#0F5C66] bg-[#FAF9F6] p-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex items-center gap-1.5 text-xs font-semibold text-[#1F2428]">
              <UserCheck className="h-3.5 w-3.5 text-[#0F5C66]" />
              <span>Primary Lead: {primarySuspect.suspect_id}</span>
            </div>
            <span className="font-mono text-xs font-semibold text-[#9F2D2D] tabular-nums">
              {primarySuspect.risk_score}/100
            </span>
          </div>
          <p className="mt-1 text-[11px] leading-relaxed text-[#525960]">
            {primarySuspect.rationale}
          </p>
        </div>
      )}

      <div className="mt-4 space-y-2">
        <div className="text-[11px] font-semibold tracking-wide text-[#525960] uppercase">
          Rule Contributions
        </div>
        {breakdown.map((item) => (
          <div
            key={item.rule_id}
            className="flex items-start justify-between gap-2 border-b border-[#F2EFE8] pb-2 text-xs last:border-b-0 last:pb-0"
          >
            <div className="min-w-0">
              <span className="font-mono text-[11px] font-medium text-[#1E4E79]">
                {item.rule_id}
              </span>
              <p className="truncate text-[11px] text-[#525960]" title={item.title}>
                {item.title}
              </p>
            </div>
            <span className="shrink-0 rounded bg-[#F6F5F1] px-1.5 py-0.5 font-mono text-[11px] font-semibold text-[#1F2428] tabular-nums">
              +{item.contribution}
            </span>
          </div>
        ))}
      </div>

      <p className="mt-4 border-t border-[#EFECE5] pt-2.5 text-[11px] leading-relaxed text-[#767D85]">
        {disclaimer}
      </p>
    </section>
  );
}
